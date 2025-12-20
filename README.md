# Email Manager

A standalone Python application that integrates with Gmail API to perform rule-based operations on emails. This project
fetches emails from Gmail, stores them in a database, and processes them according to configurable rules.

## Features

- 🔐 **Gmail API Integration**: Secure OAuth2 authentication with Gmail
- **Email Fetching**: Retrieve emails from Gmail and store in local database
- 🔍 **Rule-Based Processing**: Configure custom rules to automatically process emails
- 📁 **Email Actions**: Mark as read/unread, move to folders/labels
- 🗄️ **Database Storage**: SQLAlchemy-based data persistence with SQLite (configurable)
- **Processing Statistics**: Track rule execution and email processing stats
- 🏗️ **Modular Architecture**: Clean separation of concerns with repositories and services

## Project Structure

```
email-manager/
├── app/
│   ├── auth/                 # Gmail authentication
│   │   ├── email_auth_factory.py # Email Authentication Factory
│   │   └── base_auth.py # Base auth class to be inherited by child classes
│   │   └── gmail_auth.py # Auth class for gmail
│   ├── config/    # Configuration / Env Variables
│   │   └── config.py
│   ├── models/              # Database models and session management
│   │   ├── models.py
│   │   └── session.py
│   ├── repositories/        # Data access layer
│   │   ├── base_repository.py
│   │   ├── email_repository.py
│   │   ├── rule_repository.py
│   │   ├── rule_condition_repository.py
│   │   ├── rule_action_repository.py
│   │   └── processed_rule_repository.py
│   ├── schemas/             # Pydantic schemas for validation
│   │   ├── schemas.py
│   │   └── enums.py
│   ├── utils/               # Utility functions
│   │   ├── logger_utils.py
│   │   └── utils.py
│   ├── migrations/          # Database initialization
│   │   └── migration.py
│   │   └── sample_rules.json
├── scripts/                 # Main application scripts
│   ├── fetch_emails.py      # Email fetcher script
│   └── process_emails.py    # Rule processor script
├── Pipfile         # Python dependencies
├── Pipfile.lock         # Python dependencies lock file
└── README.md               # This file
```

## Pre-requisites

1. Git
2. Pipenv
3. Python 3.10

## Installation

1. **Clone the repository**:

```bash
git clone git@github.com:kushalkantgoyal/email-manager.git
cd email-manager
```

3. **Install dependencies**:

```bash
pipenv install
```

