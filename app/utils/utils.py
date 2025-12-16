import base64
import html
import json
import logging
import re
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Dict, Any, List, Optional

from dateutil import parser as date_parser
from dateutil.relativedelta import relativedelta

from app.schemas.enums import FieldType, PredicateType, DateUnit


def parse_date_string(date_string: str) -> Optional[datetime]:
    """Parse various date string formats to datetime object"""
    if not date_string:
        return None

    try:
        # Try email date format first
        return parsedate_to_datetime(date_string)
    except (ValueError, TypeError):
        pass

    try:
        # Try ISO format and other common formats
        return date_parser.parse(date_string)
    except (ValueError, TypeError):
        pass

    # Try custom formats
    formats = [
        '%Y-%m-%d %H:%M:%S',
        '%Y-%m-%d',
        '%d/%m/%Y %H:%M:%S',
        '%d/%m/%Y',
        '%m/%d/%Y %H:%M:%S',
        '%m/%d/%Y',
        '%Y-%m-%d %H:%M:%S.%f',
        '%Y-%m-%dT%H:%M:%S',
        '%Y-%m-%dT%H:%M:%SZ',
        '%Y-%m-%dT%H:%M:%S.%fZ'
    ]

    for fmt in formats:
        try:
            return datetime.strptime(date_string, fmt)
        except ValueError:
            continue

    logging.warning(f"Unable to parse date string: {date_string}")
    return None


def datetime_to_iso_string(dt: datetime) -> str:
    """Convert datetime to ISO format string"""
    if not dt:
        return ""
    return dt.isoformat()


def decode_base64_content(content: str) -> str:
    """Decode base64 encoded email content"""
    try:
        # Handle URL-safe base64 encoding used by Gmail API
        content = content.replace('-', '+').replace('_', '/')

        # Add padding if necessary
        padding = 4 - (len(content) % 4)
        if padding != 4:
            content += '=' * padding

        decoded_bytes = base64.b64decode(content)
        return decoded_bytes.decode('utf-8', errors='ignore')
    except Exception as e:
        logging.warning(f"Failed to decode base64 content: {e}")
        return content


def clean_email_content(content: str) -> str:
    """Clean and normalize email content"""
    if not content:
        return ""

    # Decode HTML entities
    content = html.unescape(content)

    # Remove excessive whitespace
    content = re.sub(r'\s+', ' ', content)

    # Remove HTML tags (basic cleaning)
    content = re.sub(r'<[^>]+>', '', content)

    return content.strip()


def extract_email_address(email_string: str) -> str:
    """Extract email address from string like 'Name <email@domain.com>'"""
    if not email_string:
        return ""

    # Look for email pattern
    email_pattern = r'<([^>]+@[^>]+)>'
    match = re.search(email_pattern, email_string)

    if match:
        return match.group(1)

    # If no angle brackets, check if the whole string is an email
    if '@' in email_string and '.' in email_string:
        # Basic email validation
        simple_email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if re.match(simple_email_pattern, email_string.strip()):
            return email_string.strip()

    return email_string


def validate_email_address(email: str) -> bool:
    """Validate email address format"""
    if not email:
        return False

    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email.strip()) is not None


def normalize_subject(subject: str) -> str:
    """Normalize email subject by removing Re:, Fwd: prefixes"""
    if not subject:
        return ""

    # Remove common prefixes (case insensitive)
    prefixes = [r're:\s*', r'fwd?:\s*', r'fw:\s*']

    for prefix in prefixes:
        subject = re.sub(prefix, '', subject, flags=re.IGNORECASE)

    return subject.strip()


def calculate_date_threshold(value: str, unit: DateUnit, reference_date: datetime = None) -> datetime:
    """Calculate date threshold for date-based conditions"""
    if reference_date is None:
        reference_date = datetime.utcnow()

    try:
        amount = int(value)
    except ValueError:
        raise ValueError(f"Invalid numeric value for date calculation: {value}")

    if unit == DateUnit.DAYS:
        return reference_date - timedelta(days=amount)
    elif unit == DateUnit.MONTHS:
        return reference_date - relativedelta(months=amount)
    else:
        raise ValueError(f"Unsupported date unit: {unit}")


