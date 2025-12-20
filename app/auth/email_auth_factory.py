from typing import Dict, Type, Optional

from app.auth.base_auth import BaseEmailAuthenticator
from app.auth.gmail_auth import GmailAuthenticator
from app.config.config import settings
from app.schemas.enums import EmailProvider


class EmailAuthFactory:
    """Factory class for creating email authentication providers"""

    _providers: Dict[EmailProvider, Type[BaseEmailAuthenticator]] = {
        EmailProvider.GMAIL: GmailAuthenticator,
        # 'outlook': OutlookAuthenticator,
    }

    @classmethod
    def get_authenticator(cls,
                          email_provider: EmailProvider,
                          email_address: str,
                          credentials_file: Optional[str] = None,
                          scopes: Optional[list] = None) -> BaseEmailAuthenticator:
        """
        Create and return an email authenticator instance
        
        Args:
            email_provider: Email provider name (e.g., 'gmail', 'outlook')
            email_address: Email address associated with the credentials
            credentials_file: Path to credentials file (for initial setup)
            scopes: List of API scopes
            
        Returns:
            BaseEmailAuthenticator instance
            
        Raises:
            ValueError: If provider is not supported
        """

        if email_provider not in cls._providers:
            supported_providers = ', '.join(p.value for p in cls._providers.keys())
            raise ValueError(f"Unsupported email provider: {email_provider.value}. "
                             f"Supported providers: {supported_providers}")

        authenticator_class = cls._providers[email_provider]

        if credentials_file is None:
            credentials_file = settings.CREDENTIALS_JSON_PATH

        return authenticator_class(
            email_address=email_address,
            credentials_file=credentials_file,
            scopes=scopes
        )

    @classmethod
    def get_supported_providers(cls) -> list:
        """
        Get list of supported email providers
        
        Returns:
            List of supported provider names
        """
        return list(cls._providers.keys())

    @classmethod
    def register_provider(cls, email_provider: EmailProvider, authenticator_class: Type[BaseEmailAuthenticator]):
        """
        Register a new email provider
        
        Args:
            email_provider: Provider name
            authenticator_class: Authenticator class that extends BaseEmailAuthenticator
        """
        if not issubclass(authenticator_class, BaseEmailAuthenticator):
            raise TypeError("Authenticator class must extend BaseEmailAuthenticator")

        cls._providers[email_provider] = authenticator_class

    @classmethod
    def unregister_provider(cls, email_provider: EmailProvider):
        """
        Unregister an email provider
        
        Args:
            email_provider: Provider name to remove
        """
        if email_provider in cls._providers:
            del cls._providers[email_provider]
