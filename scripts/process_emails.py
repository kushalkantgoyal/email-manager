#!/usr/bin/env python3
"""
Email Processing Script
Processes emails based on rules and executes actions
"""

import argparse
import logging
from typing import List, Optional

from googleapiclient.errors import HttpError

from app.auth import BaseEmailAuthenticator
from app.auth.email_auth_factory import EmailAuthFactory
from app.models.models import Email, Rule, RuleAction
from app.repositories.email_repository import email_repository
from app.repositories.processed_rule_repository import processed_rule_repository
from app.repositories.rule_repository import rule_repository
from app.schemas.enums import FieldType, PredicateType, ActionType, RulePredicate, DateUnit, EmailProvider, \
    ProcessingStatus
from app.schemas.schemas import ProcessingStats, ProcessingResult, RuleMatch, ActionExecuted, Labels, ConditionResult, \
    RuleConditionsEvaluationResult
from app.utils.constants import USER_ME
from app.utils.logger_utils import setup_logging
from app.utils.utils import (
    evaluate_condition
)


class EmailProcessor:
    """Email rule processor"""

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.authenticator: Optional[BaseEmailAuthenticator] = None
        self.email_provider: Optional[EmailProvider] = None
        self.email_address: Optional[str] = None

    def initialize(self, email_provider: EmailProvider, email_address: str) -> bool:
        """Initialize Gmail service and database"""
        self.email_provider = email_provider
        self.email_address = email_address
        try:
            self.authenticator = EmailAuthFactory.get_authenticator(
                email_provider=email_provider, 
                email_address=email_address
            )
            return True

        except Exception as e:
            self.logger.error(f"Initialization failed: {e}")
            return False

    def evaluate_rule_conditions(self, email: Email, rule: Rule) -> RuleConditionsEvaluationResult:
        """
        Evaluate all conditions for a rule against an email
        
        Returns:
            Dict with evaluation results
        """
        rule_conditions_evaluation_result = RuleConditionsEvaluationResult(
            rule_id=rule.id,
            rule_name=rule.name,
            predicate=rule.predicate,
            conditions_evaluated=[],
            overall_match=False
        )

        try:
            condition_results: List[ConditionResult] = []

            field_mapping = {
                FieldType.FROM: email.sender,
                FieldType.SUBJECT: email.subject,
                FieldType.MESSAGE: email.message_body,
                FieldType.RECEIVED_AT: email.received_at
            }

            # Evaluate each condition
            for condition in rule.conditions:
                field_value = field_mapping.get(FieldType(condition.field_name), "")

                # Evaluate the condition
                matches = evaluate_condition(
                    field_value,
                    condition.value,
                    PredicateType(condition.predicate),
                    DateUnit(condition.date_unit) if condition.date_unit else None
                )

                condition_result = ConditionResult(
                    condition_id=condition.id,
                    field=condition.field_name,
                    predicate=condition.predicate,
                    value=condition.value,
                    date_unit=condition.date_unit,
                    field_value=str(field_value),
                    matches=matches
                )

                condition_results.append(condition_result)

            rule_conditions_evaluation_result.conditions_evaluated = condition_results

            # Determine overall match based on rule predicate
            if rule.predicate == RulePredicate.ALL:
                # All conditions must match
                rule_conditions_evaluation_result.overall_match = all(c.matches for c in condition_results)
            else:  # ANY
                # At least one condition must match
                rule_conditions_evaluation_result.overall_match = any(c.matches for c in condition_results)

            return rule_conditions_evaluation_result

        except Exception as e:
            self.logger.error(f"Error evaluating rule {rule.id}: {e}")
            rule_conditions_evaluation_result.error = str(e)
            return rule_conditions_evaluation_result

    def execute_action(self, email: Email, action: RuleAction) -> ActionExecuted:
        """
        Execute a Gmail action on an email
        
        Returns:
            Dict with execution result
        """
        result = ActionExecuted(
            action_type=ActionType(action.action_type),
            target_value=action.target_value,
            success=False,
            error=None
        )

        try:
            if action.action_type == ActionType.MARK_AS_READ:

                # Remove UNREAD label
                self.authenticator.remove_labels(user_id=USER_ME, external_id=email.external_id, labels=['UNREAD'])

                # Update local database
                email_repository.mark_as_read(email.id)
                result.success = True

            elif action.action_type == ActionType.MARK_AS_UNREAD:
                # Add UNREAD label
                self.authenticator.add_labels(user_id=USER_ME, external_id=email.external_id, labels=['UNREAD'])

                # Update local database
                email_repository.mark_as_unread(email.id)
                result.success = True

            elif action.action_type == ActionType.MOVE_MESSAGE:
                target_folder = action.target_value or 'Archive'

                # Map common folder names to Gmail label IDs
                label_mapping = {
                    'Archive': None,  # Will be handled specially
                    'Trash': 'TRASH',
                    'Spam': 'SPAM',
                    'Important': 'IMPORTANT',
                    'Starred': 'STARRED',
                    'Sent': 'SENT',
                    'Draft': 'DRAFT'
                }

                try:
                    if target_folder == 'Archive':
                        # For Archive, just remove INBOX label (Gmail's way of archiving)
                        self.authenticator.remove_labels(user_id=USER_ME, external_id=email.external_id,
                                                         labels=['INBOX'])

                        result.success = True
                    elif target_folder in label_mapping and label_mapping[target_folder]:
                        # Use built-in Gmail labels
                        target_label_id = label_mapping[target_folder]
                        self.authenticator.add_labels(user_id=USER_ME, external_id=email.external_id,
                                                      labels=[target_label_id])
                        self.authenticator.remove_labels(user_id=USER_ME, external_id=email.external_id,
                                                         labels=['INBOX'])

                        result.success = True
                    else:
                        # Try to find or create custom label
                        labels: List[Labels] = []
                        try:
                            labels = self.authenticator.get_all_labels(user_id=USER_ME)
                        except HttpError as e:
                            f"Failed to fetch labels: {e}"

                        target_label_id = None

                        # Look for existing label
                        for label in labels:
                            if label.name == target_folder:
                                target_label_id = label.id
                                break

                        # Create label if it doesn't exist
                        if not target_label_id:
                            try:
                                target_label_id = self.authenticator.create_label(user_id=USER_ME,
                                                                                  label_name=target_folder)
                                self.logger.info(f"Created new label: {target_folder}")
                            except HttpError as e:
                                result.error = f"Failed to create label '{target_folder}': {e}"
                                return result

                        # Apply the label
                        self.authenticator.add_labels(user_id=USER_ME, external_id=email.external_id,
                                                      labels=[target_label_id])
                        self.authenticator.remove_labels(user_id=USER_ME, external_id=email.external_id,
                                                         labels=['INBOX'])

                        result.success = True

                except HttpError as e:
                    result.error = f"Gmail API error: {e}"

            else:
                result.error = f"Unsupported action type: {action.action_type}"

        except HttpError as e:
            result.error = f"Gmail API error: {e}"
        except Exception as e:
            result.error = f"Unexpected error: {e}"

        return result

    def process_email_against_rules(self, email: Email, rules: List[Rule]) -> ProcessingResult:
        """
        Process a single email against all rules
        
        Returns:
            Dict with processing results
        """
        processing_result = ProcessingResult(
            email_id=email.id,
            external_id=email.external_id
        )

        try:
            for rule in rules:
                # Skip if this email was already processed by this rule
                if processed_rule_repository.has_email_been_processed_by_rule(email.id, rule.id):
                    self.logger.debug(f"Email {email.id} already processed by rule {rule.id}")
                    continue

                # Evaluate rule conditions
                rule_evaluation: RuleConditionsEvaluationResult = self.evaluate_rule_conditions(email, rule)

                rule_match = RuleMatch(
                    rule_id=rule.id,
                    rule_name=rule.name,
                    matched=rule_evaluation.overall_match,
                    conditions_evaluated=rule_evaluation.conditions_evaluated
                )

                processing_result.rules_matched.append(rule_match)

                # If rule matches, execute actions
                if rule_evaluation.overall_match:
                    self.logger.info(f"Rule '{rule.name}' matched for email {email.external_id}")

                    executed_actions: List[ActionExecuted] = []

                    for action in rule.actions:
                        self.logger.info(f"Executing action: {action.action_type}")

                        action_result: ActionExecuted = self.execute_action(email, action)
                        executed_actions.append(action_result)

                        if action_result.success:
                            self.logger.info(f"Action {action.action_type} executed successfully")
                        else:
                            self.logger.error(f"Action {action.action_type} failed: {action_result.error}")
                            processing_result.processing_errors.append(action_result.error)

                    processing_result.actions_executed.extend(executed_actions)

                    # Record that this rule was processed for this email
                    processed_rule_repository.record_rule_processing(
                        email.id, rule.id, [action.model_dump() for action in executed_actions]
                    )

            # Set overall status
            if processing_result.processing_errors:
                processing_result.processing_status = ProcessingStatus.PARTIAL_SUCCESS

            return processing_result

        except Exception as e:
            self.logger.error(f"Error processing email {email.id}: {e}")
            processing_result.processing_status = ProcessingStatus.ERROR
            processing_result.processing_errors.append(str(e))
            return processing_result

    def process_emails_batch(self, max_limit: int = 100) -> ProcessingStats:
        """
        Process a batch of emails against all active rules
        
        Args:
            max_limit: Maximum number of emails to process
            
        Returns:
            ProcessingStats with batch processing results
        """
        processing_stats = ProcessingStats()

        try:
            # Get active rules
            active_rules: List[Rule] = rule_repository.get_active_rules()
            if not active_rules:
                self.logger.warning("No active rules found")
                return processing_stats

            self.logger.info(f"Found {len(active_rules)} active rules")

            # Get emails that haven't been processed
            emails: List[Email] = email_repository.get_emails_without_processed_rules(
                provider=self.email_provider, email_address=self.email_address, limit=max_limit, offset=0)
            processing_stats.total_emails = len(emails)

            if not emails:
                self.logger.info("No unprocessed emails found")
                return processing_stats

            self.logger.info(f"Processing {len(emails)} emails")

            # Process each email
            for email in emails:
                try:
                    result: ProcessingResult = self.process_email_against_rules(email, active_rules)
                    processing_stats.processing_results.append(result)

                    # Update statistics
                    processing_stats.processed_emails += 1

                    if any(rule.matched for rule in result.rules_matched):
                        processing_stats.matched_emails += 1

                    processing_stats.actions_executed += len(result.actions_executed)

                    if result.processing_errors:
                        processing_stats.errors += len(result.processing_errors)

                    # Log progress
                    if processing_stats.processed_emails % 10 == 0:
                        self.logger.info(
                            f"Processed {processing_stats.processed_emails}/{processing_stats.total_emails} emails")

                except Exception as e:
                    self.logger.error(f"Error processing email {email.id}: {e}")
                    processing_stats.errors += 1

            return processing_stats

        except Exception as e:
            self.logger.error(f"Error in batch processing: {e}")
            processing_stats.errors += 1
            return processing_stats


