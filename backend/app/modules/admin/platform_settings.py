"""Admin-editable platform settings (commission, fee rules, attendance rules, GST...).

Read a value anywhere with `get_setting(db, "fees.late_fee")`. Values live in the
platform_settings table; a key that was never saved returns its default below.
"""

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import RuleViolation
from app.modules.admin.models import PlatformSetting
from app.modules.users.models import User


@dataclass(frozen=True)
class SettingDef:
    default: Any
    kind: str  # "int" | "number" | "bool" | "text"
    label: str
    group: str
    minimum: float | None = None
    maximum: float | None = None


DEFINITIONS: dict[str, SettingDef] = {
    # Section 16: fees and payments
    "commission.tuition_percent": SettingDef(
        10, "number", "Platform commission on tuition fees (%)", "Fees and commission", 0, 100
    ),
    "fees.due_day": SettingDef(
        1, "int", "Day of the month when fee dues are created", "Fees and commission", 1, 28
    ),
    "fees.days_to_pay": SettingDef(
        7, "int", "Days from creation until a fee is due", "Fees and commission", 0, 28
    ),
    "fees.reminder_days_before": SettingDef(
        3, "int", "Send a reminder this many days before the due date", "Fees and commission", 0, 28
    ),
    "fees.grace_days": SettingDef(
        5,
        "int",
        "Grace period after the due date before a late fee (days)",
        "Fees and commission",
        0,
        60,
    ),
    "fees.late_fee": SettingDef(
        0, "number", "Late fee in ₹ (0 = no late fee)", "Fees and commission", 0, 100000
    ),
    "fees.prorate_first_month": SettingDef(
        False, "bool", "Charge a partly attended first month pro-rata", "Fees and commission"
    ),
    "fees.block_after_overdue_days": SettingDef(
        0,
        "int",
        "Block classes and tests after fees are overdue this many days (0 = never)",
        "Fees and commission",
        0,
        365,
    ),
    # Section 16.8: GST
    "gst.enabled": SettingDef(False, "bool", "Issue GST invoices", "GST"),
    "gst.rate_percent": SettingDef(18, "number", "GST rate (%)", "GST", 0, 28),
    "gst.gstin": SettingDef("", "text", "Platform GSTIN", "GST"),
    "gst.legal_name": SettingDef("", "text", "Legal name on invoices", "GST"),
    "gst.address": SettingDef("", "text", "Registered address on invoices", "GST"),
    # Sections 14 and 17: classes and attendance
    "attendance.join_opens_minutes": SettingDef(
        10,
        "int",
        "Join button opens this many minutes before class",
        "Classes and attendance",
        0,
        120,
    ),
    "attendance.late_after_minutes": SettingDef(
        10,
        "int",
        "Joining later than this many minutes counts as Late",
        "Classes and attendance",
        1,
        120,
    ),
    "attendance.minimum_percent": SettingDef(
        75, "number", "Minimum attendance before alerts (%)", "Classes and attendance", 0, 100
    ),
    "attendance.teacher_edit_hours": SettingDef(
        48,
        "int",
        "Hours after class a teacher can edit attendance",
        "Classes and attendance",
        1,
        720,
    ),
    # Section 15: certificates
    "certificates.number_prefix": SettingDef(
        "TH", "text", "Certificate number prefix", "Certificates"
    ),
    "certificates.completion_min_attendance_percent": SettingDef(
        0,
        "number",
        "Course Completion needs at least this attendance (%; 0 = no condition)",
        "Certificates",
        0,
        100,
    ),
    "certificates.achievement_min_percent": SettingDef(
        0,
        "number",
        "Test Achievement needs at least this score (%; 0 = the pass mark)",
        "Certificates",
        0,
        100,
    ),
}


def get_setting(db: Session, key: str) -> Any:
    definition = DEFINITIONS[key]  # KeyError for unknown keys: a programming error
    row = db.scalar(select(PlatformSetting).where(PlatformSetting.key == key))
    return definition.default if row is None else row.value


def all_settings(db: Session) -> dict[str, Any]:
    stored = {row.key: row.value for row in db.scalars(select(PlatformSetting))}
    return {key: stored.get(key, d.default) for key, d in DEFINITIONS.items()}


def _clean(key: str, value: Any) -> Any:
    definition = DEFINITIONS.get(key)
    if definition is None:
        raise RuleViolation(f"Unknown setting: {key}")
    if definition.kind == "bool":
        if not isinstance(value, bool):
            raise RuleViolation(f"{definition.label}: choose yes or no")
        return value
    if definition.kind == "text":
        if not isinstance(value, str) or len(value) > 500:
            raise RuleViolation(f"{definition.label}: enter text up to 500 characters")
        return value.strip()
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuleViolation(f"{definition.label}: enter a number")
    if definition.kind == "int" and int(value) != value:
        raise RuleViolation(f"{definition.label}: enter a whole number")
    if definition.minimum is not None and value < definition.minimum:
        raise RuleViolation(f"{definition.label}: the minimum is {definition.minimum:g}")
    if definition.maximum is not None and value > definition.maximum:
        raise RuleViolation(f"{definition.label}: the maximum is {definition.maximum:g}")
    return int(value) if definition.kind == "int" else value


def update_settings(db: Session, admin: User, values: dict[str, Any]) -> dict[str, Any]:
    cleaned = {key: _clean(key, value) for key, value in values.items()}
    existing = {
        r.key: r
        for r in db.scalars(select(PlatformSetting).where(PlatformSetting.key.in_(cleaned)))
    }
    for key, value in cleaned.items():
        row = existing.get(key)
        if row is None:
            db.add(PlatformSetting(key=key, value=value, updated_by_id=admin.id))
        else:
            row.value = value
            row.updated_by_id = admin.id
    db.commit()
    return all_settings(db)
