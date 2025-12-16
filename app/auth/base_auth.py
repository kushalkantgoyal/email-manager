from abc import ABC, abstractmethod
from typing import List, Dict, Any

from app.schemas.enums import EmailProvider
from app.schemas.schemas import EmailData, EmailMessageList, Labels


class BaseEmailAuthenticator(ABC):
    """Base abstract class for email authentication providers"""

    def __init__(self, email_address: str, credentials_file: str, scopes: List[str] = None):
        """
        Initialize base email authenticator

        Args:
            credentials_file: Path to provider-specific credentials file
            email_address: Email address associated with the credentials
            scopes: List of API scopes
        """
        self.credentials_file = credentials_file
        self.email_address = email_address
        self.scopes = scopes or []
        self.service = None
        self.credentials = None

    @abstractmethod
    def get_service(self):
        """
        Get authenticated email service
        
        Returns:
            Email service object or None
        """
        pass

    @abstractmethod
    def test_connection(self) -> Dict[str, Any]:
        """
        Test email API connection and return status
        
        Returns:
            Dict with connection status and details
        """
        pass

    @property
    @abstractmethod
    def provider_name(self) -> EmailProvider:
        """Return the name of the email provider"""
        pass

    @abstractmethod
    def add_labels(self, user_id: str, external_id: str, labels: List):
        """Modify the email and add labels"""
        pass

    @abstractmethod
    def remove_labels(self, user_id: str, external_id: str, labels: List):
        """Modify the email and remove labels"""
        pass

    @abstractmethod
    def get_all_labels(self, user_id: str) -> List[Labels]:
        """Return all the labels by user_id"""
        pass

    @abstractmethod
    def create_label(self, user_id: str, label_name) -> str:
        """Create label and return label_id"""
        pass

    @abstractmethod
    def get_email_list(self, user_id:str, **kwargs) -> EmailMessageList:
        """Return list of emails"""
        pass

    @abstractmethod
    def get_message_details(self, user_id: str, external_id: str, **kwargs) -> EmailData:
        """Return email message details"""
        pass
