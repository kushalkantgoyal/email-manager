from datetime import datetime

from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Enum, UniqueConstraint
from sqlalchemy.orm import relationship

from app.models.base_model import BaseModel
from app.schemas.enums import RulePredicate, FieldType, PredicateType, DateUnit, ActionType, EmailProvider


class Email(BaseModel):
    __tablename__ = 'emails'

    provider = Column(Enum(EmailProvider), nullable=False, default=EmailProvider.GMAIL, index=True)
    email_address = Column(String(255), nullable=False, index=True)
    external_id = Column(String(255), nullable=False, index=True)
    thread_id = Column(String(255), nullable=False, index=True)
    subject = Column(String(500))
    sender = Column(String(255), nullable=False, index=True)
    recipient = Column(String(255))
    message_body = Column(Text)
    received_at = Column(DateTime, nullable=False, index=True)
    is_read = Column(Boolean, default=False, nullable=False)
    labels = Column(String(500))

    # Relationship with processed rules
    processed_rules = relationship("ProcessedRule", back_populates="email")

    # Constraints
    __table_args__ = (
        UniqueConstraint('provider', 'email_address', 'external_id', name='uq_email_provider_address_external_id'),
    )


class Rule(BaseModel):
    __tablename__ = 'rules'

    name = Column(String(255), nullable=False)
    description = Column(Text)
    predicate = Column(Enum(RulePredicate), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    # Relationships
    conditions = relationship("RuleCondition", back_populates="rule")
    actions = relationship("RuleAction", back_populates="rule")
    processed_rules = relationship("ProcessedRule", back_populates="rule")


class RuleCondition(BaseModel):
    __tablename__ = 'rule_conditions'

    rule_id = Column(Integer, ForeignKey('rules.id'), nullable=False)
    field_name = Column(Enum(FieldType), nullable=False)
    predicate = Column(Enum(PredicateType), nullable=False)
    value = Column(String(500), nullable=False)
    date_unit = Column(Enum(DateUnit))

    # Relationships
    rule = relationship("Rule", back_populates="conditions")


class RuleAction(BaseModel):
    __tablename__ = 'rule_actions'

    rule_id = Column(Integer, ForeignKey('rules.id'), nullable=False)
    action_type = Column(Enum(ActionType), nullable=False)
    target_value = Column(String(255))  # mailbox name for move_message action

    # Relationships
    rule = relationship("Rule", back_populates="actions")


class UserCredentials(BaseModel):
    __tablename__ = 'user_credentials'

    provider = Column(Enum(EmailProvider), nullable=False, index=True)
    email_address = Column(String(255), nullable=False, index=True)
    credentials_json = Column(Text, nullable=False)  # Encrypted JSON credentials
    is_active = Column(Boolean, default=True, nullable=False)

    # Constraints
    __table_args__ = (
        UniqueConstraint('provider', 'email_address', name='uq_provider_email'),
    )


class ProcessedRule(BaseModel):
    __tablename__ = 'processed_rules'

    email_id = Column(Integer, ForeignKey('emails.id'), nullable=False)
    rule_id = Column(Integer, ForeignKey('rules.id'), nullable=False)
    processed_at = Column(DateTime, default=datetime.utcnow)
    actions_executed = Column(Text)  # JSON string of executed actions

    # Relationships
    email = relationship("Email", back_populates="processed_rules")
    rule = relationship("Rule", back_populates="processed_rules")
