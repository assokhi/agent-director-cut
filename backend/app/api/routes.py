"""
API Routes — REST endpoints + WebSocket for story generation.

Handles WebSocket streaming protocol, session management, and health checks.
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.responses import JSONResponse

from app.schemas.generation import (
    EventType,
    GenerationRequest,
    GenerationResponse,
    StreamEvent,
)

logger = logging.getLogger(__name__)

router = APIRouter()


# --- Active WebSocket Connections ---
active_connections: dict[str, WebSocket] = {}


# --- REST Endpoints ---

@router.get("/health", tags=["system"])
async def health_check() -> dict[str, str]:
    return {"status": "healthy", "service": "creative-director"}


@router.post("/api/sessions", tags=["sessions"])
async def create_session() -> dict[str, str]:
    """Create a new story generation session."""
    session_id = str(uuid.uuid4())
    return {"session_id": session_id, "status": "created"}


@router.get("/api/sessions/{session_id}", tags=["sessions"])
async def get_session(session_id: str) -> dict[str, Any]:
    """Get session status and metadata."""
    return {
        "session_id": session_id,
        "status": "active",
        "message": "Session state management will be connected in orchestrator",
    }


@router.post("/api/generate", tags=["generation"])
async def generate_story(request: GenerationRequest) -> GenerationResponse:
    """Start story generation (REST alternative to WebSocket)."""
    session_id = request.session_id or str(uuid.uuid4())
    return GenerationResponse(
        session_id=session_id,
        status="started",
        message="Use WebSocket /ws/story for streaming. REST endpoint starts async generation.",
    )


# --- WebSocket Endpoint ---

@router.websocket("/ws/story")
async def story_websocket(websocket: WebSocket):
    """Main WebSocket endpoint for story generation streaming.

    Protocol:
    1. Client connects → receives session
    2. Client sends: {"type": "start", "prompt": "..."} → receives questions
    3. Client sends: {"type": "answers", "data": {...}} → receives script + scenes
    4. Client sends: {"type": "feedback", "action": "..."} → loop or finalize
    """
    await websocket.accept()
    session_id = str(uuid.uuid4())
    active_connections[session_id] = websocket

    logger.info("WebSocket connected: session=%s", session_id)

    # Per-session state
    current_prompt = ""
    current_question_set = None
    current_script = None

    # Lazy-init agents (no provider router for now — uses fallback/heuristic mode)
    from app.agents.intake_agent import IntakeAgent
    from app.agents.director_agent import DirectorAgent
    from app.agents.feedback_agent import FeedbackAgent
    from app.schemas.feedback import ActionType, FeedbackAction

    intake = IntakeAgent(provider_router=None)
    director = DirectorAgent(provider_router=None)
    feedback_agent = FeedbackAgent()

    try:
        # Send session ID to client
        await websocket.send_json({
            "type": "session",
            "data": {"session_id": session_id},
        })

        while True:
            raw_message = await websocket.receive_text()
            message = json.loads(raw_message)
            msg_type = message.get("type", "")

            logger.info("Received message: type=%s session=%s", msg_type, session_id)

            # ─── START ───────────────────────────────
            if msg_type == "start":
                prompt = message.get("prompt", "").strip()
                if not prompt:
                    await websocket.send_json({
                        "type": "error",
                        "data": {"code": "EMPTY_PROMPT", "message": "Prompt is required"},
                    })
                    continue

                current_prompt = prompt

                # Phase: starting
                await websocket.send_json({
                    "type": "status",
                    "data": {"phase": "starting", "progress": 0.0, "session_id": session_id},
                })

                # Run intake agent — analyze prompt and generate smart questions
                try:
                    question_set = await intake.analyze_prompt(prompt)
                    current_question_set = question_set

                    # Send extracted context + questions
                    questions_data = [
                        {
                            "id": q.id,
                            "text": q.text,
                            "options": [
                                {
                                    "label": o.label,
                                    "value": o.value,
                                    "is_custom": o.is_custom,
                                    "is_auto": o.is_auto,
                                }
                                for o in q.options
                            ],
                            "required": q.required,
                            "category": q.category,
                        }
                        for q in question_set.questions
                    ]

                    await websocket.send_json({
                        "type": "question",
                        "data": {
                            "questions": questions_data,
                            "extracted": question_set.extracted_context,
                        },
                    })

                except Exception as e:
                    logger.error("Intake agent failed: %s", e, exc_info=True)
                    await websocket.send_json({
                        "type": "error",
                        "data": {"code": "INTAKE_ERROR", "message": str(e)},
                    })

            # ─── ANSWERS ─────────────────────────────
            elif msg_type == "answers":
                answers = message.get("data", {})

                await websocket.send_json({
                    "type": "status",
                    "data": {"phase": "processing_answers", "progress": 0.1},
                })

                try:
                    # Merge answers into FullContext
                    context = intake.merge_answers(
                        current_question_set, answers, current_prompt
                    )

                    await websocket.send_json({
                        "type": "status",
                        "data": {"phase": "scripting", "progress": 0.2},
                    })

                    # Generate script via Director Agent
                    script = await director.generate_script(context)
                    current_script = script

                    # Send script overview
                    script_data = {
                        "title": script.title,
                        "theme": script.theme,
                        "scene_count": len(script.scenes),
                        "total_duration": script.total_duration,
                        "scenes": [
                            {
                                "number": s.number,
                                "title": f"Scene {s.number}",
                                "narration_text": s.narration_text,
                                "visual_description": s.visual_description,
                            }
                            for s in script.scenes
                        ],
                    }

                    await websocket.send_json({
                        "type": "script",
                        "data": script_data,
                    })

                    # Stream per-scene text events
                    for i, scene in enumerate(script.scenes):
                        progress = 0.3 + (0.4 * (i + 1) / len(script.scenes))

                        await websocket.send_json({
                            "type": "text",
                            "scene": scene.number,
                            "data": scene.narration_text,
                        })

                        await websocket.send_json({
                            "type": "status",
                            "data": {
                                "phase": f"generating_scene_{scene.number}",
                                "progress": progress,
                            },
                        })

                    # Request feedback from user
                    await websocket.send_json({
                        "type": "status",
                        "data": {"phase": "feedback", "progress": 1.0},
                    })

                    await websocket.send_json({
                        "type": "feedback_request",
                        "data": {
                            "message": "Story script generated! Review and choose an action.",
                            "iteration": 1,
                        },
                    })

                except Exception as e:
                    logger.error("Script generation failed: %s", e, exc_info=True)
                    await websocket.send_json({
                        "type": "error",
                        "data": {"code": "SCRIPT_ERROR", "message": str(e)},
                    })

            # ─── FEEDBACK ────────────────────────────
            elif msg_type == "feedback":
                action = message.get("action", "")
                details = message.get("details", "")
                target_scene = message.get("target_scene")

                try:
                    fb_action = FeedbackAction(
                        action=ActionType(action),
                        reason=details if action == "reject" else None,
                        details=details if action == "modify" else None,
                        target_scene=target_scene,
                    )

                    plan = await feedback_agent.process_feedback(session_id, fb_action)

                    if plan["action"] == "finalize":
                        await websocket.send_json({
                            "type": "status",
                            "data": {"phase": "finalized", "progress": 1.0},
                        })

                    elif plan["action"] == "terminate":
                        await websocket.send_json({
                            "type": "status",
                            "data": {"phase": "terminated"},
                        })
                        break

                    elif plan["action"] == "pause":
                        await websocket.send_json({
                            "type": "status",
                            "data": {"phase": "paused", "session_id": session_id},
                        })

                    elif plan["action"] in ("regenerate_all", "regenerate_scene"):
                        await websocket.send_json({
                            "type": "status",
                            "data": {"phase": "regenerating", "progress": 0.0},
                        })

                        # Revise script
                        if current_script:
                            revised = await director.revise_script(current_script, fb_action)
                            current_script = revised

                            script_data = {
                                "title": revised.title,
                                "theme": revised.theme,
                                "scene_count": len(revised.scenes),
                                "total_duration": revised.total_duration,
                                "scenes": [
                                    {
                                        "number": s.number,
                                        "title": f"Scene {s.number}",
                                        "narration_text": s.narration_text,
                                        "visual_description": s.visual_description,
                                    }
                                    for s in revised.scenes
                                ],
                            }

                            await websocket.send_json({
                                "type": "script",
                                "data": script_data,
                            })

                            for scene in revised.scenes:
                                await websocket.send_json({
                                    "type": "text",
                                    "scene": scene.number,
                                    "data": scene.narration_text,
                                })

                        await websocket.send_json({
                            "type": "feedback_request",
                            "data": {
                                "message": "Revised script ready! Review again.",
                                "iteration": feedback_agent._store.get_history(session_id).total_iterations,
                            },
                        })

                except ValueError:
                    await websocket.send_json({
                        "type": "error",
                        "data": {"code": "INVALID_ACTION", "message": f"Unknown feedback action: {action}"},
                    })
                except Exception as e:
                    logger.error("Feedback processing failed: %s", e, exc_info=True)
                    await websocket.send_json({
                        "type": "error",
                        "data": {"code": "FEEDBACK_ERROR", "message": str(e)},
                    })

            # ─── RESUME ──────────────────────────────
            elif msg_type == "resume":
                resume_session_id = message.get("session_id", "")
                await websocket.send_json({
                    "type": "status",
                    "data": {"phase": "resuming", "session_id": resume_session_id},
                })

            # ─── ERROR RESPONSE ──────────────────────
            elif msg_type == "error_response":
                user_action = message.get("action", "")
                scene = message.get("scene")
                await websocket.send_json({
                    "type": "status",
                    "data": {"phase": f"handling_error_{user_action}", "scene": scene},
                })

            # ─── COST RESPONSE ───────────────────────
            elif msg_type == "cost_response":
                confirmed = message.get("confirmed", False)
                if not confirmed:
                    await websocket.send_json({
                        "type": "status",
                        "data": {"phase": "generation_cancelled"},
                    })

            # ─── UNKNOWN ─────────────────────────────
            else:
                await websocket.send_json({
                    "type": "error",
                    "data": {"code": "UNKNOWN_TYPE", "message": f"Unknown message type: {msg_type}"},
                })

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected: session=%s", session_id)
    except json.JSONDecodeError as e:
        logger.error("Invalid JSON from client: %s", e)
        await websocket.send_json({
            "type": "error",
            "data": {"code": "INVALID_JSON", "message": str(e)},
        })
    except Exception as e:
        logger.error("WebSocket error for session=%s: %s", session_id, e, exc_info=True)
        try:
            await websocket.send_json({
                "type": "error",
                "data": {"code": "INTERNAL_ERROR", "message": "An internal error occurred"},
            })
        except Exception:
            pass
    finally:
        active_connections.pop(session_id, None)
        logger.info("WebSocket cleanup: session=%s", session_id)


# --- Helper: Send event to a session ---

async def send_event(session_id: str, event: StreamEvent) -> bool:
    """Send a streaming event to a connected WebSocket client."""
    ws = active_connections.get(session_id)
    if ws:
        try:
            await ws.send_json(event.to_ws_message())
            return True
        except Exception as e:
            logger.error("Failed to send event to session %s: %s", session_id, e)
    return False
