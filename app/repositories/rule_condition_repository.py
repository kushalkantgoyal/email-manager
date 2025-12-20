from sqlalchemy.orm import Session

from .base_repository import BaseRepository
from ..models.models import RuleCondition


class RuleConditionRepository(BaseRepository[RuleCondition]):
    """Repository for RuleCondition model operations"""

    def __init__(self, session: Session = None):
        super().__init__(RuleCondition, session)


rule_condition_repository = RuleConditionRepository()
