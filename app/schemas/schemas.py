from pydantic import BaseModel
from typing import List, Any, Optional
from datetime import datetime

from app.schemas.enums import ProcessingStatus, ActionType, EmailProvider


class ConditionResult(BaseModel):
    condition_id: int
    field: str
    predicate: str
    value: str
    date_unit: Optional[str] = None
    field_value: str
    matches: bool


class RuleConditionsEvaluationResult(BaseModel):
    rule_id: int
    rule_name: str
    predicate: str
    conditions_evaluated: List[ConditionResult] = []
    overall_match: bool = False


class RuleMatch(BaseModel):
    rule_id: int
    rule_name: str
    matched: bool
    conditions_evaluated: List[ConditionResult] = []


class ActionExecuted(BaseModel):
    action_type: ActionType
    target_value: Optional[str] = None
    success: bool = False
    error: Optional[str] = None
    
    class Config:
        use_enum_values = True


class EmailData(BaseModel):
    external_id: str
    thread_id: str
    subject: Optional[str] = None
    sender: str
    recipient: str
    message_body: Optional[str] = None
    received_at: datetime
    is_read: bool
    labels: Optional[str] = None
    provider: EmailProvider = EmailProvider.GMAIL
    email_address: str


class EmailFetchStats(BaseModel):
    total_fetched: int = 0
    new_emails: int = 0
    existing_emails: int = 0
    errors: int = 0
    pages_processed: int = 0


class EmailMessageList(BaseModel):
    messages: List[Any] = []
    next_page_token: Optional[str] = None
    result_size_estimate: int = 0


class ProcessingResult(BaseModel):
    email_id: int
    external_id: str
    rules_matched: List[RuleMatch] = []
    actions_executed: List[ActionExecuted] = []
    processing_status: ProcessingStatus = ProcessingStatus.SUCCESS
    processing_errors: List[Any] = []


class ProcessingStats(BaseModel):
    total_emails: int = 0
    processed_emails: int = 0
    matched_emails: int = 0
    actions_executed: int = 0
    errors: int = 0
    processing_results: List[ProcessingResult] = []


class Labels(BaseModel):
    name: str
    id: str
