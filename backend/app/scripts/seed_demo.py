"""Demo tutors for local development and demos: realistic profiles, students and reviews.

    python -m app.scripts.seed_demo            # add the demo data
    python -m app.scripts.seed_demo --remove   # delete the demo accounts and all their data

The tutors are fictional. Remove them before launch: a live site must not show fake tutors or
fake reviews to real families. The script refuses to run when ENVIRONMENT=production.
Every demo account's email starts with "demo." and ends with "@example.com" (app.core.demo).
Demo accounts never get email or SMS, as their phone numbers are random.
"""

from __future__ import annotations

import argparse
import contextlib
import random
import sys
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import settings
from app.core.demo import DEMO_EMAIL_DOMAIN, DEMO_EMAIL_PREFIX
from app.core.exceptions import NotFound
from app.core.security import hash_password
from app.core.storage import resolve_private_file
from app.db import models as _models  # noqa: F401  (every table, for the cascade in remove())
from app.db.base import Base
from app.db.session import SessionLocal
from app.modules.bookings.models import Booking, BookingStatus, FeePlan, LessonMode
from app.modules.reviews.models import Review
from app.modules.reviews.service import refresh_teacher_rating
from app.modules.teachers.models import TeacherProfile, TeacherStatus, TeacherSubject, TeachingMode
from app.modules.users.models import User, UserRole
from app.scripts.demo_data import (
    DAYS,
    PENDING_TUTORS,
    REQUEST_MESSAGES,
    REVIEWS,
    STUDENTS,
    TEACHER_NOTES,
    TIMES,
    TUTORS,
    Student,
    Tutor,
)

DEMO_PASSWORD = "Demo@2026"
LESSON_MODES = {
    TeachingMode.ONLINE: [LessonMode.ONLINE],
    TeachingMode.OFFLINE: [LessonMode.OFFLINE],
    TeachingMode.BOTH: [LessonMode.ONLINE, LessonMode.OFFLINE],
}


def demo_email(name: str) -> str:
    return f"{DEMO_EMAIL_PREFIX}{name.lower().replace(' ', '.')}{DEMO_EMAIL_DOMAIN}"


def _demo_users(db: Session) -> list[User]:
    pattern = f"{DEMO_EMAIL_PREFIX}%{DEMO_EMAIL_DOMAIN}"
    return list(db.scalars(select(User).where(User.email.like(pattern))))


def _money(rupees: int | None) -> Decimal | None:
    return Decimal(rupees) if rupees else None


def _words(tutor: Tutor, student: Student, subject: str) -> dict[str, str]:
    """Fill-ins for the review and message templates in demo_data."""
    son = student.gender == "m"
    return {
        "first": tutor.name.split()[0],
        "honorific": "ma'am" if tutor.gender == "f" else "sir",
        "subject": subject,
        "child": "son" if son else "daughter",
        "he": "he" if son else "she",
        "He": "He" if son else "She",
    }


