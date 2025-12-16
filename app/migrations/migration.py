"""
Database initialization and migration script
Creates tables and inserts seed data
"""

import logging
import sys
from typing import Dict, List

from app.config.config import settings
from app.models.models import Rule
from app.models.session import init_database, reset_database
from app.repositories.rule_repository import RuleRepository
from app.utils.utils import load_json_file


# Add project root to path to import app modules
# sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def create_tables():
    """Create all database tables"""
    try:
        print("Creating database tables...")
        init_database()
        print("Database tables created successfully")
        return True
    except Exception as e:
        print(f"Failed to create tables: {e}")
        return False


def insert_seed_data():
    """Insert sample rules as seed data"""
    try:
        print("Inserting seed data...")

        from app.models.session import session_scope

        with session_scope() as session:
            rule_repo = RuleRepository(session)

            # Sample rules based on the assignment requirements

            # Insert each rule with its conditions and actions
            inserted_rules = []

            rules_data: List[Dict] = load_json_file(settings.SAMPLE_RULES_JSON_FILE_PATH)
            for rule_spec in rules_data:
                try:
                    rule: Rule = rule_repo.create_rule_with_conditions_and_actions(
                        rule_spec['rule_data'],
                        rule_spec['conditions'],
                        rule_spec['actions']
                    )
                    inserted_rules.append(rule)
                    print(f"  Created rule: {rule.name}")
                except Exception as e:
                    print(f"  Failed to create rule {rule_spec['rule_data']['name']}: {e}")

            print(f"Inserted {len(inserted_rules)} sample rules successfully")
            return True

    except Exception as e:
        print(f"Failed to insert seed data: {e}")
        return False


def reset_and_recreate():
    """Reset database and recreate with fresh data"""
    try:
        print("Resetting database (this will delete all existing data)...")
        reset_database()
        print("Database reset completed")
        return True
    except Exception as e:
        print(f"Failed to reset database: {e}")
        return False


def main():
    """Main migration function"""
    print("Starting database migration...")

    # Setup logging
    logging.basicConfig(level=logging.INFO)

    # Check command line arguments
    reset_db = '--reset' in sys.argv or '--recreate' in sys.argv

    if reset_db:
        if not reset_and_recreate():
            return

    # Create tables
    if not create_tables():
        return

    # Insert seed data
    if not insert_seed_data():
        return

    print("Database migration completed successfully!")
    print("\nNext steps:")
    print("1. Set up Gmail authentication: python -m app.auth.gmail_auth setup")
    print("2. Run email fetcher: python scripts/fetch_emails.py")
    print("3. Run rule processor: python scripts/process_emails.py")


if __name__ == "__main__":
    main()
