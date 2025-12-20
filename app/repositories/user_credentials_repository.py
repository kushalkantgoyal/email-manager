import json
from typing import Optional

from cryptography.fernet import Fernet
from sqlalchemy import and_
from sqlalchemy.orm import Session

from .base_repository import BaseRepository
from ..config.config import settings
from ..models.models import UserCredentials
from ..schemas.enums import EmailProvider


class UserCredentialsRepository(BaseRepository[UserCredentials]):
    """Repository for UserCredentials model operations"""

    def __init__(self, session: Session = None):
        super().__init__(UserCredentials, session)
        # Initialize encryption key
        self.cipher = Fernet(
            settings.ENCRYPTION_KEY.encode() if hasattr(settings, 'ENCRYPTION_KEY') else Fernet.generate_key())

    def _encrypt_credentials(self, credentials_dict: dict) -> str:
        """Encrypt credentials JSON"""
        credentials_json = json.dumps(credentials_dict)
        return self.cipher.encrypt(credentials_json.encode()).decode()

    def _decrypt_credentials(self, encrypted_credentials: str) -> dict:
        """Decrypt credentials JSON"""
        decrypted_json = self.cipher.decrypt(encrypted_credentials.encode()).decode()
        return json.loads(decrypted_json)

    def save_credentials(self, provider: EmailProvider, email_address: str,
                         credentials_dict: dict) -> UserCredentials:
        """Save or update user credentials"""
        # Check if credentials already exist
        existing = self.get_credentials(provider, email_address)

        encrypted_credentials = self._encrypt_credentials(credentials_dict)

        if existing:
            # Update existing credentials
            return self.update(existing.id,
                               credentials_json=encrypted_credentials,
                               is_active=True)
        else:
            # Create new credentials
            return self.create(
                provider=provider,
                email_address=email_address,
                credentials_json=encrypted_credentials,
                is_active=True
            )

    def get_credentials(self, provider: EmailProvider, email_address: str) -> Optional[UserCredentials]:
        """Get user credentials by provider and email_address"""
        return self.session.query(UserCredentials).filter(
            and_(
                UserCredentials.provider == provider,
                UserCredentials.email_address == email_address,
                UserCredentials.is_active == True
            )
        ).first()

    def get_credentials_dict(self, provider: EmailProvider, email_address: str) -> Optional[dict]:
        """Get decrypted credentials as dictionary"""
        credentials = self.get_credentials(provider, email_address)
        if credentials:
            return self._decrypt_credentials(credentials.credentials_json)
        return None


user_credentials_repository: UserCredentialsRepository = UserCredentialsRepository()
