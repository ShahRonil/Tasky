import json
import logging
from datetime import datetime, timedelta

from app.config import settings
from app.models.task import Task

logger = logging.getLogger(__name__)


async def schedule_nudge_for_task(task: Task) -> datetime | None:
    """Schedule a Cloud Task to fire 1 hour before the event. Falls back to logging in dev."""
    event_time = task.start_time or task.due_date
    if not event_time:
        return None

    nudge_time = event_time - timedelta(hours=1)
    if nudge_time <= datetime.utcnow():
        return None

    if not settings.gcp_project_id:
        logger.info(
            "Dev mode: would schedule nudge for task %s at %s",
            task.id,
            nudge_time.isoformat(),
        )
        return nudge_time

    try:
        from google.cloud import tasks_v2
        from google.protobuf import timestamp_pb2

        client = tasks_v2.CloudTasksClient()
        parent = client.queue_path(settings.gcp_project_id, settings.gcp_location, settings.cloud_tasks_queue)

        schedule_time = timestamp_pb2.Timestamp()
        schedule_time.FromDatetime(nudge_time)

        task_body = json.dumps({"task_id": task.id}).encode()
        url = f"{settings.service_url}/api/nudges/execute?task_id={task.id}"

        cloud_task = {
            "http_request": {
                "http_method": tasks_v2.HttpMethod.POST,
                "url": url,
                "headers": {"Content-Type": "application/json"},
                "body": task_body,
            },
            "schedule_time": schedule_time,
        }

        client.create_task(request={"parent": parent, "task": cloud_task})
        logger.info("Scheduled nudge for task %s at %s", task.id, nudge_time.isoformat())
    except Exception as exc:
        logger.warning("Cloud Tasks scheduling failed: %s", exc)

    return nudge_time
