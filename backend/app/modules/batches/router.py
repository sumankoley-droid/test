from fastapi import APIRouter, status

from app.api.deps import DbSession, TeacherUser
from app.modules.batches import service
from app.modules.batches.schemas import BatchRead, BatchWrite

router = APIRouter(prefix="/batches", tags=["batches"])


@router.get("", response_model=list[BatchRead])
def list_batches(teacher: TeacherUser, db: DbSession) -> list[BatchRead]:
    return [service.to_read(b) for b in service.list_batches(db, teacher)]


@router.post("", response_model=BatchRead, status_code=status.HTTP_201_CREATED)
def create_batch(body: BatchWrite, teacher: TeacherUser, db: DbSession) -> BatchRead:
    return service.to_read(service.create_batch(db, teacher, body))


@router.put("/{batch_id}", response_model=BatchRead)
def update_batch(batch_id: int, body: BatchWrite, teacher: TeacherUser, db: DbSession) -> BatchRead:
    return service.to_read(service.update_batch(db, teacher, batch_id, body))


@router.delete("/{batch_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_batch(batch_id: int, teacher: TeacherUser, db: DbSession) -> None:
    service.delete_batch(db, teacher, batch_id)


routers = [router]