def seed(db: Session, *, now: datetime | None = None) -> dict[str, int] | None:
    """Add the demo data. Returns counts, or None if demo data is already there.

    Rows go in oldest first, so ids follow dates the way they do on a live site."""
    if _demo_users(db):
        return None
    now = now or utcnow()
    rng = random.Random(2026)  # the same demo data every time
    password_hash = hash_password(DEMO_PASSWORD)
    phones = iter(rng.sample(range(7_000_000_000, 10_000_000_000), 100))

    def days_ago(low: int, high: int) -> datetime:
        return now - timedelta(days=rng.randint(low, high), minutes=rng.randint(0, 600))

    # Sign-ups: verified tutors months ago, the ones awaiting verification this week.
    signups: list[tuple[datetime, Tutor | Student, TeacherStatus | None]] = [
        *[(days_ago(120, 540), t, TeacherStatus.APPROVED) for t in TUTORS],
        *[(days_ago(2, 9), t, TeacherStatus.PENDING) for t in PENDING_TUTORS],
        *[(days_ago(90, 400), s, None) for s in STUDENTS],
    ]
    profiles: dict[str, TeacherProfile] = {}
    students: list[tuple[User, Student]] = []
    for joined, person, status in sorted(signups, key=lambda signup: signup[0]):
        user = User(
            name=person.name,
            email=demo_email(person.name),
            phone=str(next(phones)),
            password_hash=password_hash,
            role=UserRole.TEACHER if isinstance(person, Tutor) else UserRole.STUDENT,
            last_login_at=max(joined, now - timedelta(hours=rng.randint(2, 480))),
            created_at=joined,
            updated_at=joined,
        )
        db.add(user)
        if isinstance(person, Student):
            students.append((user, person))
            continue
        approved = status == TeacherStatus.APPROVED
        profiles[person.name] = profile = TeacherProfile(
            user=user,
            qualification=person.qualification,
            experience_years=person.years,
            monthly_fee=_money(person.monthly_fee),
            one_time_fee=_money(person.one_time_fee),
            per_class_fee=_money(person.per_class_fee),
            mode=TeachingMode(person.mode),
            city=person.city,
            area=person.area,
            bio=person.bio,
            classes=person.classes,
            subjects=[TeacherSubject(subject=s) for s in person.subjects],
            status=status,
            reviewed_at=joined + timedelta(days=rng.randint(1, 4)) if approved else None,
            created_at=joined,
            updated_at=joined,
        )
        db.add(profile)
    db.flush()

    bookings: list[Booking] = []
    reviews: list[tuple[datetime, Booking, int, str]] = []  # written, booking, rating, comment
    live: set[tuple[int, str]] = set()  # (student, subject) with an open or ongoing booking

    def book(tutor: Tutor, user: User, subject: str, requested: datetime, **fields: Any) -> Booking:
        profile = profiles[tutor.name]
        booking = Booking(
            student_id=user.id,
            teacher_profile_id=profile.id,
            subject=subject,
            class_level=rng.choice(tutor.classes),
            mode=rng.choice(LESSON_MODES[profile.mode]),
            preferred_days=rng.choice(DAYS),
            preferred_time=rng.choice(TIMES),
            created_at=requested,
            **fields,
        )
        bookings.append(booking)
        return booking

    def free_subject(tutor: Tutor, user: User) -> str | None:
        """A subject of this tutor's that the student is not already taking or asking for."""
        options = [s for s in tutor.subjects if (user.id, s) not in live]
        if not options:
            return None
        subject = rng.choice(options)
        live.add((user.id, subject))
        return subject

    for tutor in TUTORS:
        profile = profiles[tutor.name]
        pool = rng.sample(students, len(students))
        finished = [pool.pop() for _ in range(rng.choice([0, 1, 2, 2, 3, 3, 4, 5]))]
        ongoing = [pool.pop() for _ in range(rng.choice([0, 1, 1, 2, 2, 3]))]
        waiting = [pool.pop() for _ in range(rng.choice([0, 0, 0, 1, 1, 2]))]

        for user, student in finished:
            # Requested, a few months of classes, finished; most families then leave a review.
            first_day = max(profile.created_at, user.created_at)
            requested = first_day + timedelta(days=rng.randint(3, 20), hours=rng.randint(0, 10))
            start = requested + timedelta(days=rng.randint(2, 7))
            completed = start + timedelta(days=rng.randint(45, 120))
            if completed > now - timedelta(days=3):
                continue
            subject = rng.choice(tutor.subjects)
            booking = book(
                tutor,
                user,
                subject,
                requested,
                start_date=start.date(),
                status=BookingStatus.COMPLETED,
                fee_plan=FeePlan.MONTHLY,
                fee_amount=profile.monthly_fee,
                teacher_note=rng.choice(TEACHER_NOTES),
                responded_at=requested + timedelta(hours=rng.randint(2, 30)),
                completed_at=completed,
                updated_at=completed,
            )
            if rng.random() < 0.8:
                rating = rng.choices([5, 4, 3], weights=[56, 34, 10])[0]
                written = completed + timedelta(days=rng.randint(1, 6), hours=rng.randint(0, 12))
                comment = rng.choice(REVIEWS[rating]).format(**_words(tutor, student, subject))
                reviews.append((written, booking, rating, comment))

        for user, _student in ongoing:
            # Accepted a few weeks ago; the fee-dues job bills them like any other booking.
            if (subject := free_subject(tutor, user)) is None:
                continue
            requested = days_ago(15, 70)
            responded = requested + timedelta(hours=rng.randint(2, 30))
            book(
                tutor,
                user,
                subject,
                requested,
                start_date=(requested + timedelta(days=rng.randint(3, 8))).date(),
                status=BookingStatus.ACCEPTED,
                fee_plan=FeePlan.MONTHLY,
                fee_amount=profile.monthly_fee,
                teacher_note=rng.choice(TEACHER_NOTES),
                responded_at=responded,
                updated_at=responded,
            )

        for user, student in waiting:
            # Sent in the last three days, waiting for the tutor to accept or decline.
            if (subject := free_subject(tutor, user)) is None:
                continue
            requested = now - timedelta(hours=rng.randint(3, 72))
            message = rng.choice(REQUEST_MESSAGES)
            book(
                tutor,
                user,
                subject,
                requested,
                start_date=(now + timedelta(days=rng.randint(5, 12))).date(),
                status=BookingStatus.PENDING,
                message=message.format(**_words(tutor, student, subject)) if message else None,
                updated_at=requested,
            )

    for booking in sorted(bookings, key=lambda b: b.created_at):
        db.add(booking)
    db.flush()
    for written, booking, rating, comment in sorted(reviews, key=lambda r: r[0]):
        review = Review(
            booking_id=booking.id,
            student_id=booking.student_id,
            teacher_profile_id=booking.teacher_profile_id,
            rating=rating,
            comment=comment,
            created_at=written,
            updated_at=written,
        )
        db.add(review)
    db.flush()
    for profile in profiles.values():
        refresh_teacher_rating(db, profile.id)
    db.commit()

    def count(status: BookingStatus) -> int:
        return sum(b.status == status for b in bookings)

    return {
        "tutors": len(TUTORS),
        "pending": len(PENDING_TUTORS),
        "students": len(students),
        "reviews": len(reviews),
        "completed": count(BookingStatus.COMPLETED),
        "ongoing": count(BookingStatus.ACCEPTED),
        "requests": count(BookingStatus.PENDING),
    }


