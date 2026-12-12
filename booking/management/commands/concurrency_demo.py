"""Demo for the Stage 3 transactions discussion.

Fires N simultaneous requests to book the SAME equipment for the SAME time slot,
then reports how many were committed, rejected, or failed.

    python manage.py concurrency_demo            # real code path: save_booking() in a transaction
    python manage.py concurrency_demo --slow     # same, with a pause between the overlap check and the write
    python manage.py concurrency_demo --unsafe   # check-then-insert with NO transaction (shows double booking)

--slow widens the gap between "check" and "write" so threads interleave. With
transaction_mode = IMMEDIATE the result is still 1 committed; with Django's default
DEFERRED mode the losers fail with "database is locked".

The demo rows use a far-future slot and are deleted when the command finishes.
"""
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError, connection

from booking import services
from booking.models import Booking, Equipment, Researcher
from booking.services import BookingConflict, BookingError, conflicting_bookings, save_booking

MARKER = 'concurrency-demo'
START = datetime(2099, 1, 1, 9, 0)
END = datetime(2099, 1, 1, 11, 0)


class _SlowQuerySet:
    """Wraps the overlap-check queryset and pauses right after .exists() (demo only)."""

    def __init__(self, qs):
        self._qs = qs

    def exists(self):
        result = self._qs.exists()
        time.sleep(0.2)  # the gap between "check" and "write"
        return result

    def __getattr__(self, name):
        return getattr(self._qs, name)


class Command(BaseCommand):
    help = "Demonstrate double-booking protection with simultaneous requests."

    def add_arguments(self, parser):
        parser.add_argument('--threads', type=int, default=8)
        parser.add_argument('--slow', action='store_true',
                            help="Pause 0.2 s between the overlap check and the write (widens the race window).")
        parser.add_argument('--unsafe', action='store_true',
                            help="Skip the transaction: check, pause, then insert (shows the race).")

    def handle(self, *args, **options):
        equipment = Equipment.objects.filter(status='available').first()
        researcher = Researcher.objects.first()
        if not equipment or not researcher:
            raise CommandError("Add at least one available equipment item and one researcher first.")

        Booking.objects.filter(purpose=MARKER).delete()
        threads = options['threads']
        unsafe = options['unsafe']
        slow = options['slow']
        original_check = services.conflicting_bookings
        if slow and not unsafe:
            services.conflicting_bookings = lambda *a, **kw: _SlowQuerySet(original_check(*a, **kw))
        barrier = threading.Barrier(threads)  # release all threads at the same moment
        cleaned = {'equipment_id': equipment.id, 'researcher_name': researcher.name, 'researcher_email': '',
                   'start': START, 'end': END, 'purpose': MARKER}

        def attempt(_):
            barrier.wait()
            try:
                if unsafe:
                    if conflicting_bookings(equipment.id, START, END).exists():
                        return 'rejected (overlap found)'
                    time.sleep(0.2)  # widen the gap between check and insert
                    Booking.objects.create(equipment_id=equipment.id, researcher_id=researcher.id,
                                           start_time=START, end_time=END, purpose=MARKER)
                    return 'committed'
                save_booking(cleaned)
                return 'committed'
            except BookingConflict:
                return 'rejected (overlap found)'
            except BookingError as exc:
                return f'rejected ({exc})'
            except OperationalError as exc:
                return f'error ({exc})'
            finally:
                connection.close()  # each thread opened its own connection

        try:
            with ThreadPoolExecutor(threads) as pool:
                results = list(pool.map(attempt, range(threads)))
        finally:
            services.conflicting_bookings = original_check  # undo the demo-only patch

        stored = Booking.objects.filter(purpose=MARKER).count()
        options_in_use = connection.settings_dict.get('OPTIONS', {})
        mode = 'UNSAFE (no transaction)' if unsafe else 'save_booking() with transaction'
        self.stdout.write(f"mode: {mode}{' + slow check-to-write gap' if slow and not unsafe else ''}")
        self.stdout.write(f"database OPTIONS: {options_in_use}")
        self.stdout.write(f"{threads} simultaneous attempts for one slot -> {dict(Counter(results))}")
        self.stdout.write(f"rows stored for that slot: {stored}  (correct answer: 1)")

        Booking.objects.filter(purpose=MARKER).delete()
