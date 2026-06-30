from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.task import CoveyQuadrant, Task, TaskType
from app.schemas.task import DailyBriefResponse, TaskResponse
from app.services.gemini_service import gemini_service
from app.services.local_extractor import categorize_tasks_locally
from app.services.nudge_service import schedule_nudge_for_task

router = APIRouter(prefix="/api/daily-brief", tags=["daily-brief"])


def _assign_quadrants(tasks: list[Task]) -> None:
    """Place tasks without a quadrant into the matrix."""
    for task in tasks:
        if task.quadrant:
            continue
        if task.start_time:
            task.quadrant = CoveyQuadrant.Q1_URGENT_IMPORTANT
        elif task.type in (TaskType.assignment, TaskType.bill_payment):
            task.quadrant = CoveyQuadrant.Q2_IMPORTANT_NOT_URGENT
        elif task.type == TaskType.meeting:
            task.quadrant = CoveyQuadrant.Q1_URGENT_IMPORTANT
        else:
            task.quadrant = CoveyQuadrant.Q4_NOT_URGENT_NOT_IMPORTANT


@router.post("", response_model=DailyBriefResponse)
async def generate_daily_brief(user_id: str, db: AsyncSession = Depends(get_db)):
    """Build the Covey Matrix view from all active (incomplete) tasks."""
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    today_end = today_start + timedelta(days=1)

    active_result = await db.execute(
        select(Task).where(Task.user_id == user_id, Task.is_completed.is_(False)).order_by(Task.created_at)
    )
    tasks = list(active_result.scalars().all())

    uncategorized = [t for t in tasks if t.quadrant is None]
    if uncategorized:
        task_payload = [
            {"id": t.id, "title": t.title, "type": t.type.value, "due_date": str(t.due_date)}
            for t in uncategorized
        ]
        quadrant_map = await gemini_service.categorize_tasks(task_payload)
        if not quadrant_map:
            quadrant_map = categorize_tasks_locally(task_payload)
        for task in uncategorized:
            if task.id in quadrant_map:
                task.quadrant = quadrant_map[task.id]

    _assign_quadrants(tasks)
    await db.flush()

    for task in tasks:
        if task.start_time or (task.type in (TaskType.meeting, TaskType.assignment) and task.due_date):
            await schedule_nudge_for_task(task)

    quadrants: dict[str, list[TaskResponse]] = {q.value: [] for q in CoveyQuadrant}
    fixed_schedule: list[TaskResponse] = []

    for task in tasks:
        resp = TaskResponse.model_validate(task)
        if task.start_time:
            fixed_schedule.append(resp)
        if task.quadrant:
            quadrants[task.quadrant.value].append(resp)

    fixed_schedule.sort(key=lambda t: t.start_time or datetime.max)

    completed_result = await db.execute(
        select(func.count(Task.id)).where(
            Task.user_id == user_id,
            Task.is_completed.is_(True),
            Task.created_at.between(today_start, today_end),
        )
    )
    completed_today = completed_result.scalar() or 0
    total_for_progress = len(tasks) + completed_today
    progress = (completed_today / total_for_progress * 100) if total_for_progress > 0 else 0.0

    history_result = await db.execute(
        select(Task)
        .where(Task.user_id == user_id, Task.is_completed.is_(True))
        .order_by(Task.created_at.desc())
        .limit(50)
    )
    completed_history = [TaskResponse.model_validate(t) for t in history_result.scalars().all()]

    return DailyBriefResponse(
        quadrants=quadrants,
        fixed_schedule=fixed_schedule,
        completed_history=completed_history,
        progress_percent=round(progress, 1),
        total_tasks=total_for_progress,
        completed_tasks=completed_today,
    )
