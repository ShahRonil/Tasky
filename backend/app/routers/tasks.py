from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.task import CoveyQuadrant, Task, TaskType
from app.schemas.task import TaskIntakeRequest, TaskIntakeResponse, TaskResponse, TaskUpdateRequest
from app.services.gemini_service import gemini_service
from app.services.local_extractor import categorize_tasks_locally
from app.services.user_service import get_or_create_user

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.post("", response_model=TaskIntakeResponse)
async def intake_tasks(payload: TaskIntakeRequest, db: AsyncSession = Depends(get_db)):
    """Accept a voice/text transcript and structure it into Covey Matrix task rows via Gemini."""
    await get_or_create_user(db, payload.user_id, payload.user_email)

    try:
        extracted, source = await gemini_service.extract_tasks_from_transcript(payload.transcript)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    if not extracted:
        raise HTTPException(status_code=422, detail="No tasks could be extracted from transcript")

    created: list[Task] = []
    for item in extracted:
        quadrant = item.quadrant
        if not quadrant:
            local = categorize_tasks_locally(
                [{"id": 0, "title": item.title, "type": item.type.value, "due_date": str(item.due_date)}]
            )
            quadrant = local.get(0)

        task = Task(
            user_id=payload.user_id,
            title=item.title,
            description=item.description,
            type=item.type,
            quadrant=quadrant,
            start_time=item.start_time,
            due_date=item.due_date,
        )
        db.add(task)
        created.append(task)

    await db.flush()
    for task in created:
        await db.refresh(task)

    return TaskIntakeResponse(
        tasks=[TaskResponse.model_validate(t) for t in created],
        raw_extraction=extracted,
        source=source,
    )


@router.get("", response_model=list[TaskResponse])
async def list_tasks(user_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Task).where(Task.user_id == user_id).order_by(Task.created_at.desc())
    )
    return [TaskResponse.model_validate(t) for t in result.scalars().all()]


@router.patch("/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: int,
    payload: TaskUpdateRequest,
    user_id: str,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Task).where(Task.id == task_id, Task.user_id == user_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(task, field, value)

    await db.flush()
    await db.refresh(task)
    return TaskResponse.model_validate(task)


@router.delete("/{task_id}", status_code=204)
async def delete_task(task_id: int, user_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.id == task_id, Task.user_id == user_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    await db.delete(task)