def evaluate_condition(email_field_value: Any, condition_value: str,
                       predicate: PredicateType, date_unit: DateUnit = None) -> bool:
    """Evaluate a single condition against an email field"""
    if email_field_value is None:
        email_field_value = ""

    # Convert to string for string operations
    if isinstance(email_field_value, datetime):
        # For date comparisons
        if predicate in [PredicateType.LESS_THAN, PredicateType.GREATER_THAN]:
            if not date_unit:
                raise ValueError("Date unit required for date comparisons")

            threshold_date = calculate_date_threshold(condition_value, date_unit)

            if predicate == PredicateType.LESS_THAN:
                return email_field_value < threshold_date
            else:  # GREATER_THAN
                return email_field_value > threshold_date

        # Convert datetime to string for other operations
        email_field_value = email_field_value.isoformat()

    email_field_str = str(email_field_value).lower()
    condition_value_str = str(condition_value).lower()

    if predicate == PredicateType.CONTAINS:
        return condition_value_str in email_field_str
    elif predicate == PredicateType.DOES_NOT_CONTAIN:
        return condition_value_str not in email_field_str
    elif predicate == PredicateType.EQUALS:
        return email_field_str == condition_value_str
    elif predicate == PredicateType.DOES_NOT_EQUAL:
        return email_field_str != condition_value_str
    else:
        raise ValueError(f"Unsupported predicate for string comparison: {predicate}")


def load_json_file(file_path: str) -> Any:
    """Load and parse JSON file with error handling"""
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            return json.load(file)
    except FileNotFoundError:
        raise FileNotFoundError(f"JSON file not found: {file_path}")
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in file {file_path}: {e}")
    except Exception as e:
        raise RuntimeError(f"Error reading JSON file {file_path}: {e}")


def save_json_file(data: Dict[str, Any], file_path: str) -> None:
    """Save data to JSON file with error handling"""
    try:
        with open(file_path, 'w', encoding='utf-8') as file:
            json.dump(data, file, indent=2, ensure_ascii=False, default=str)
    except Exception as e:
        raise RuntimeError(f"Error saving JSON file {file_path}: {e}")


def chunk_list(items: List[Any], chunk_size: int) -> List[List[Any]]:
    """Split list into chunks of specified size"""
    return [items[i:i + chunk_size] for i in range(0, len(items), chunk_size)]


def format_file_size(size_bytes: int) -> str:
    """Format file size in human readable format"""
    if size_bytes == 0:
        return "0 B"

    units = ["B", "KB", "MB", "GB", "TB"]
    unit_index = 0

    while size_bytes >= 1024 and unit_index < len(units) - 1:
        size_bytes /= 1024
        unit_index += 1

    return f"{size_bytes:.2f} {units[unit_index]}"


def generate_unique_id() -> str:
    """Generate a unique ID based on timestamp"""
    return datetime.utcnow().strftime('%Y%m%d_%H%M%S_%f')


def validate_rule_json_structure(rule_data: Dict[str, Any]) -> List[str]:
    """Validate the structure of a rule JSON object"""
    errors = []

    # Required fields
    required_fields = ['name', 'predicate', 'conditions', 'actions']
    for field in required_fields:
        if field not in rule_data:
            errors.append(f"Missing required field: {field}")

    # Validate predicate
    if 'predicate' in rule_data:
        if rule_data['predicate'] not in ['all', 'any']:
            errors.append("Predicate must be 'all' or 'any'")

    # Validate conditions
    if 'conditions' in rule_data:
        if not isinstance(rule_data['conditions'], list) or not rule_data['conditions']:
            errors.append("Conditions must be a non-empty list")
        else:
            for i, condition in enumerate(rule_data['conditions']):
                if not isinstance(condition, dict):
                    errors.append(f"Condition {i + 1} must be an object")
                    continue

                required_condition_fields = ['field', 'predicate', 'value']
                for field in required_condition_fields:
                    if field not in condition:
                        errors.append(f"Condition {i + 1} missing required field: {field}")

    # Validate actions
    if 'actions' in rule_data:
        if not isinstance(rule_data['actions'], list) or not rule_data['actions']:
            errors.append("Actions must be a non-empty list")
        else:
            for i, action in enumerate(rule_data['actions']):
                if not isinstance(action, dict):
                    errors.append(f"Action {i + 1} must be an object")
                    continue

                if 'type' not in action:
                    errors.append(f"Action {i + 1} missing required field: type")

                # Check if move_message action has target
                if action.get('type') == 'move_message' and not action.get('target'):
                    errors.append(f"Action {i + 1} of type 'move_message' requires 'target' field")

    return errors


def create_processing_summary(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Create a summary of email processing results"""
    total_emails = len(results)
    successful_processing = sum(1 for r in results if r.get('processing_status') == 'success')
    failed_processing = total_emails - successful_processing

    total_actions_executed = sum(len(r.get('actions_executed', [])) for r in results)

    rules_applied = set()
    for result in results:
        for rule_match in result.get('rules_matched', []):
            if rule_match.get('matched'):
                rules_applied.add(rule_match.get('rule_id'))

    return {
        'total_emails_processed': total_emails,
        'successful_processing': successful_processing,
        'failed_processing': failed_processing,
        'total_actions_executed': total_actions_executed,
        'unique_rules_applied': len(rules_applied),
        'processing_timestamp': datetime.utcnow().isoformat()
    }
