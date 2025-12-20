from typing import List, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from .base_repository import BaseRepository
from ..models.models import Email
from ..schemas.enums import EmailProvider


class EmailRepository(BaseRepository[Email]):
    """Repository for Email model operations"""

    def __init__(self, session: Session = None):
        super().__init__(Email, session)

    def mark_as_read(self, id: int) -> bool:
        """Mark email as read"""
        return self.update(id=id, is_read=True) is not None

    def mark_as_unread(self, id: int) -> bool:
        """Mark email as unread"""
        return self.update(id=id, is_read=False) is not None

    def get_emails_without_processed_rules(self, provider: EmailProvider,
                                           email_address: str,
                                           limit: int = None, offset: int = 0) -> List[Email]:
        """Get emails that haven't been processed by any rules"""
        query = (self.session.query(Email)
                 .filter(Email.provider == provider)
                 .filter(Email.email_address == email_address)
                 .filter(~Email.processed_rules.any())
                 .order_by(desc(Email.received_at))
                 .offset(offset))
        if limit:
            query = query.limit(limit)

        return query.all()

    def email_exists_by_provider_external_id(self, provider: EmailProvider,
                                             email_address: str, external_id: str, ) -> bool:
        """Check if email exists by external ID"""
        return self.session.query(Email).filter(
            Email.external_id == external_id,
            Email.email_address == email_address,
            Email.provider == provider
        ).first() is not None

    def get_emails_by_provider(self, provider: EmailProvider, limit: int = None, offset: int = 0) -> List[Email]:
        """Get emails filtered by provider"""
        query = self.session.query(Email).filter(Email.provider == provider).order_by(desc(Email.received_at))
        
        if offset:
            query = query.offset(offset)
        if limit:
            query = query.limit(limit)
            
        return query.all()


email_repository = EmailRepository()