4. **Setup Gmail API credentials**:
    - Go to [Google Cloud Console](https://console.cloud.google.com/)
    - Create a new project or select existing one
    - Enable Gmail API
    - Create OAuth 2.0 credentials (Desktop application)
    - Download credentials and save as `credentials.json` in the project root

## Setup and Configuration

### 1. Initialize Database

```bash
python -m app.migrations.migration
```

This will:

- Create all necessary database tables
- Insert sample rules for testing
- Verify database setup

### 2. Setup Gmail Authentication

```bash
python -m app.auth.gmail_auth
```

This will open a browser window for OAuth authorization and test the connection.

## Usage

### Fetch Emails

```bash
# Fetch emails from inbox. Default max-page is 1 and limit-per-page is 100
python -m scripts.fetch_emails -e unknown@gmail.com

# Fetch specific number of emails. Default max-page is 1.
python -m scripts.fetch_emails -e unknown@gmail.com --limit-per-page 50 --max-page 1

# Fetch recent emails (last 24 hours)
python -m scripts.fetch_emails -e unknown@gmail.com --recent 24

# Use custom Gmail query
python -m scripts.fetch_emails -e unknown@gmail.com --query "from:no-reply@accounts.google.com"
python -m scripts.fetch_emails -e unknown@gmail.com --query "after:2025/12/16 before:2025/12/19"

# Enable verbose logging
python -m scripts.fetch_emails --verbose
```

### Process Emails with Rules

```bash
# Process emails with database rules
python -m scripts.process_emails -e unknown@gmail.com

# Process limited number of emails
python -m scripts.process_emails -e unknown@gmail.com --max-limit 50 

# Process emails from another provider. Default (GMAIL)
python -m scripts.process_emails -e unknown@gmail.com --email-provider GMAIL 

# Enable verbose logging
python -m scripts.process_emails -e unknown@gmail.com --verbose
```

## Rule Configuration

Rules can be configured in JSON format or stored in the database. Each rule consists of:

### Rule Structure

```json
{
   "rule_data": {
      "name": "Rule Name",
      "description": "Rule description",
      "predicate": "all | any",
      "is_active": true
   },
   "conditions": [
      {
         "field": "from | subject | message | received_at",
         "predicate": "contains",
         "value": "example.com",
         "date_unit": "days | months"
      }
   ],
   "actions": [
      {
         "type": "mark_as_read"
      },
      {
         "type": "move_message",
         "target": "Archive"
      }
   ]
}
```

### Available Fields

- `from`: Email sender
- `subject`: Email subject line
- `message`: Email body content
- `received_at`: Email received date/time

### Available Predicates

**For string fields (from, subject, message):**

- `contains`: Field contains the value
- `does_not_contain`: Field does not contain the value
- `equals`: Field equals the value exactly
- `does_not_equal`: Field does not equal the value

**For date fields (received_at):**

- `less_than`: Email is newer than X days/months
- `greater_than`: Email is older than X days/months

### Available Actions

- `mark_as_read`: Mark email as read
- `mark_as_unread`: Mark email as unread
- `move_message`: Move email to specified folder/label (requires `target`)

### Rule Predicates

- `all`: All conditions must match
- `any`: At least one condition must match

## Database

The application uses SQLAlchemy ORM with the following models:

- **Email**: Stores email data from Gmail
- **Rule**: Defines processing rules
- **RuleCondition**: Individual rule conditions
- **RuleAction**: Actions to execute when rules match
- **ProcessedRule**: Tracks which rules have been applied to which emails

## Environment Variables

- `DATABASE_PATH`: Path of the database file to be stored of SQLite
- `CREDENTIALS_JSON_PATH`: Path of the GMAIL Oauth credentials
- `ENCRYPTION_KEY`: Key to encrypt the credentials to be stored in db.
- `REDIRECT_HOST`: Host on which Gmail Auth Server will redirect with the code
- `REDIRECT_PORT`: Port on which Gmail Auth Server will redirect with the code
- `SAMPLE_RULES_JSON_FILE_PATH`: Sample rules json file path to be migrated to db as seed data

## Security Considerations

- OAuth2 tokens are stored locally in `token.json`
- Never commit `credentials.json` or `token.json` to version control
- Database stores email content locally - ensure appropriate access controls
- Consider encrypting sensitive data in production environments

## Troubleshooting

### Common Issues

1. **Authentication Errors**:
    - Ensure `credentials.json` has correct OAuth2 credentials
    - Check that Gmail API is enabled in Google Cloud Console
    - Verify redirect URIs in OAuth2 configuration

2. **Database Errors**:
    - Run migration script: `python -m app.migrations.init_db --reset`
    - Check database file permissions for SQLite

3. **Gmail API Quotas**:
    - Monitor API usage in Google Cloud Console
    - Implement delays between API calls if needed

4. **Rule Processing Issues**:
    - Check rule syntax in JSON files
    - Verify field names and predicates are correct
    - Enable verbose logging for debugging

### Logging

Enable verbose logging for debugging:

```bash
python -m scripts.fetch_emails --verbose
python -m scripts.process_emails --verbose
```

### Code Formatting

pep8 standards are used

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- Google Gmail API documentation
- SQLAlchemy ORM
- Pydantic for data validation

---

For questions or support, please open an issue on the repository.

## TODO:

1. Create a central account and the FK of it in email, user_credentials, rules etc. tables
2. 