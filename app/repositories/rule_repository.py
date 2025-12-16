from typing import List, Dict, Any

from sqlalchemy.orm import Session, joinedload

from .base_repository import BaseRepository
from ..models.models import Rule, RuleCondition, RuleAction


class RuleRepository(BaseRepository[Rule]):
    """Repository for Rule model operations"""

    def __init__(self, session: Session = None):
        super().__init__(Rule, session)

    def get_active_rules(self) -> List[Rule]:
        """Get all active rules with their conditions and actions"""
        return self.session.query(Rule).options(
            joinedload(Rule.conditions),
            joinedload(Rule.actions)
        ).filter(Rule.is_active == True).all()

    def create_rule_with_conditions_and_actions(self,
                                                rule_data: Dict[str, Any],
                                                conditions: List[Dict[str, Any]],
                                                actions: List[Dict[str, Any]]) -> Rule:
        """Create a rule with its conditions and actions in a single transaction"""
        # Create the rule
        rule = Rule(**rule_data)
        self.session.add(rule)
        self.session.flush()  # Get the rule ID

        # Create conditions
        for condition_data in conditions:
            condition_data['rule_id'] = rule.id
            condition = RuleCondition(**condition_data)
            self.session.add(condition)

        # Create actions
        for action_data in actions:
            action_data['rule_id'] = rule.id
            action = RuleAction(**action_data)
            self.session.add(action)

        return rule


rule_repository = RuleRepository()
