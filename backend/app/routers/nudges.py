import logging
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.task import Task
from app.services.gemini_service import gemini_service
from app.services.nudge_service import schedule_nudge_for_task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/nudges", tags=["nudges"])


@router.post("/execute")
async def execute_nudge(task_id: int = Query(...), db: AsyncSession = Depends(get_db)):
    """Webhook target for Cloud Tasks — fires 1 hour before an event."""
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    checklist = await gemini_service.generate_nudge_checklist(task.type, task.title)
    return {
        "task_id": task.id,
        "title": task.title,
        "type": task.type.value,
        "checklist": checklist,
        "triggered_at": datetime.utcnow().isoformat() + "Z",
    }


@router.post("/schedule/{task_id}")
async def manual_schedule_nudge(task_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task).where(Task.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    target_time = await schedule_nudge_for_task(task)
    if not target_time:
        raise HTTPException(status_code=400, detail="Task has no schedulable time")

    return {"task_id": task_id, "scheduled_for": target_time.isoformat() + "Z"}
