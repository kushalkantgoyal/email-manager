#!/usr/bin/env python3
"""
Email Fetcher Script
Fetches emails from Gmail API and stores them in the database
"""

import argparse
import logging
from datetime import datetime, timedelta
from typing import Optional

from googleapiclient.errors import HttpError

from app.auth import BaseEmailAuthenticator
from app.auth.email_auth_factory import EmailAuthFactory
from app.repositories.email_repository import email_repository
from app.schemas.enums import EmailProvider
from app.schemas.schemas import EmailData, EmailFetchStats, EmailMessageList
from app.utils.constants import USER_ME
from app.utils.logger_utils import setup_logging


class EmailFetcher:
    """Gmail API email fetcher"""

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.authenticator: BaseEmailAuthenticator = None
        self.email_provider: Optional[EmailProvider] = None

    def initialize(self, email_provider: EmailProvider, email_address: str) -> bool:
        """Initialize Gmail service and database"""
        self.email_provider = email_provider
        try:
            self.authenticator = EmailAuthFactory.get_authenticator(
                email_provider=email_provider, 
                email_address=email_address
            )
            self.authenticator.get_service()
            return True

        except Exception as e:
            self.logger.error(f"Initialization failed: {e}")
            return False

    def fetch_messages(self,
                       query: str = "in:inbox",
                       max_results: int = 100,
                       page_token: str = None) -> EmailMessageList:
        """
        Fetch message list from Gmail API
        
        Args:
            query: Gmail search query
            max_results: Maximum number of messages to fetch
            page_token: Token for pagination
            
        Returns:
            EmailMessageList with messages and next page token
        """
        try:
            request_params = {
                'q': query,
                'maxResults': max_results
            }

            if page_token:
                request_params['pageToken'] = page_token

            return self.authenticator.get_email_list(user_id=USER_ME, **request_params)

        except HttpError as e:
            self.logger.error(f"Gmail API error: {e}")
            return EmailMessageList()
        except Exception as e:
            self.logger.error(f"Error fetching messages: {e}")
            return EmailMessageList()

    def get_message_details(self, message_id: str) -> Optional[EmailData]:
        """
        Get full message details from Gmail API
        
        Args:
            message_id: Gmail message ID
            
        Returns:
            Dict with message details or None
        """
        try:
            return self.authenticator.get_message_details(user_id=USER_ME, external_id=message_id, format='full')

        except HttpError as e:
            self.logger.error(f"Error fetching message {message_id}: {e}")
            return None
        except Exception as e:
            self.logger.error(f"Error parsing message {message_id}: {e}")
            return None

    def save_email_to_db(self, email_data: EmailData) -> bool:
        """Save email to database"""
        try:
            # Check if email already exists
            if email_repository.email_exists_by_provider_external_id(provider=email_data.provider,
                                                                     email_address=email_data.email_address,
                                                                     external_id=email_data.external_id):
                self.logger.debug(f"Email {email_data.external_id} already exists, skipping")
                return False

            # Create new email record
            email = email_repository.create(**email_data.__dict__)
            self.logger.debug(f"Saved email: {email.external_id}")
            return True

        except Exception as e:
            self.logger.error(f"Error saving email: {e}")
            return False

    def fetch_and_store_emails(self,
                               query: str = "in:inbox",
                               max_results: int = 100,
                               max_pages: int = -1) -> EmailFetchStats:
        """
        Fetch emails from Gmail and store in database
        
        Args:
            query: Gmail search query
            max_results: Messages per page
            max_pages: Maximum pages to fetch (-1 for all)
            
        Returns:
            Dict with processing statistics
        """
        email_fetch_stats = EmailFetchStats(
            total_fetched=0,
            new_emails=0,
            existing_emails=0,
            errors=0,
            pages_processed=0
        )

        if max_pages == -1:
            max_pages = None

        try:
            page_token = None
            page_count = 0

            while True:
                # Check page limit
                if max_pages and page_count >= max_pages:
                    break

                # Fetch message list
                self.logger.info(f"Fetching page {page_count + 1}...")
                result: EmailMessageList = self.fetch_messages(query=query, max_results=max_results,
                                                               page_token=page_token)

                if not result.messages:
                    self.logger.info("No more messages to fetch")
                    break

                # Process each message
                for message_summary in result.messages:
                    message_id = message_summary['id']

                    # Get full message details
                    email_data: Optional[EmailData] = self.get_message_details(message_id)

                    if email_data:
                        if self.save_email_to_db(email_data):
                            email_fetch_stats.new_emails += 1
                        else:
                            email_fetch_stats.existing_emails += 1
                        email_fetch_stats.total_fetched += 1
                    else:
                        email_fetch_stats.errors += 1

                    # Log progress
                    if email_fetch_stats.total_fetched % 10 == 0:
                        self.logger.info(f"Processed {email_fetch_stats.total_fetched} emails...")

                email_fetch_stats.pages_processed += 1
                page_count += 1

                # Check for next page
                page_token = result.next_page_token

                if not page_token:
                    break

                self.logger.info(f"Page {page_count} completed. Continuing...")

            return email_fetch_stats

        except Exception as e:
            self.logger.error(f"Error in fetch and store process: {e}")
            email_fetch_stats.errors += 1
            return email_fetch_stats

    def fetch_recent_emails(self, hours: int = 24) -> EmailFetchStats:
        """Fetch emails from the last N hours"""
        # Create time-based query
        after_date = datetime.now() - timedelta(hours=hours)
        date_str = after_date.strftime('%Y/%m/%d')
        query = f"in:inbox after:{date_str}"

        self.logger.info(f"Fetching emails from last {hours} hours")
        return self.fetch_and_store_emails(query=query, max_results=500)


