import enum

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CoveyQuadrant(str, enum.Enum):
    Q1_URGENT_IMPORTANT = "Q1_URGENT_IMPORTANT"
    Q2_IMPORTANT_NOT_URGENT = "Q2_IMPORTANT_NOT_URGENT"
    Q3_URGENT_NOT_IMPORTANT = "Q3_URGENT_NOT_IMPORTANT"
    Q4_NOT_URGENT_NOT_IMPORTANT = "Q4_NOT_URGENT_NOT_IMPORTANT"


class TaskType(str, enum.Enum):
    bill_payment = "bill_payment"
    assignment = "assignment"
    meeting = "meeting"
    general_todo = "general_todo"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(255), primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())

    tasks: Mapped[list["Task"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(255), ForeignKey("users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    type: Mapped[TaskType] = mapped_column(
        Enum(TaskType, name="task_type", values_callable=lambda x: [e.value for e in x], native_enum=False),
        default=TaskType.general_todo,
    )
    quadrant: Mapped[CoveyQuadrant | None] = mapped_column(
        Enum(CoveyQuadrant, name="covey_quadrant", values_callable=lambda x: [e.value for e in x], native_enum=False),
        nullable=True,
    )
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    start_time: Mapped[DateTime | None] = mapped_column(DateTime, nullable=True)
    due_date: Mapped[DateTime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[DateTime] = mapped_column(DateTime, server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="tasks")
