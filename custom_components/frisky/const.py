"""Constants for Frisky."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "frisky"

PARTNER_A: Final = "partner_a"
PARTNER_B: Final = "partner_b"
PARTNER_IDS: Final = (PARTNER_A, PARTNER_B)

CONF_PARTNERS: Final = "partners"
CONF_NAME: Final = "name"
CONF_USER_ID: Final = "user_id"
CONF_NOTIFY_SERVICE: Final = "notify_service"

# Options keys (08-configuration-flow)
OPT_MOODS: Final = "moods"
OPT_PARTNER_SETTINGS: Final = "partner_settings"
OPT_MESSAGES: Final = "messages"
OPT_ACTION_LABELS: Final = "action_labels"
OPT_DEBOUNCE: Final = "debounce_seconds"
OPT_MATCH_HOLD: Final = "match_hold_minutes"
OPT_CLEAR_AFTER_MATCH: Final = "clear_after_match_minutes"
OPT_EXPIRY_REMINDER: Final = "expiry_reminder_minutes"
OPT_DAILY_RESET: Final = "daily_reset_time"
OPT_RECIPROCAL: Final = "reciprocal_sharing"
OPT_NUDGE_NOTIFICATIONS: Final = "nudge_notifications"
OPT_RETENTION: Final = "statistics_retention_days"
OPT_SUMMARY: Final = "statistics_summary"
OPT_SUMMARY_TIME: Final = "summary_time"
OPT_LANGUAGE: Final = "language"  # seed language, also used for plural rules
OPT_RECORD_NUDGE: Final = "record_nudge"
OPT_DURATION_PRESETS: Final = "duration_presets"
OPT_DASHBOARD_PATH: Final = "dashboard_path"  # opened by tapping a notification

# Per-partner keys
P_DEFAULT_DURATION: Final = "default_duration_minutes"
P_SELF_CONFIRMATION: Final = "self_confirmation"
P_QUIET_HOURS: Final = "quiet_hours"

DEFAULT_DURATION_MINUTES: Final = 15  # LIFE-2
DEFAULT_DURATION_PRESETS: Final = (15, 30, 60, 120, 240)  # LIFE-3

STORAGE_VERSION: Final = 1
STATE_HIDDEN: Final = "hidden"
STATE_NOT_SET: Final = "not_set"

EVENT_MOBILE_APP_ACTION: Final = "mobile_app_notification_action"
ACTION_PREFIX: Final = "FRISKY"
CLEAR_NOTIFICATION: Final = "clear_notification"
