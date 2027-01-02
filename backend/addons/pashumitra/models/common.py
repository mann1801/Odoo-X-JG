"""Lists and time helpers shared by the clinic models."""
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

CLINIC_TZ = ZoneInfo('Asia/Kolkata')
OPENS_AT = 9    # 9 AM
CLOSES_AT = 20  # 8 PM

SPECIES = [('dog', 'Dog'), ('cat', 'Cat')]
TEMPERAMENTS = [('calm', 'Calm'), ('anxious', 'Anxious'), ('reactive', 'Reactive')]


def to_clinic_time(value):
    """Odoo stores times in UTC without a timezone. Return the clinic's local time."""
    return value.replace(tzinfo=UTC).astimezone(CLINIC_TZ)


def to_utc(value):
    """Return a clinic local time as UTC without a timezone, ready to store."""
    return value.replace(tzinfo=CLINIC_TZ).astimezone(UTC).replace(tzinfo=None)


def phone_digits(phone):
    """The last 10 digits, so "+91 90000 00001" and "9000000001" are the same number. Empty if there aren't 10."""
    digits = ''.join(filter(str.isdigit, phone or ''))[-10:]
    return digits if len(digits) == 10 else ''


def clinic_today():
    """Today's date at the clinic, whatever timezone the user has."""
    return datetime.now(CLINIC_TZ).date()


def time_label(value):
    """9:20 AM"""
    return value.strftime('%I:%M %p').lstrip('0')
