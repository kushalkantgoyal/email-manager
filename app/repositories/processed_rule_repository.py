from datetime import datetime
from typing import List, Dict, Any

from sqlalchemy import and_
from sqlalchemy.orm import Session

from .base_repository import BaseRepository
from ..models.models import ProcessedRule


class ProcessedRuleRepository(BaseRepository[ProcessedRule]):
    """Repository for ProcessedRule model operations"""

    def __init__(self, session: Session = None):
        super().__init__(ProcessedRule, session)

    def has_email_been_processed_by_rule(self, id: int, rule_id: int) -> bool:
        """Check if an email has been processed by a specific rule"""
        return self.session.query(ProcessedRule).filter(
            and_(
                ProcessedRule.email_id == id,
                ProcessedRule.rule_id == rule_id
            )
        ).first() is not None

    def record_rule_processing(self, id: int, rule_id: int,
                               actions_executed: List[Dict[str, Any]]) -> ProcessedRule:
        """Record that a rule has been processed for an email"""
        import json
        from ..models.session import session_scope

        with session_scope() as session:
            processed_rule = ProcessedRule(
                email_id=id,
                rule_id=rule_id,
                actions_executed=json.dumps(actions_executed),
                processed_at=datetime.utcnow()
            )

            session.add(processed_rule)
            session.flush()
            session.refresh(processed_rule)
            # Detach from session to avoid persistence issues
            session.expunge(processed_rule)
            return processed_rule


processed_rule_repository = ProcessedRuleRepository()
