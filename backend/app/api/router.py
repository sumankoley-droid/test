"""Mounts every module's routers under /api/v1. Add new modules here."""

from fastapi import APIRouter

from app.modules.admin import router as admin
from app.modules.attendance import router as attendance
from app.modules.auth import router as auth
from app.modules.batches import router as batches
from app.modules.bookings import router as bookings
from app.modules.certificates import router as certificates
from app.modules.classes import router as classes
from app.modules.exams import router as exams
from app.modules.integrations import router as integrations
from app.modules.notifications import router as notifications
from app.modules.payments import router as payments
from app.modules.reviews import router as reviews
from app.modules.teachers import router as teachers
from app.modules.users import router as users

api_router = APIRouter()
for module_router in (
    auth.router,
    users.router,
    teachers.router,
    bookings.router,
    reviews.router,
    notifications.router,
    admin.router,
    *batches.routers,
    *exams.routers,
    *classes.routers,
    *attendance.routers,
    *payments.routers,
    *certificates.routers,
    *integrations.routers,
):
    api_router.include_router(module_router)
