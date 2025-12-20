from sqlalchemy.orm import Session

from .base_repository import BaseRepository
from ..models.models import RuleAction


class RuleActionRepository(BaseRepository[RuleAction]):
    """Repository for RuleAction model operations"""

    def __init__(self, session: Session = None):
        super().__init__(RuleAction, session)


rule_action_repository = RuleActionRepository()