def print_stats(stats: EmailFetchStats):
    """Print processing statistics"""
    print("\nProcessing Statistics:")
    print(f"  Total Fetched: {stats.total_fetched}")
    print(f"  New Emails: {stats.new_emails}")
    print(f"  Existing Emails: {stats.existing_emails}")
    print(f"  Errors: {stats.errors}")
    print(f"  Pages Processed: {stats.pages_processed}")


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Fetch emails from Gmail API')
    parser.add_argument('--query', '-q', default='in:inbox',
                        help='Gmail search query (default: in:inbox)')
    parser.add_argument('--limit-per-page', '-lp', type=int, default=100,
                        help='Maximum results per page (default: 100)')
    parser.add_argument('--max-pages', '-p', type=int, default=1,
                        help='Maximum pages to fetch (default: 1) (For all pages: -1)')
    parser.add_argument('--recent', '-r', type=int,
                        help='Fetch emails from last N hours')
    parser.add_argument('--verbose', '-v', action='store_true',
                        help='Enable verbose logging')
    parser.add_argument('--email-provider', '-ep', action='store_true', default="GMAIL",
                        help='Email provider to be used (GMAIL/OUTLOOK) (default: GMAIL)')
    parser.add_argument('--email-address', '-e', required=True,
                        help='Email address for credential lookup')

    args = parser.parse_args()

    # Setup logging
    log_level = 'DEBUG' if args.verbose else 'INFO'
    setup_logging(log_level)

    if not args.email_address:
        raise ValueError("Email-address is required!!!")

    print("Starting email fetch process...")

    # Initialize fetcher
    fetcher = EmailFetcher()

    if not fetcher.initialize(
        email_provider=EmailProvider[args.email_provider], 
        email_address=args.email_address
    ):
        print("Failed to initialize email fetcher")
        return 1

    print("Gmail API connection established")

    stats: Optional[EmailFetchStats] = None
    # Fetch emails
    if args.recent:
        stats = fetcher.fetch_recent_emails(args.recent)
    else:
        stats = fetcher.fetch_and_store_emails(
            query=args.query,
            max_results=args.limit_per_page,
            max_pages=args.max_pages
        )

    # Print results
    print_stats(stats)

    if stats.errors > 0:
        print(f"Completed with {stats.errors} errors")
        return 1
    else:
        print("Email fetch completed successfully!")
        return 0


if __name__ == "__main__":
    exit(main())