def remove(db: Session) -> int:
    """Delete every demo account, every row that depends on one (bookings, reviews, fees...)
    and the files those rows point to. Returns the number of demo accounts removed."""
    users = _demo_users(db)
    if not users:
        return 0
    doomed: dict[str, set[int]] = {"users": {u.id for u in users}}
    # Follow foreign keys until no new rows turn up, then delete children before parents.
    changed = True
    while changed:
        changed = False
        for table in Base.metadata.sorted_tables:
            links = [
                fk.parent.in_(doomed[fk.column.table.name])
                for fk in table.foreign_keys
                if fk.column.name == "id" and doomed.get(fk.column.table.name)
            ]
            if not links:
                continue
            found = set(db.scalars(select(table.c.id).where(or_(*links))))
            if not found <= doomed.get(table.name, set()):
                doomed.setdefault(table.name, set()).update(found)
                changed = True
    files = _stored_files(db, doomed)
    for table in reversed(Base.metadata.sorted_tables):
        if ids := doomed.get(table.name):
            db.execute(table.delete().where(table.c.id.in_(ids)))
    db.commit()
    for relative in files:
        with contextlib.suppress(NotFound, OSError):  # already gone
            resolve_private_file(relative).unlink()
    return len(users)


def _stored_files(db: Session, rows: dict[str, set[int]]) -> list[str]:
    """Upload paths (documents, signatures, answer files...) held by the given rows."""
    paths: list[str] = []
    for table in Base.metadata.sorted_tables:
        ids = rows.get(table.name)
        for column in table.c if ids else []:
            if column.name.endswith("_path"):
                paths += db.scalars(select(column).where(table.c.id.in_(ids), column.is_not(None)))
    return paths


def main() -> int:
    parser = argparse.ArgumentParser(description="Add or remove TutorNest demo tutors.")
    parser.add_argument("--remove", action="store_true", help="delete all demo data")
    args = parser.parse_args()
    if settings.is_production:
        print(
            "Refusing to touch demo data in production (ENVIRONMENT=production).", file=sys.stderr
        )
        return 1

    with SessionLocal() as db:
        if args.remove:
            print(f"Removed {remove(db)} demo accounts and everything linked to them.")
            return 0
        counts = seed(db)
    if counts is None:
        print("Demo data is already there. Run with --remove first to start again.")
        return 0
    print(
        f"Added {counts['tutors']} verified demo tutors, {counts['pending']} awaiting "
        f"verification and {counts['students']} students, with {counts['completed']} finished "
        f"tuitions ({counts['reviews']} reviewed), {counts['ongoing']} ongoing and "
        f"{counts['requests']} new requests.\n"
        f"Every demo account uses the password {DEMO_PASSWORD}, for example "
        f"{demo_email(TUTORS[0].name)} (tutor) or {demo_email(STUDENTS[0].name)} (student)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
