from rosex.modules.advanced_misc import register_advanced_misc_commands
from rosex.modules.antiflood import register_antiflood_commands
from rosex.modules.antiraid import register_antiraid_commands
from rosex.modules.blocklists import register_blocklist_commands
from rosex.modules.captcha import register_captcha_commands
from rosex.modules.cleaning import register_cleaning_commands
from rosex.modules.federations import register_federation_commands
from rosex.modules.import_export import register_import_export_commands
from rosex.modules.languages import register_language_commands
from rosex.modules.locks import register_lock_commands
from rosex.modules.misc_commands import register_misc_commands
from rosex.modules.privacy import register_privacy_commands
from rosex.modules.topics import register_topic_commands
from rosex.modules.administration import register_administration_commands
from rosex.modules.approvals import register_approval_commands
from rosex.modules.connections import register_connection_commands
from rosex.modules.disabling import register_disabling_commands
from rosex.modules.filters import register_filter_commands
from rosex.modules.greetings import register_greeting_commands
from rosex.modules.help import register_help_commands
from rosex.modules.information import register_information_commands
from rosex.modules.logging_channel import register_log_commands
from rosex.modules.notes import register_note_commands
from rosex.modules.pins import register_pin_commands
from rosex.modules.purges import register_purge_commands
from rosex.modules.reports import register_report_commands
from rosex.modules.restrictions import register_restriction_commands
from rosex.modules.rules import register_rule_commands
from rosex.modules.warnings import register_warning_commands
from rosex.telegram.registry import CommandRegistry


def register_all_commands(registry: CommandRegistry) -> None:
    register_help_commands(registry)
    register_information_commands(registry)
    register_rule_commands(registry)
    register_restriction_commands(registry)
    register_connection_commands(registry)
    register_approval_commands(registry)
    register_warning_commands(registry)
    register_report_commands(registry)
    register_purge_commands(registry)
    register_pin_commands(registry)
    register_administration_commands(registry)
    register_log_commands(registry)
    register_disabling_commands(registry)
    register_note_commands(registry)
    register_filter_commands(registry)
    register_greeting_commands(registry)
    register_lock_commands(registry)
    register_blocklist_commands(registry)
    register_antiflood_commands(registry)
    register_antiraid_commands(registry)
    register_captcha_commands(registry)
    register_cleaning_commands(registry)
    register_topic_commands(registry)
    register_language_commands(registry)
    register_federation_commands(registry)
    register_import_export_commands(registry)
    register_privacy_commands(registry)
    register_advanced_misc_commands(registry)
    register_misc_commands(registry)
