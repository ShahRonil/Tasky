import asyncio
import json
import logging
import re
from datetime import datetime

import google.generativeai as genai
from google.api_core import exceptions as google_exceptions

from app.config import settings
from app.models.task import CoveyQuadrant, TaskType
from app.schemas.task import ExtractedTask
from app.services.local_extractor import (
    categorize_tasks_locally,
    extract_tasks_locally,
    nudge_checklist_locally,
)

logger = logging.getLogger(__name__)

TASK_EXTRACTION_PROMPT = """You are a task extraction engine for Tasky using the Covey Time Management Matrix.

Parse the user's unstructured transcript into a JSON array of tasks. Each task must match this schema:
{{
  "title": "string (concise action item)",
  "description": "string or null (extra context)",
  "type": "bill_payment | assignment | meeting | general_todo",
  "quadrant": "Q1_URGENT_IMPORTANT | Q2_IMPORTANT_NOT_URGENT | Q3_URGENT_NOT_IMPORTANT | Q4_NOT_URGENT_NOT_IMPORTANT | null",
  "start_time": "ISO 8601 datetime or null (for fixed meetings/events)",
  "due_date": "ISO 8601 datetime or null"
}}

Quadrant rules:
- Q1: Urgent AND important (crises, pressing deadlines today)
- Q2: Important but NOT urgent (planning, growth, prevention)
- Q3: Urgent but NOT important (interruptions, some emails)
- Q4: Neither urgent nor important (time wasters)

Type rules:
- meeting: scheduled calls, appointments, classes with a start time
- assignment: homework, projects, submissions
- bill_payment: bills, invoices, payments
- general_todo: everything else

Extract ALL implicit tasks. Infer dates/times from natural language (e.g. "tomorrow at 3pm", "next Friday").
Return ONLY a valid JSON array, no markdown fences or commentary.

Current datetime for reference: {now}
User transcript:
{transcript}
"""

MORNING_CATEGORIZATION_PROMPT = """Categorize each task into the Covey Matrix quadrant based on urgency and importance.
Return a JSON array with objects: {{"id": <task_id>, "quadrant": "<quadrant_enum>"}}

Tasks:
{tasks}

Return ONLY valid JSON array, no markdown.
"""

AVAILABLE_TOOLS = [
    {
        "name": "schedule_device_health_check",
        "description": "Checks local laptop/desktop battery levels and system resource availability before high-priority meetings.",
    },
    {
        "name": "generate_document_boilerplate",
        "description": "Pre-formats files or fetches public repository verification checks based on current assignment deadlines.",
    },
    {
        "name": "set_geofenced_trigger",
        "description": "Registers a GPS geofence webhook to trigger a task when the user arrives at a location.",
    },
]

QUOTA_PATTERNS = ("429", "quota", "rate limit", "ResourceExhausted", "exceeded your current quota")


def _is_quota_error(exc: Exception) -> bool:
    if isinstance(exc, google_exceptions.ResourceExhausted):
        return True
    msg = str(exc).lower()
    return any(p.lower() in msg for p in QUOTA_PATTERNS)


def _retry_seconds(exc: Exception) -> float | None:
    match = re.search(r"retry in ([\d.]+)s", str(exc), re.I)
    if match:
        return min(float(match.group(1)), 60.0)
    match = re.search(r'"seconds":\s*(\d+)', str(exc))
    if match:
        return min(float(match.group(1)), 60.0)
    return None


class GeminiService:
    def __init__(self) -> None:
        if settings.gemini_api_key:
            genai.configure(api_key=settings.gemini_api_key)
        self._models = settings.gemini_model_list

    def _get_model(self, model_name: str) -> genai.GenerativeModel:
        return genai.GenerativeModel(
            model_name=model_name,
            system_instruction=settings.system_instruction,
        )

    def _parse_json_array(self, text: str) -> list[dict]:
        cleaned = text.strip()
        fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
        if fence_match:
            cleaned = fence_match.group(1).strip()
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError:
            array_match = re.search(r"\[[\s\S]*\]", cleaned)
            if not array_match:
                raise ValueError(f"Gemini did not return valid JSON: {cleaned[:200]}") from None
            parsed = json.loads(array_match.group())
        if isinstance(parsed, dict):
            parsed = parsed.get("tasks", [parsed])
        if not isinstance(parsed, list):
            raise ValueError("Expected a JSON array of tasks")
        return parsed

    async def _generate(self, prompt: str) -> str:
        if not settings.gemini_api_key:
            raise ValueError("GEMINI_API_KEY is not configured")

        last_exc: Exception | None = None
        models = self._models if not settings.use_local_fallback else self._models[:1]
        max_attempts = 2 if not settings.use_local_fallback else 1

        for model_name in models:
            for attempt in range(max_attempts):
                try:
                    model = self._get_model(model_name)
                    coro = asyncio.to_thread(model.generate_content, prompt)
                    timeout = 20.0 if settings.use_local_fallback else 60.0
                    response = await asyncio.wait_for(coro, timeout=timeout)
                    if not response.text:
                        raise ValueError("Gemini returned an empty response")
                    return response.text
                except Exception as exc:
                    last_exc = exc
                    if _is_quota_error(exc) and not settings.use_local_fallback:
                        wait = _retry_seconds(exc)
                        if wait and attempt == 0:
                            logger.warning("Gemini quota hit on %s, retrying in %.0fs", model_name, wait)
                            await asyncio.sleep(wait)
                            continue
                        logger.warning("Gemini quota exceeded for %s, trying next model", model_name)
                        break
                    logger.warning("Gemini error on %s: %s", model_name, exc)
                    break

        raise last_exc or ValueError("All Gemini models failed")

    async def _extract_via_gemini(self, transcript: str) -> list[ExtractedTask]:
        prompt = TASK_EXTRACTION_PROMPT.format(
            now=datetime.utcnow().isoformat() + "Z",
            transcript=transcript,
        )
        raw = self._parse_json_array(await self._generate(prompt))
        return [ExtractedTask.model_validate(item) for item in raw]

    async def extract_tasks_from_transcript(self, transcript: str) -> tuple[list[ExtractedTask], str]:
        try:
            tasks = await self._extract_via_gemini(transcript)
            return tasks, "gemini"
        except Exception as exc:
            if settings.use_local_fallback:
                logger.warning("Using local task extractor (Gemini unavailable: %s)", exc)
                return extract_tasks_locally(transcript), "local"
            if _is_quota_error(exc):
                raise ValueError(
                    "Gemini API quota exceeded. Wait a minute and retry, or enable billing at "
                    "https://ai.google.dev/pricing"
                ) from exc
            raise

    async def categorize_tasks(self, tasks: list[dict]) -> dict[int, CoveyQuadrant]:
        if not tasks:
            return {}
        try:
            prompt = MORNING_CATEGORIZATION_PROMPT.format(tasks=json.dumps(tasks, default=str))
            raw = self._parse_json_array(await self._generate(prompt))
            return {item["id"]: CoveyQuadrant(item["quadrant"]) for item in raw}
        except Exception as exc:
            if settings.use_local_fallback:
                logger.warning("Using local categorization fallback: %s", exc)
                return categorize_tasks_locally(tasks)
            return {}

    async def generate_nudge_checklist(self, task_type: TaskType, title: str) -> str:
        try:
            prompt = f"""Generate a brief, empathetic preparation checklist for this upcoming item.
Task type: {task_type.value}
Title: {title}

For meetings: battery, dress, camera, document links.
For assignments: file naming, link/repo visibility, submission format.
Keep it under 5 bullet points. Be practical, not bubbly."""
            return (await self._generate(prompt)).strip()
        except Exception as exc:
            if settings.use_local_fallback:
                return nudge_checklist_locally(task_type, title)
            raise exc


gemini_service = GeminiService()
