import re
from datetime import datetime, timedelta

from app.models.task import CoveyQuadrant, TaskType
from app.schemas.task import ExtractedTask

MEETING_WORDS = re.compile(
    r"\b(meeting|call|zoom|teams|appointment|interview|class|lecture|standup|sync)\b", re.I
)
ASSIGNMENT_WORDS = re.compile(
    r"\b(assignment|homework|submit|submission|project|essay|report|lab|coursework|deadline)\b", re.I
)
BILL_WORDS = re.compile(
    r"\b(bill|pay|payment|invoice|rent|utilities|electricity|subscription|tuition)\b", re.I
)
URGENT_WORDS = re.compile(r"\b(today|tonight|asap|urgent|now|this morning|this afternoon)\b", re.I)


def _guess_type(text: str) -> TaskType:
    if MEETING_WORDS.search(text):
        return TaskType.meeting
    if ASSIGNMENT_WORDS.search(text):
        return TaskType.assignment
    if BILL_WORDS.search(text):
        return TaskType.bill_payment
    return TaskType.general_todo


def _guess_quadrant(text: str, task_type: TaskType) -> CoveyQuadrant | None:
    urgent = bool(URGENT_WORDS.search(text))
    important = task_type in (TaskType.meeting, TaskType.assignment, TaskType.bill_payment)
    if urgent and important:
        return CoveyQuadrant.Q1_URGENT_IMPORTANT
    if important:
        return CoveyQuadrant.Q2_IMPORTANT_NOT_URGENT
    if urgent:
        return CoveyQuadrant.Q3_URGENT_NOT_IMPORTANT
    return CoveyQuadrant.Q4_NOT_URGENT_NOT_IMPORTANT


def _guess_due(text: str) -> datetime | None:
    now = datetime.utcnow()
    lower = text.lower()
    if "tomorrow" in lower:
        base = now + timedelta(days=1)
        if "morning" in lower:
            return base.replace(hour=9, minute=0, second=0, microsecond=0)
        if "afternoon" in lower:
            return base.replace(hour=14, minute=0, second=0, microsecond=0)
        if "evening" in lower:
            return base.replace(hour=18, minute=0, second=0, microsecond=0)
        return base.replace(hour=17, minute=0, second=0, microsecond=0)
    if "today" in lower or "tonight" in lower:
        return now.replace(hour=23, minute=59, second=0, microsecond=0)
    if "next week" in lower:
        return (now + timedelta(days=7)).replace(hour=17, minute=0, second=0, microsecond=0)
    if "friday" in lower:
        days = (4 - now.weekday()) % 7 or 7
        return (now + timedelta(days=days)).replace(hour=17, minute=0, second=0, microsecond=0)
    return None


def _split_phrases(transcript: str) -> list[str]:
    text = transcript.strip()
    if not text:
        return []

    # Normalise bullet / numbered lists and newlines into split points
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"[\n]+", "\n", text)
    text = re.sub(r"^\s*[-*•]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\d+[.)]\s+", "", text, flags=re.MULTILINE)

    parts: list[str] = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        subparts = re.split(r"(?<=[.!?])\s+|[,;]\s+|\s+and\s+|\s+also\s+|\s+plus\s+", line)
        for part in subparts:
            cleaned = part.strip()
            if len(cleaned) > 2:
                parts.append(cleaned)

    return parts


def _clean_title(phrase: str) -> str:
    title = phrase.strip().rstrip(".!?")
    title = re.sub(r"^(remind me to|need to|have to|don't forget to|i should)\s+", "", title, flags=re.I)
    return title[:1].upper() + title[1:] if title else "Untitled task"


def extract_tasks_locally(transcript: str) -> list[ExtractedTask]:
    """Rule-based fallback when Gemini quota is unavailable."""
    phrases = _split_phrases(transcript)
    if not phrases:
        phrases = [transcript.strip()]

    tasks: list[ExtractedTask] = []
    for phrase in phrases:
        task_type = _guess_type(phrase)
        due = _guess_due(phrase)
        start_time = due if task_type == TaskType.meeting and due else None

        tasks.append(
            ExtractedTask(
                title=_clean_title(phrase),
                description=None,
                type=task_type,
                quadrant=_guess_quadrant(phrase, task_type),
                start_time=start_time,
                due_date=due if task_type != TaskType.meeting else due,
            )
        )

    return tasks


def categorize_tasks_locally(tasks: list[dict]) -> dict[int, CoveyQuadrant]:
    result: dict[int, CoveyQuadrant] = {}
    for t in tasks:
        text = f"{t.get('title', '')} {t.get('type', '')}"
        task_type = TaskType(t.get("type", "general_todo"))
        q = _guess_quadrant(text, task_type)
        if q:
            result[t["id"]] = q
    return result


def nudge_checklist_locally(task_type: TaskType, title: str) -> str:
    if task_type == TaskType.meeting:
        return (
            f"Before «{title}»:\n"
            "• Charge your laptop\n"
            "• Check camera and mic\n"
            "• Open any docs or links you need\n"
            "• Grab water and settle in"
        )
    if task_type == TaskType.assignment:
        return (
            f"Before submitting «{title}»:\n"
            "• Check file name matches requirements\n"
            "• Verify links or repo are public if needed\n"
            "• Re-read the rubric once\n"
            "• Submit with time to spare"
        )
    return f"Quick prep for «{title}»:\n• Gather what you need\n• Block a few minutes of focus time"
