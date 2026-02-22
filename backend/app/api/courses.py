import json
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sse_starlette.sse import EventSourceResponse

from app.api.deps import get_current_user, get_db
from app.agents.workflow import course_graph, CourseState
from app.core.database import AsyncSessionLocal
from app.models.course import Course, GenerationLog
from app.models.user import User

router = APIRouter()
logger = logging.getLogger(__name__)


class GenerateRequest(BaseModel):
    topic: str


class CourseResponse(BaseModel):
    id: str
    topic: str
    status: str
    course_content: Optional[str]
    iterations: int
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float
    created_at: datetime
    completed_at: Optional[datetime]

    model_config = {"from_attributes": True}


def map_langgraph_event(event: dict) -> Optional[dict]:
    """Translate LangGraph v2 stream events to frontend SSE events."""
    event_type = event.get("event")
    name = event.get("name", "")
    data = event.get("data", {})

    if event_type == "on_chain_start":
        if name in ("researcher", "judge", "content_builder"):
            return {"type": "agent_start", "agent": name, "message": f"Starting {name}..."}

    elif event_type == "on_chain_end":
        if name in ("researcher", "judge", "content_builder"):
            output = data.get("output", {})
            if name == "judge":
                judge_status = output.get("judge_status", "")
                judge_feedback = output.get("judge_feedback", "")
                iteration = output.get("iteration", 0)
                return {
                    "type": "judge_result",
                    "agent": name,
                    "status": judge_status,
                    "feedback": judge_feedback,
                    "iteration": iteration,
                    "message": f"Judge verdict: {judge_status}",
                }
            return {"type": "agent_end", "agent": name, "message": f"{name} complete"}

    elif event_type == "on_tool_start":
        tool_input = data.get("input", {})
        return {
            "type": "tool_call",
            "tool": name,
            "input": str(tool_input)[:200],
            "message": f"Searching Wikipedia: {str(tool_input)[:100]}...",
        }

    elif event_type == "on_tool_end":
        output = str(data.get("output", ""))
        return {
            "type": "tool_result",
            "tool": name,
            "result": output[:300],
            "message": f"Wikipedia result received ({len(output)} chars)",
        }

    elif event_type == "on_chat_model_stream":
        chunk = data.get("chunk")
        if chunk and hasattr(chunk, "content") and chunk.content:
            return {"type": "content_stream", "delta": chunk.content}

    return None


@router.post("/generate")
async def generate_course(
    req: GenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not req.topic.strip():
        raise HTTPException(status_code=400, detail="Topic cannot be empty")

    # Create course record
    course = Course(
        user_id=current_user.id,
        topic=req.topic.strip(),
        status="running",
    )
    db.add(course)
    await db.flush()
    await db.refresh(course)
    course_id = course.id
    await db.commit()

    logger.info(f"Starting course generation for topic='{req.topic}' course_id={course_id}")

    async def event_stream():
        input_tokens = 0
        output_tokens = 0
        final_state = {}

        try:
            yield {
                "data": json.dumps({
                    "type": "start",
                    "course_id": course_id,
                    "message": f"Starting course generation for: {req.topic}",
                })
            }

            initial_state: CourseState = {
                "topic": req.topic.strip(),
                "research_findings": "",
                "judge_status": "",
                "judge_feedback": "",
                "course_content": "",
                "iteration": 0,
                "messages": [],
            }

            async for event in course_graph.astream_events(initial_state, version="v2"):
                # Track token usage from LLM response events
                if event.get("event") == "on_chat_model_end":
                    usage = event.get("data", {}).get("output", {})
                    if hasattr(usage, "usage_metadata") and usage.usage_metadata:
                        input_tokens += usage.usage_metadata.get("input_tokens", 0)
                        output_tokens += usage.usage_metadata.get("output_tokens", 0)

                sse_event = map_langgraph_event(event)
                if sse_event:
                    # Log judge verdicts and iterations
                    if sse_event["type"] == "judge_result":
                        async with AsyncSessionLocal() as log_db:
                            log_entry = GenerationLog(
                                course_id=course_id,
                                agent="judge",
                                message=f"Verdict: {sse_event['status']} - {sse_event['feedback'][:200]}",
                                level="info",
                            )
                            log_db.add(log_entry)
                            await log_db.commit()

                    yield {"data": json.dumps(sse_event)}

                # Capture final state
                if event.get("event") == "on_chain_end" and event.get("name") == "LangGraph":
                    final_state = event.get("data", {}).get("output", {})

            # Update course record with results
            async with AsyncSessionLocal() as update_db:
                result = await update_db.execute(select(Course).where(Course.id == course_id))
                db_course = result.scalar_one_or_none()
                if db_course:
                    db_course.status = "completed"
                    db_course.course_content = final_state.get("course_content", "")
                    db_course.research_findings = final_state.get("research_findings", "")
                    db_course.judge_feedback_json = json.dumps({
                        "status": final_state.get("judge_status", ""),
                        "feedback": final_state.get("judge_feedback", ""),
                    })
                    db_course.iterations = final_state.get("iteration", 0)
                    db_course.input_tokens = input_tokens
                    db_course.output_tokens = output_tokens
                    # GPT-4o pricing: $2.50/M input, $10/M output
                    db_course.estimated_cost_usd = (
                        input_tokens * 2.5 / 1_000_000 + output_tokens * 10 / 1_000_000
                    )
                    db_course.completed_at = datetime.now(timezone.utc)
                    await update_db.commit()

            yield {
                "data": json.dumps({
                    "type": "complete",
                    "course_id": course_id,
                    "message": "Course generation complete!",
                    "iterations": final_state.get("iteration", 0),
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                })
            }

        except Exception as e:
            logger.exception(f"Error generating course {course_id}: {e}")
            async with AsyncSessionLocal() as err_db:
                result = await err_db.execute(select(Course).where(Course.id == course_id))
                db_course = result.scalar_one_or_none()
                if db_course:
                    db_course.status = "failed"
                    await err_db.commit()

            yield {
                "data": json.dumps({
                    "type": "error",
                    "message": f"Generation failed: {str(e)}",
                    "course_id": course_id,
                })
            }

    return EventSourceResponse(event_stream())


@router.get("/public", response_model=list[CourseResponse])
async def list_public_courses(db: AsyncSession = Depends(get_db)):
    """All completed courses, no auth required."""
    result = await db.execute(
        select(Course)
        .where(Course.status == "completed")
        .order_by(Course.created_at.desc())
        .limit(50)
    )
    return result.scalars().all()


@router.get("/", response_model=list[CourseResponse])
async def list_courses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Course)
        .where(Course.user_id == current_user.id)
        .order_by(Course.created_at.desc())
        .limit(50)
    )
    return result.scalars().all()


@router.get("/{course_id}/public", response_model=CourseResponse)
async def get_public_course(course_id: str, db: AsyncSession = Depends(get_db)):
    """Single completed course, no auth required."""
    result = await db.execute(
        select(Course).where(Course.id == course_id, Course.status == "completed")
    )
    course = result.scalar_one_or_none()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


@router.get("/{course_id}", response_model=CourseResponse)
async def get_course(
    course_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Course).where(Course.id == course_id, Course.user_id == current_user.id)
    )
    course = result.scalar_one_or_none()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    return course


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(
    course_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Course).where(Course.id == course_id, Course.user_id == current_user.id)
    )
    course = result.scalar_one_or_none()
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")
    await db.delete(course)
