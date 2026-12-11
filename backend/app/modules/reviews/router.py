from fastapi import APIRouter, status

from app.api.deps import DbSession, StudentUser
from app.core.pagination import Page, Pagination
from app.modules.reviews import service
from app.modules.reviews.models import Review
from app.modules.reviews.schemas import ReviewCreate, ReviewRead

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.post("", response_model=ReviewRead, status_code=status.HTTP_201_CREATED)
def create_review(body: ReviewCreate, student: StudentUser, db: DbSession) -> Review:
    return service.create_review(db, student, body)


@router.get("", response_model=Page[ReviewRead])
def list_reviews(teacher_id: int, db: DbSession, page: Pagination) -> Page[ReviewRead]:
    """Public: reviews shown on a teacher's profile."""
    items, total = service.list_for_teacher(db, teacher_id, page)
    return Page(
        items=[ReviewRead.model_validate(r) for r in items],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )
