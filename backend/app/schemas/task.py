from datetime import datetime

from pydantic import BaseModel, Field

from app.models.task import CoveyQuadrant, TaskType


class TaskIntakeRequest(BaseModel):
    transcript: str = Field(..., min_length=1, description="Raw voice or text brain-dump")
    user_id: str = Field(..., description="Firebase user ID")
    user_email: str | None = Field(None, description="User email for auto-provisioning")


class ExtractedTask(BaseModel):
    title: str
    description: str | None = None
    type: TaskType = TaskType.general_todo
    quadrant: CoveyQuadrant | None = None
    start_time: datetime | None = None
    due_date: datetime | None = None


class TaskIntakeResponse(BaseModel):
    tasks: list["TaskResponse"]
    raw_extraction: list[ExtractedTask]
    source: str = "gemini"  # "gemini" | "local"


class TaskResponse(BaseModel):
    id: int
    user_id: str
    title: str
    description: str | None
    type: TaskType
    quadrant: CoveyQuadrant | None
    is_completed: bool
    start_time: datetime | None
    due_date: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class TaskUpdateRequest(BaseModel):
    title: str | None = None
    description: str | None = None
    type: TaskType | None = None
    quadrant: CoveyQuadrant | None = None
    is_completed: bool | None = None
    start_time: datetime | None = None
    due_date: datetime | None = None


class DailyBriefResponse(BaseModel):
    quadrants: dict[str, list[TaskResponse]]
    fixed_schedule: list[TaskResponse]
    completed_history: list[TaskResponse] = []
    progress_percent: float
    total_tasks: int
    completed_tasks: int
