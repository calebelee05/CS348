"""Booking business logic: input validation, overlap detection, and the transactional write.

Kept separate from views.py so the web view and the concurrency demo command
(management/commands/concurrency_demo.py) run exactly the same code.
"""
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.utils.dateparse import parse_datetime

from .models import Booking, Equipment, Researcher

DISPLAY_FORMAT = '%Y-%m-%d %H:%M'


class BookingError(Exception):
    """A booking could not be saved. The message is safe to show to the user."""


class BookingConflict(BookingError):
    """The requested slot overlaps an existing booking for the same equipment."""


def _to_int(value, label):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise BookingError(f"Invalid {label}.") from None


def _to_datetime(value, label):
    try:
        parsed = parse_datetime(value or '')
    except ValueError:  # well-formed but impossible, e.g. 2026-02-30T10:00
        parsed = None
    if parsed is None:
        raise BookingError(f"Enter a valid {label}.")
    return parsed


def parse_booking_input(data):
    """Validate the raw strings from the booking form and convert them to Python types.

    Nothing here is ever concatenated into SQL; the point is to turn bad input
    into a friendly error message instead of a server error.
    """
    equipment_id = _to_int(data.get('equipment'), 'equipment')
    researcher_name = ' '.join((data.get('researcher_name') or '').split())  # trim and collapse spaces
    if not researcher_name:
        raise BookingError("Enter the researcher's name.")
    if len(researcher_name) > 100:
        raise BookingError("Researcher name must be at most 100 characters.")
    researcher_email = (data.get('researcher_email') or '').strip()
    if researcher_email:
        try:
            validate_email(researcher_email)
        except ValidationError:
            raise BookingError("Enter a valid email address.") from None
    start = _to_datetime(data.get('start_time'), 'start time')
    end = _to_datetime(data.get('end_time'), 'end time')
    if end <= start:
        raise BookingError("End time must be after start time.")
    return {
        'equipment_id': equipment_id,
        'researcher_name': researcher_name,
        'researcher_email': researcher_email,
        'start': start,
        'end': end,
        'purpose': (data.get('purpose') or '').strip(),
    }


def conflicting_bookings(equipment_id, start, end, exclude_id=None):
    """Bookings of this equipment that overlap [start, end).

    Two ranges overlap exactly when each starts before the other ends, so
    back-to-back bookings (one ends at 10:00, the next starts at 10:00) are allowed.
    exclude_id lets an edited booking ignore itself.
    """
    qs = Booking.objects.filter(
        equipment_id=equipment_id,
        start_time__lt=end,
        end_time__gt=start,
    )
    if exclude_id is not None:
        qs = qs.exclude(id=exclude_id)
    return qs


def _resolve_researcher(name, email):
    """Turn the typed researcher name into a Researcher row (creating one if needed).

    Booking stores researcher_id (a foreign key), so the name must become an id first.
    Names are matched case-insensitively. An unknown name needs an email, because
    Researcher.email is NOT NULL and UNIQUE. Must run inside save_booking's transaction.
    """
    found = list(Researcher.objects.filter(name__iexact=name)[:2])
    if len(found) == 1:
        return found[0]
    if len(found) > 1:
        raise BookingError(f"More than one researcher is named '{name}'. Ask an admin to fix the duplicate.")
    if not email:
        raise BookingError(f"No researcher named '{name}'. Enter an email to add them as a new researcher.")
    if Researcher.objects.filter(email__iexact=email).exists():
        raise BookingError("That email already belongs to another researcher.")
    return Researcher.objects.create(name=name, email=email)


def save_booking(cleaned, booking=None):
    """Create (booking=None) or update a booking, atomically.

    The overlap check and the INSERT/UPDATE run in ONE transaction. With
    transaction_mode = IMMEDIATE (settings.py) the write lock is taken at BEGIN,
    so two requests for the same slot cannot both pass the check.
    Raises BookingConflict / BookingError; nothing is written in that case.
    """
    booking = booking or Booking()

    with transaction.atomic():
        try:
            equipment = Equipment.objects.get(id=cleaned['equipment_id'])
        except Equipment.DoesNotExist:
            raise BookingError("Selected equipment does not exist.") from None
        # May INSERT a new Researcher. If a later check fails, the whole transaction
        # rolls back, so a rejected booking never leaves a new researcher behind.
        researcher = _resolve_researcher(cleaned['researcher_name'], cleaned['researcher_email'])

        # Same rule as the dropdown: only 'available' equipment can be newly booked.
        # Editing a booking that already uses the equipment stays allowed.
        equipment_changed = booking.pk is None or booking.equipment_id != equipment.id
        if equipment_changed and equipment.status != 'available':
            raise BookingError(f"{equipment.name} is not available for booking ({equipment.status}).")

        conflicts = conflicting_bookings(equipment.id, cleaned['start'], cleaned['end'], booking.pk)
        if conflicts.exists():
            other = conflicts.select_related('researcher').order_by('start_time').first()
            raise BookingConflict(
                f"{equipment.name} is already booked from "
                f"{other.start_time.strftime(DISPLAY_FORMAT)} to {other.end_time.strftime(DISPLAY_FORMAT)} "
                f"by {other.researcher.name}."
            )

        booking.equipment_id = equipment.id
        booking.researcher_id = researcher.id
        booking.start_time = cleaned['start']
        booking.end_time = cleaned['end']
        booking.purpose = cleaned['purpose']
        booking.save()  # INSERT if new, UPDATE if it already has an id

    return booking
