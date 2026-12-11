"""Events from other modules that can issue certificates (Section 15.5).

Called inside the caller's transaction; never commit here. Do not import bookings.service or
exams.service at module level (they import this module).
"""

from sqlalchemy.orm import Session

from app.modules.bookings.models import Booking
from app.modules.certificates import service
from app.modules.exams.models import Exam


def on_booking_completed(db: Session, booking: Booking) -> None:
    """A teacher marked a tuition Completed: issue a Course Completion Certificate, if the
    attendance condition (setting certificates.completion_min_attendance_percent) allows."""
    service.issue_for_booking(db, booking)


def on_exam_results_published(db: Session, exam: Exam) -> None:
    """An exam's results became final: issue Test Achievement and Merit certificates.
    Safe to call more than once; nothing is issued twice."""
    service.issue_for_exam(db, exam)