def print_processing_stats(processing_stats: ProcessingStats):
    """Print processing statistics"""
    print("\nEmail Processing Statistics:")
    print(f"  Total Emails: {processing_stats.total_emails}")
    print(f"  Processed Emails: {processing_stats.processed_emails}")
    print(f"  Matched Emails: {processing_stats.matched_emails}")
    print(f"  Actions Executed: {processing_stats.actions_executed}")
    print(f"  Errors: {processing_stats.errors}")

    if processing_stats.processing_results:
        print("\nProcessing Details:")
        for result in processing_stats.processing_results[:5]:  # Show first 5
            email_id = result.external_id
            matched_rules = [r.rule_name for r in result.rules_matched if r.matched]
            actions = len(result.actions_executed)

            if matched_rules:
                print(f"  {email_id}: Matched {len(matched_rules)} rules, {actions} actions")
                for rule_name in matched_rules:
                    print(f"      - {rule_name}")


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Process emails based on rules')
    parser.add_argument('--max-limit', '-ml', type=int, default=100,
                        help='Maximum number of emails to process (default: 100)')
    parser.add_argument('--verbose', '-v', action='store_true',
                        help='Enable verbose logging')
    parser.add_argument('--email-provider', '-ep', action='store_true', default="GMAIL",
                        help='Email provider to be used (GMAIL/OUTLOOK) (default: GMAIL)')
    parser.add_argument('--email-address', '-e', required=True,
                        help='Email address for credential lookup')

    args = parser.parse_args()

    # Setup logging
    log_level = 'DEBUG' if args.verbose else 'INFO'
    setup_logging(log_level)

    if not args.email_address:
        raise ValueError("Email-address is required!!!")

    print("Starting email processing...")

    # Initialize processor
    processor = EmailProcessor()

    if not processor.initialize(
        email_provider=EmailProvider[args.email_provider], 
        email_address=args.email_address
    ):
        print("Failed to initialize email processor")
        return 1

    print("Email processor initialized")

    processing_stats: ProcessingStats = processor.process_emails_batch(max_limit=args.max_limit)

    print_processing_stats(processing_stats=processing_stats)

    if processing_stats.errors > 0:
        print(f"Completed with {processing_stats.errors} errors")
        return 1
    else:
        print("Email processing completed successfully!")
        return 0


if __name__ == "__main__":
    exit(main())
