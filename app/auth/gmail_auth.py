import logging
import os
from datetime import datetime
from typing import Optional, List, Dict, Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.auth.base_auth import BaseEmailAuthenticator
from app.config.config import settings
from app.repositories.user_credentials_repository import user_credentials_repository
from app.schemas.enums import EmailProvider
from app.schemas.schemas import EmailData, EmailMessageList, Labels
from app.utils.constants import USER_ME
from app.utils.utils import extract_email_address, parse_date_string, decode_base64_content, clean_email_content


class GmailAuthenticator(BaseEmailAuthenticator):
    """Gmail API authentication handler"""

    def __init__(self,
                 email_address: str,
                 credentials_file: str = None,
                 scopes: List[str] = None):
        """
        Initialize Gmail authenticator
        
        Args:
            email_address: Email address associated with the credentials
            credentials_file: Path to OAuth2 credentials file from Google Console (for initial setup)
            scopes: List of Gmail API scopes
        """
        default_scopes = [
            'https://www.googleapis.com/auth/gmail.readonly',
            'https://www.googleapis.com/auth/gmail.modify'
        ]
        super().__init__(email_address=email_address, credentials_file=credentials_file,
                         scopes=scopes or default_scopes)
        self.logger = logging.getLogger(__name__)
        # self.email_address = email_address

    def _authenticate(self) -> bool:
        """
        Authenticate with Gmail API and create service
        
        Returns:
            bool: True if authentication successful, False otherwise
        """
        try:
            self.credentials = self._get_credentials()
            if not self.credentials:
                return False

            # Build Gmail service
            self.service = build('gmail', 'v1', credentials=self.credentials)

            # Test the connection
            profile = self.service.users().getProfile(userId=USER_ME).execute()
            self.logger.info(f"Successfully authenticated as: {profile.get('emailAddress')}")

            return True

        except Exception as e:
            self.logger.error(f"Authentication failed: {e}")
            return False

    def _get_credentials(self) -> Optional[Credentials]:
        """
        Get credentials from database or initiate OAuth flow
        
        Returns:
            Credentials object or None if failed
        """
        credentials = None

        # Load existing credentials from database
        credentials_dict = user_credentials_repository.get_credentials_dict(
            EmailProvider.GMAIL, self.email_address
        )

        if credentials_dict:
            try:
                credentials = Credentials.from_authorized_user_info(credentials_dict, self.scopes)
                self.logger.info("Loaded credentials from database")
            except Exception as e:
                self.logger.warning(f"Failed to load credentials from database: {e}")
                credentials = None

        # Refresh if credentials exist but are invalid
        if credentials and credentials.expired and credentials.refresh_token:
            try:
                credentials.refresh(Request())
                self.logger.info("Refreshed expired credentials")
                # Save refreshed credentials back to database
                self._save_credentials_to_db(credentials)
            except Exception as e:
                self.logger.warning(f"Failed to refresh credentials: {e}")
                credentials = None

        # Run OAuth flow if no valid credentials
        if not credentials or not credentials.valid:
            credentials = self._run_oauth_flow()

        return credentials

    def _save_credentials_to_db(self, credentials: Credentials):
        """Save credentials to database"""
        if credentials and credentials.valid:
            try:
                credentials_dict = {
                    'token': credentials.token,
                    'refresh_token': credentials.refresh_token,
                    'token_uri': credentials.token_uri,
                    'client_id': credentials.client_id,
                    'client_secret': credentials.client_secret,
                    'scopes': credentials.scopes,
                    'expiry': credentials.expiry.isoformat() if credentials.expiry else None
                }

                # Get email address if not provided
                email_address = self.email_address
                if not email_address and self.service:
                    try:
                        profile = self.service.users().getProfile(userId=USER_ME).execute()
                        email_address = profile.get('emailAddress')
                    except:
                        email_address = "unknown@gmail.com"  # fallback

                user_credentials_repository.save_credentials(
                    EmailProvider.GMAIL, email_address, credentials_dict
                )
                self.logger.info(f"Saved credentials to database for email: {email_address}")
            except Exception as e:
                self.logger.warning(f"Failed to save credentials to database: {e}")

    def _run_oauth_flow(self) -> Optional[Credentials]:
        """
        Run OAuth2 flow to get new credentials
        
        Returns:
            Credentials object or None if failed
        """
        if not self.credentials_file or not os.path.exists(self.credentials_file):
            self.logger.error(f"Credentials file not found: {self.credentials_file}")
            self.logger.error("Please download OAuth2 credentials from Google Cloud Console")
            return None

        try:
            flow = InstalledAppFlow.from_client_secrets_file(
                self.credentials_file, self.scopes)

            # Run local server flow
            credentials = flow.run_local_server(host=settings.REDIRECT_HOST, port=settings.REDIRECT_PORT)
            self.logger.info("OAuth flow completed successfully")

            # Save credentials to database
            self._save_credentials_to_db(credentials)

            return credentials

        except Exception as e:
            self.logger.error(f"OAuth flow failed: {e}")
            return None

    def get_service(self):
        """
        Get authenticated Gmail service
        
        Returns:
            Gmail service object or None
        """
        if not self.service:
            if not self._authenticate():
                return None
        return self.service

    def test_connection(self) -> Dict[str, Any]:
        """
        Test Gmail API connection and return status

        Returns:
            Dict with connection status and details
        """
        result = {
            'connected': False,
            'user_email': None,
            'total_messages': None,
            'error': None
        }

        try:
            service = self.get_service()
            if not service:
                result['error'] = 'Failed to get authenticated service'
                return result

            # Get user profile
            profile = service.users().getProfile(userId=USER_ME).execute()
            result['user_email'] = profile.get('emailAddress')
            result['total_messages'] = profile.get('messagesTotal', 0)

            # Test a simple API call
            messages = service.users().messages().list(userId=USER_ME, maxResults=1).execute()

            result['connected'] = True
            self.logger.info(f"Connection test successful for {result['user_email']}")

        except HttpError as e:
            result['error'] = f"Gmail API error: {e}"
            self.logger.error(result['error'])
        except Exception as e:
            result['error'] = f"Unexpected error: {e}"
            self.logger.error(result['error'])

        return result

    @property
    def provider_name(self) -> EmailProvider:
        """Return the name of the email provider"""
        return EmailProvider.GMAIL

    def remove_labels(self, user_id: str, external_id: str, labels: List):
        self.get_service().users().messages().modify(
            userId=user_id,
            id=external_id,
            body={'removeLabelIds': labels}
        ).execute()

    def add_labels(self, user_id: str, external_id: str, labels: List):
        self.get_service().users().messages().modify(
            userId=user_id,
            id=external_id,
            body={'addLabelIds': labels}
        ).execute()

    def get_all_labels(self, user_id: str) -> List[Labels]:
        try:
            labels = self.get_service().users().labels().list(userId=user_id).execute()
            result = []
            if labels:
                for label in labels.get('labels', []):
                    ll = Labels(id=label['id'],
                                name=label['name'])
                    result.append(ll)
            return result
        except HttpError as e:
            f"Failed to fetch labels: {e}"
            raise e

    def create_label(self, user_id: str, label_name) -> str:
        try:
            result = self.get_service().users().labels().create(
                userId=user_id,
                body={'name': label_name}
            ).execute()
            return result['id']
        except HttpError as e:
            f"Failed to create label '{label_name}': {e}"
            raise e

    def get_email_list(self, user_id: str, **kwargs) -> EmailMessageList:
        try:
            result = self.get_service().users().messages().list(userId=user_id, **kwargs).execute()
            return EmailMessageList(
                messages=result.get('messages', []),
                next_page_token=result.get('nextPageToken'),
                result_size_estimate=result.get('resultSizeEstimate', 0)
            )
        except HttpError as e:
            self.logger.error(f"Gmail API error: {e}")
            raise e
        except Exception as e:
            self.logger.error(f"Error fetching messages: {e}")
            raise e

    def get_message_details(self, user_id: str, external_id: str, **kwargs) -> EmailData:
        try:
            message = self.get_service().users().messages().get(
                userId=user_id,
                id=external_id,
                **kwargs
            ).execute()
            return self._parse_message(message)

        except HttpError as e:
            self.logger.error(f"Error fetching message {external_id}: {e}")
            raise e
        except Exception as e:
            self.logger.error(f"Error parsing message {external_id}: {e}")
            raise e

    def _parse_message(self, message: Dict[str, Any]) -> EmailData:
        """Parse Gmail message into our format"""
        headers = {h['name'].lower(): h['value']
                   for h in message.get('payload', {}).get('headers', [])}

        # Extract basic info
        external_id = message['id']
        thread_id = message['threadId']
        subject = headers.get('subject', 'No Subject')
        sender = extract_email_address(headers.get('from', ''))
        recipient = extract_email_address(headers.get('to', ''))

        # Parse date
        date_str = headers.get('date', '')
        received_at = parse_date_string(date_str) or datetime.utcnow()

        # Extract message body
        message_body = self._extract_message_body(message.get('payload', {}))

        # Check if message is read (not in UNREAD label)
        labels = message.get('labelIds', [])
        is_read = 'UNREAD' not in labels

        # Format labels as string
        labels_str = ','.join(labels) if labels else ''

        return EmailData(
            external_id=external_id,
            thread_id=thread_id,
            subject=subject,
            sender=sender,
            recipient=recipient,
            message_body=message_body,
            received_at=received_at,
            is_read=is_read,
            labels=labels_str,
            provider=EmailProvider.GMAIL,
            email_address=self.email_address)

    def _extract_message_body(self, payload: Dict[str, Any]) -> str:
        """Extract text content from message payload"""
        body_text = ""

        try:
            # Single part message
            if 'body' in payload and 'data' in payload['body']:
                body_text = decode_base64_content(payload['body']['data'])

            # Multi-part message
            elif 'parts' in payload:
                for part in payload['parts']:
                    if part.get('mimeType') == 'text/plain':
                        if 'data' in part.get('body', {}):
                            body_text += decode_base64_content(part['body']['data'])
                    elif part.get('mimeType') == 'text/html' and not body_text:
                        # Use HTML as fallback if no plain text
                        if 'data' in part.get('body', {}):
                            body_text += decode_base64_content(part['body']['data'])
                    elif 'parts' in part:
                        # Nested parts (like multipart/alternative)
                        body_text += self._extract_message_body(part)

            return clean_email_content(body_text)[:10000]  # Limit size

        except Exception as e:
            self.logger.warning(f"Error extracting message body: {e}")
            return ""


if __name__ == "__main__":

    auth = GmailAuthenticator(email_address='unknown@gmail.com',
                              credentials_file=settings.CREDENTIALS_JSON_PATH)
    status = auth.test_connection()

    if status['connected']:
        print(f"Successfully connected to Gmail API")
        print(f"User: {status['user_email']}")
        print(f"Total messages: {status['total_messages']}")
    else:
        print(f"Connection failed: {status['error']}")
        print("Run 'python gmail_auth.py setup' to create credentials template")
