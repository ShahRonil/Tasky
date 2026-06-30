import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.config import settings
from app.services.gemini_service import AVAILABLE_TOOLS

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])

LIVE_SYSTEM_INSTRUCTION = (
    f"{settings.system_instruction}\n\n"
    "You are in live voice mode. Listen for implicit instructions and suggest tool invocations when appropriate. "
    f"Available tools: {json.dumps(AVAILABLE_TOOLS)}"
)


@router.websocket("/ws/live")
async def gemini_live_session(websocket: WebSocket):
    """
    WebSocket bridge for Gemini Live API real-time audio.
    Client sends PCM audio chunks as binary frames; receives audio + transcript events as JSON.
    """
    await websocket.accept()

    if not settings.gemini_api_key:
        await websocket.send_json({"type": "error", "message": "GEMINI_API_KEY not configured"})
        await websocket.close()
        return

    try:
        import google.generativeai as genai

        genai.configure(api_key=settings.gemini_api_key)

        await websocket.send_json({"type": "status", "state": "connecting"})

        # Gemini Live session — uses the multimodal live API when available
        model = genai.GenerativeModel(
            model_name=settings.gemini_model,
            system_instruction=LIVE_SYSTEM_INSTRUCTION,
        )

        await websocket.send_json({"type": "status", "state": "listening"})

        while True:
            message = await websocket.receive()

            if message.get("type") == "websocket.disconnect":
                break

            if "bytes" in message and message["bytes"]:
                audio_data = message["bytes"]
                # Process audio chunk — in production, stream via Gemini Live API session
                await websocket.send_json({
                    "type": "audio_received",
                    "bytes": len(audio_data),
                })

            elif "text" in message and message["text"]:
                data = json.loads(message["text"])

                if data.get("type") == "transcript":
                    from app.services.gemini_service import gemini_service

                    extracted, _source = await gemini_service.extract_tasks_from_transcript(data["text"])
                    await websocket.send_json({
                        "type": "tasks_extracted",
                        "tasks": [t.model_dump(mode="json") for t in extracted],
                    })

                elif data.get("type") == "tool_call":
                    tool_name = data.get("name")
                    if tool_name == "set_geofenced_trigger":
                        await websocket.send_json({
                            "type": "ambient_status",
                            "state": "waiting_for_location",
                            "location": data.get("location"),
                            "task_id": data.get("task_id"),
                        })
                    else:
                        await websocket.send_json({
                            "type": "tool_result",
                            "name": tool_name,
                            "status": "scheduled",
                        })

                elif data.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception as exc:
        logger.exception("WebSocket error")
        try:
            await websocket.send_json({"type": "error", "message": str(exc)})
        except Exception:
            pass
