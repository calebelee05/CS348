from datetime import datetime, time, timedelta

from django.db import OperationalError
from django.db.models import Avg, Count, F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.dateparse import parse_date

from .models import Booking, Equipment, Lab, Researcher
from .services import BookingError, parse_booking_input, save_booking

DATETIME_LOCAL = '%Y-%m-%dT%H:%M'  # format used by <input type="datetime-local">
FORM_FIELDS = ('equipment', 'researcher_name', 'researcher_email', 'start_time', 'end_time', 'purpose')


def booking_list(request):
    bookings = Booking.objects.select_related('equipment', 'researcher').all()
    return render(request, 'booking/booking_list.html', {'bookings': bookings})


def booking_form(request, booking_id=None):
    # booking_id present -> editing an existing booking; otherwise creating a new one
    booking = get_object_or_404(Booking.objects.select_related('researcher'), id=booking_id) if booking_id else None
    error = None

    if request.method == 'POST':
        form = {name: request.POST.get(name, '') for name in FORM_FIELDS}  # re-shown if saving fails
        try:
            save_booking(parse_booking_input(request.POST), booking)
            return redirect('booking_list')
        except BookingError as exc:
            error = str(exc)
        except OperationalError:  # e.g. SQLite lock timeout
            error = "The database is busy. Please try again."
    elif booking:
        form = {
            'equipment': str(booking.equipment_id),
            'researcher_name': booking.researcher.name,
            'researcher_email': '',
            'start_time': booking.start_time.strftime(DATETIME_LOCAL),
            'end_time': booking.end_time.strftime(DATETIME_LOCAL),
            'purpose': booking.purpose,
        }
    else:
        form = {name: '' for name in FORM_FIELDS}

    # Dropdown options are built from the database (Requirement 2c).
    # When editing, keep the booking's current equipment selectable even if it is now in maintenance.
    equipment_filter = Q(status='available')
    if booking:
        equipment_filter |= Q(id=booking.equipment_id)
    equipment_list = Equipment.objects.select_related('lab').filter(equipment_filter)

    return render(request, 'booking/booking_form.html', {
        'booking': booking,
        'form': form,
        'error': error,
        'equipment_list': equipment_list,
        'researchers': Researcher.objects.all(),  # fills the name suggestions (datalist)
    })


def booking_delete(request, booking_id):
    booking = get_object_or_404(Booking, id=booking_id)
    if request.method == 'POST':
        booking.delete()  # one DELETE statement; Django runs it in its own transaction
        return redirect('booking_list')
    return render(request, 'booking/booking_confirm_delete.html', {'booking': booking})


def _int_filter(value, label, errors):
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        errors.append(f"Invalid {label} filter was ignored.")
        return None


def _date_filter(value, label, errors):
    if not value:
        return None
    try:
        parsed = parse_date(value)
    except ValueError:  # e.g. 2026-02-30
        parsed = None
    if parsed is None:
        errors.append(f"Invalid {label} date was ignored.")
    return parsed


def report(request):
    errors = []
    equipment_id = _int_filter(request.GET.get('equipment'), 'equipment', errors)
    lab_id = _int_filter(request.GET.get('lab'), 'lab', errors)
    start_day = _date_filter(request.GET.get('start_date'), 'start', errors)
    end_day = _date_filter(request.GET.get('end_date'), 'end', errors)

    qs = Booking.objects.select_related('equipment__lab', 'researcher')

    if equipment_id is not None:
        qs = qs.filter(equipment_id=equipment_id)
    if lab_id is not None:
        qs = qs.filter(equipment__lab_id=lab_id)
    # Plain datetime comparisons (not __date) so SQLite can use the composite index.
    # The end date is inclusive: end_time < (end date + 1 day) at midnight.
    if start_day:
        qs = qs.filter(start_time__gte=datetime.combine(start_day, time.min))
    if end_day:
        qs = qs.filter(end_time__lt=datetime.combine(end_day + timedelta(days=1), time.min))

    stats = qs.aggregate(
        total_bookings=Count('id'),
        avg_duration=Avg(F('end_time') - F('start_time')),
    )

    return render(request, 'booking/report.html', {
        'bookings': qs,
        'stats': stats,
        'errors': errors,
        'equipment_list': Equipment.objects.all(),
        'labs': Lab.objects.all(),
        'filters': {
            'equipment': str(equipment_id) if equipment_id is not None else '',
            'lab': str(lab_id) if lab_id is not None else '',
            'start_date': start_day.isoformat() if start_day else '',
            'end_date': end_day.isoformat() if end_day else '',
        },
    })
