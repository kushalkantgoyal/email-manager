from enum import Enum


class FieldType(Enum):
    FROM = "from"
    SUBJECT = "subject"
    MESSAGE = "message"
    RECEIVED_AT = "received_at"


class PredicateType(Enum):
    CONTAINS = "contains"
    DOES_NOT_CONTAIN = "does_not_contain"
    EQUALS = "equals"
    DOES_NOT_EQUAL = "does_not_equal"
    LESS_THAN = "less_than"
    GREATER_THAN = "greater_than"


class ActionType(Enum):
    MARK_AS_READ = "mark_as_read"
    MARK_AS_UNREAD = "mark_as_unread"
    MOVE_MESSAGE = "move_message"


class RulePredicate(Enum):
    ALL = "all"
    ANY = "any"


class EmailStatus(Enum):
    READ = "read"
    UNREAD = "unread"


class DateUnit(Enum):
    DAYS = "days"
    MONTHS = "months"


class EmailProvider(Enum):
    GMAIL = "gmail"


class ProcessingStatus(Enum):
    SUCCESS = 'SUCCESS'
    PARTIAL_SUCCESS = 'PARTIAL_SUCCESS'
    ERROR = 'ERROR'
