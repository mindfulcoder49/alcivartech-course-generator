"""
Evaluation system API.

All routes require admin JWT unless noted.
The /runs/{id}/pass-fail endpoint accepts a static X-Eval-Key header
(no JWT needed) for use by the canary deploy script.
"""
import json
import logging
import time
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.eval_scorer import check_hallucinations, score_output
from app.agents.eval_test_creator import generate_test_cases
from app.agents.researcher import create_researcher_agent
from app.agents.judge import run_judge
from app.agents.content_builder import run_content_builder
from app.agents.workflow import course_graph
from app.api.deps import get_current_admin, get_db
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.eval import EvalResult, EvalRun, EvalTestCase, EvalTestSet
from app.models.user import User

from langchain_core.messages import HumanMessage

router = APIRouter()
logger = logging.getLogger(__name__)


# ── Pydantic schemas ───────────────────────────────────────────────────────────

class TestSetCreate(BaseModel):
    name: str
    description: Optional[str] = None
    agent_type: str  # researcher | judge | content_builder | full_pipeline


class TestSetResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    agent_type: str
    created_by_user_id: str
    created_at: datetime
    case_count: int = 0
    is_gate: bool = False

    model_config = {"from_attributes": True}


class TestCaseResponse(BaseModel):
    id: str
    test_set_id: str
    input_json: str
    golden_output: Optional[str]
    golden_metadata: Optional[str]
    notes: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class TestCasePatch(BaseModel):
    input_json: Optional[str] = None
    golden_output: Optional[str] = None
    golden_metadata: Optional[str] = None
    notes: Optional[str] = None


class GenerateCasesRequest(BaseModel):
    n: int = 5


class EvalRunCreate(BaseModel):
    test_set_id: str
    threshold_score: float = 7.0
    runs_per_case: int = 1
    triggered_by: str = "manual"
    notes: Optional[str] = None


class EvalRunResponse(BaseModel):
    id: str
    test_set_id: str
    status: str
    threshold_score: float
    runs_per_case: int
    actual_avg_score: Optional[float]
    passed_threshold: Optional[bool]
    triggered_by: str
    created_at: datetime
    completed_at: Optional[datetime]
    notes: Optional[str]

    model_config = {"from_attributes": True}


class EvalResultResponse(BaseModel):
    id: str
    eval_run_id: str
    test_case_id: str
    actual_output: Optional[str]
    tool_calls_json: Optional[str]
    llm_score: Optional[float]
    llm_reasoning: Optional[str]
    latency_ms: Optional[int]
    input_tokens: int
    output_tokens: int
    error: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class PassFailResponse(BaseModel):
    passed: bool
    avg_score: float
    threshold: float
    status: str


# ── Direct agent invocation ────────────────────────────────────────────────────

class InvokeResearcherRequest(BaseModel):
    topic: str
    judge_feedback: Optional[str] = None


class InvokeJudgeRequest(BaseModel):
    topic: str
    research_findings: str


class InvokeContentBuilderRequest(BaseModel):
    topic: str
    research_findings: str


class InvokeFullPipelineRequest(BaseModel):
    topic: str


@router.post("/invoke/researcher")
async def invoke_researcher(
    req: InvokeResearcherRequest,
    admin: User = Depends(get_current_admin),
):
    """Run the researcher agent in isolation and return findings + tool calls."""
    research_prompt = (
        f"Research the following topic thoroughly using Wikipedia: {req.topic}\n\n"
        "Search for the main topic, key subtopics, history, applications, and important concepts. "
        "Synthesize everything into a comprehensive research summary."
    )
    if req.judge_feedback:
        research_prompt = (
            f"Research the topic: {req.topic}\n\n"
            f"Previous research was judged insufficient. Feedback:\n{req.judge_feedback}\n\n"
            "Please perform thorough research using Wikipedia, specifically addressing the gaps identified above."
        )

    agent = create_researcher_agent()
    t0 = time.monotonic()
    result = await agent.ainvoke({"messages": [HumanMessage(content=research_prompt)]})
    latency_ms = int((time.monotonic() - t0) * 1000)

    final_msg = result["messages"][-1]
    research_findings = final_msg.content if hasattr(final_msg, "content") else str(final_msg)

    # Extract tool calls from message history
    tool_calls = []
    for msg in result["messages"]:
        if hasattr(msg, "tool_calls") and msg.tool_calls:
            for tc in msg.tool_calls:
                tool_calls.append({
                    "name": tc["name"],
                    "query": tc["args"].get("query", tc["args"].get("tool_input", "")),
                })

    return {
        "research_findings": research_findings,
        "tool_calls": tool_calls,
        "latency_ms": latency_ms,
    }


@router.post("/invoke/judge")
async def invoke_judge(
    req: InvokeJudgeRequest,
    admin: User = Depends(get_current_admin),
):
    """Run the judge agent in isolation."""
    t0 = time.monotonic()
    verdict = await run_judge(req.topic, req.research_findings)
    latency_ms = int((time.monotonic() - t0) * 1000)
    return {
        "status": verdict.status,
        "feedback": verdict.feedback,
        "latency_ms": latency_ms,
    }


@router.post("/invoke/content-builder")
async def invoke_content_builder(
    req: InvokeContentBuilderRequest,
    admin: User = Depends(get_current_admin),
):
    """Run the content builder agent in isolation."""
    t0 = time.monotonic()
    content = await run_content_builder(req.topic, req.research_findings)
    latency_ms = int((time.monotonic() - t0) * 1000)
    return {
        "course_content": content,
        "latency_ms": latency_ms,
    }


@router.post("/invoke/full-pipeline")
async def invoke_full_pipeline(
    req: InvokeFullPipelineRequest,
    admin: User = Depends(get_current_admin),
):
    """Run the complete LangGraph workflow in isolation."""
    from app.agents.workflow import CourseState
    t0 = time.monotonic()
    initial_state: CourseState = {
        "topic": req.topic,
        "research_findings": "",
        "judge_status": "",
        "judge_feedback": "",
        "course_content": "",
        "iteration": 0,
        "messages": [],
    }
    final_state = await course_graph.ainvoke(initial_state)
    latency_ms = int((time.monotonic() - t0) * 1000)
    raw_sources = _extract_raw_sources(final_state.get("messages", []))
    return {
        "course_content": final_state.get("course_content", ""),
        "research_synthesis": final_state.get("research_findings", ""),
        "raw_sources": raw_sources,  # actual Wikipedia text fetched
        "iterations": final_state.get("iteration", 0),
        "judge_status": final_state.get("judge_status", ""),
        "latency_ms": latency_ms,
    }


# ── Test set CRUD ──────────────────────────────────────────────────────────────

@router.post("/test-sets", response_model=TestSetResponse)
async def create_test_set(
    body: TestSetCreate,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    valid_types = ("researcher", "judge", "content_builder", "full_pipeline")
    if body.agent_type not in valid_types:
        raise HTTPException(400, f"agent_type must be one of {valid_types}")

    ts = EvalTestSet(
        name=body.name,
        description=body.description,
        agent_type=body.agent_type,
        created_by_user_id=admin.id,
    )
    db.add(ts)
    await db.flush()

    return TestSetResponse(
        id=ts.id,
        name=ts.name,
        description=ts.description,
        agent_type=ts.agent_type,
        created_by_user_id=ts.created_by_user_id,
        created_at=ts.created_at,
        case_count=0,
        is_gate=ts.is_gate,
    )


@router.get("/test-sets", response_model=list[TestSetResponse])
async def list_test_sets(
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(EvalTestSet).order_by(EvalTestSet.created_at.desc())
    )
    test_sets = result.scalars().all()
    out = []
    for ts in test_sets:
        count = await db.scalar(
            select(func.count()).select_from(EvalTestCase).where(
                EvalTestCase.test_set_id == ts.id
            )
        ) or 0
        out.append(TestSetResponse(
            id=ts.id,
            name=ts.name,
            description=ts.description,
            agent_type=ts.agent_type,
            created_by_user_id=ts.created_by_user_id,
            created_at=ts.created_at,
            case_count=count,
            is_gate=ts.is_gate,
        ))
    return out


@router.get("/test-sets/{test_set_id}")
async def get_test_set(
    test_set_id: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    ts = await db.get(EvalTestSet, test_set_id)
    if not ts:
        raise HTTPException(404, "Test set not found")

    result = await db.execute(
        select(EvalTestCase)
        .where(EvalTestCase.test_set_id == test_set_id)
        .order_by(EvalTestCase.created_at)
    )
    cases = result.scalars().all()

    return {
        "id": ts.id,
        "name": ts.name,
        "description": ts.description,
        "agent_type": ts.agent_type,
        "created_by_user_id": ts.created_by_user_id,
        "created_at": ts.created_at.isoformat(),
        "cases": [
            {
                "id": c.id,
                "input_json": c.input_json,
                "golden_output": c.golden_output,
                "golden_metadata": c.golden_metadata,
                "notes": c.notes,
                "created_at": c.created_at.isoformat(),
            }
            for c in cases
        ],
    }


@router.delete("/test-sets/{test_set_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_test_set(
    test_set_id: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    ts = await db.get(EvalTestSet, test_set_id)
    if not ts:
        raise HTTPException(404, "Test set not found")
    await db.delete(ts)


# ── Gate test set management ───────────────────────────────────────────────────

@router.patch("/test-sets/{test_set_id}/set-gate", response_model=TestSetResponse)
async def set_gate_test_set(
    test_set_id: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Mark one test set as the deploy gate and unmark all others.
    If the test set is already the gate, calling this again clears the gate (toggle off).
    """
    ts = await db.get(EvalTestSet, test_set_id)
    if not ts:
        raise HTTPException(404, "Test set not found")

    if ts.is_gate:
        # Toggle off — no gate set
        ts.is_gate = False
    else:
        # Clear any existing gate, then set this one
        existing = await db.execute(
            select(EvalTestSet).where(EvalTestSet.is_gate == True)  # noqa: E712
        )
        for other in existing.scalars().all():
            other.is_gate = False
        ts.is_gate = True

    await db.flush()

    count = await db.scalar(
        select(func.count()).select_from(EvalTestCase).where(
            EvalTestCase.test_set_id == ts.id
        )
    ) or 0

    return TestSetResponse(
        id=ts.id,
        name=ts.name,
        description=ts.description,
        agent_type=ts.agent_type,
        created_by_user_id=ts.created_by_user_id,
        created_at=ts.created_at,
        case_count=count,
        is_gate=ts.is_gate,
    )


@router.get("/gate")
async def get_gate_test_set(
    x_eval_key: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns the currently selected gate test set.
    Accepts X-Eval-Key header so the deploy script can call it without a JWT.
    Returns 404 if no gate is configured.
    """
    if not x_eval_key or not settings.eval_api_key or x_eval_key != settings.eval_api_key:
        raise HTTPException(403, "Invalid or missing X-Eval-Key header")

    result = await db.execute(
        select(EvalTestSet).where(EvalTestSet.is_gate == True)  # noqa: E712
    )
    ts = result.scalar_one_or_none()
    if not ts:
        raise HTTPException(404, "No gate test set configured. Set one in Admin → Evaluation.")

    count = await db.scalar(
        select(func.count()).select_from(EvalTestCase).where(
            EvalTestCase.test_set_id == ts.id
        )
    ) or 0

    return {
        "id": ts.id,
        "name": ts.name,
        "agent_type": ts.agent_type,
        "case_count": count,
        "description": ts.description,
    }


# ── Test case management ───────────────────────────────────────────────────────

@router.patch("/test-cases/{case_id}", response_model=TestCaseResponse)
async def update_test_case(
    case_id: str,
    body: TestCasePatch,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    case = await db.get(EvalTestCase, case_id)
    if not case:
        raise HTTPException(404, "Test case not found")

    if body.input_json is not None:
        case.input_json = body.input_json
    if body.golden_output is not None:
        case.golden_output = body.golden_output
    if body.golden_metadata is not None:
        case.golden_metadata = body.golden_metadata
    if body.notes is not None:
        case.notes = body.notes

    await db.flush()
    return case


@router.delete("/test-cases/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_test_case(
    case_id: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    case = await db.get(EvalTestCase, case_id)
    if not case:
        raise HTTPException(404, "Test case not found")
    await db.delete(case)


# ── Generate cases (SSE) ───────────────────────────────────────────────────────

@router.post("/test-sets/{test_set_id}/generate-cases")
async def generate_cases(
    test_set_id: str,
    body: GenerateCasesRequest,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """Call the test creator agent to generate N cases and persist them. Returns SSE stream."""
    ts = await db.get(EvalTestSet, test_set_id)
    if not ts:
        raise HTTPException(404, "Test set not found")

    if not (1 <= body.n <= 20):
        raise HTTPException(400, "n must be between 1 and 20")

    agent_type = ts.agent_type

    async def stream():
        yield _sse({"type": "start", "message": f"Generating {body.n} test cases..."})
        try:
            cases = await generate_test_cases(agent_type, body.n)
        except Exception as e:
            yield _sse({"type": "error", "message": str(e)})
            return

        async with AsyncSessionLocal() as session:
            created_ids = []
            for i, c in enumerate(cases):
                inp = {"topic": c.topic}
                if c.research_findings:
                    inp["research_findings"] = c.research_findings
                tc = EvalTestCase(
                    test_set_id=test_set_id,
                    input_json=json.dumps(inp),
                    notes=c.notes,
                )
                session.add(tc)
                await session.flush()
                created_ids.append(tc.id)
                yield _sse({
                    "type": "case_created",
                    "index": i + 1,
                    "total": len(cases),
                    "topic": c.topic,
                    "notes": c.notes,
                    "id": tc.id,
                })
            await session.commit()

        yield _sse({
            "type": "complete",
            "message": f"Created {len(cases)} test cases.",
            "case_ids": created_ids,
        })

    return StreamingResponse(stream(), media_type="text/event-stream")


# ── Generate golden answers (SSE) ─────────────────────────────────────────────

@router.post("/test-sets/{test_set_id}/generate-golden")
async def generate_golden(
    test_set_id: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """Run the target agent on each test case and store its output as the golden answer."""
    ts = await db.get(EvalTestSet, test_set_id)
    if not ts:
        raise HTTPException(404, "Test set not found")

    result = await db.execute(
        select(EvalTestCase)
        .where(EvalTestCase.test_set_id == test_set_id)
        .order_by(EvalTestCase.created_at)
    )
    cases = result.scalars().all()

    if not cases:
        raise HTTPException(400, "No test cases in this set. Generate cases first.")

    agent_type = ts.agent_type

    async def stream():
        yield _sse({"type": "start", "message": f"Generating golden answers for {len(cases)} cases..."})

        for i, case in enumerate(cases):
            try:
                input_data = json.loads(case.input_json)
                topic = input_data.get("topic", "")
                research_findings = input_data.get("research_findings", "")
            except Exception:
                yield _sse({"type": "error", "message": f"Case {case.id}: invalid input_json"})
                continue

            yield _sse({
                "type": "case_start",
                "index": i + 1,
                "total": len(cases),
                "topic": topic,
                "case_id": case.id,
            })

            try:
                golden_output = None
                golden_metadata = None
                tool_calls = []

                if agent_type == "researcher":
                    research_prompt = (
                        f"Research the following topic thoroughly using Wikipedia: {topic}\n\n"
                        "Search for the main topic, key subtopics, history, applications, and important concepts. "
                        "Synthesize everything into a comprehensive research summary."
                    )
                    agent = create_researcher_agent()
                    res = await agent.ainvoke({"messages": [HumanMessage(content=research_prompt)]})
                    final_msg = res["messages"][-1]
                    golden_output = final_msg.content if hasattr(final_msg, "content") else str(final_msg)
                    for msg in res["messages"]:
                        if hasattr(msg, "tool_calls") and msg.tool_calls:
                            for tc in msg.tool_calls:
                                tool_calls.append({
                                    "name": tc["name"],
                                    "query": tc["args"].get("query", ""),
                                })

                elif agent_type == "judge":
                    if not research_findings:
                        # Run researcher first to get real findings
                        research_prompt = f"Research the following topic thoroughly using Wikipedia: {topic}"
                        agent = create_researcher_agent()
                        res = await agent.ainvoke({"messages": [HumanMessage(content=research_prompt)]})
                        final_msg = res["messages"][-1]
                        research_findings = final_msg.content if hasattr(final_msg, "content") else ""
                        # Update the case input_json with the real findings
                        async with AsyncSessionLocal() as session:
                            c = await session.get(EvalTestCase, case.id)
                            if c:
                                updated_input = {"topic": topic, "research_findings": research_findings}
                                c.input_json = json.dumps(updated_input)
                                await session.commit()
                    verdict = await run_judge(topic, research_findings)
                    golden_output = verdict.feedback
                    golden_metadata = json.dumps({"expected_status": verdict.status})

                elif agent_type == "content_builder":
                    if not research_findings:
                        research_prompt = f"Research the following topic thoroughly using Wikipedia: {topic}"
                        agent = create_researcher_agent()
                        res = await agent.ainvoke({"messages": [HumanMessage(content=research_prompt)]})
                        final_msg = res["messages"][-1]
                        research_findings = final_msg.content if hasattr(final_msg, "content") else ""
                        async with AsyncSessionLocal() as session:
                            c = await session.get(EvalTestCase, case.id)
                            if c:
                                updated_input = {"topic": topic, "research_findings": research_findings}
                                c.input_json = json.dumps(updated_input)
                                await session.commit()
                    golden_output = await run_content_builder(topic, research_findings)

                elif agent_type == "full_pipeline":
                    from app.agents.workflow import CourseState
                    initial_state: CourseState = {
                        "topic": topic,
                        "research_findings": "",
                        "judge_status": "",
                        "judge_feedback": "",
                        "course_content": "",
                        "iteration": 0,
                        "messages": [],
                    }
                    final_state = await course_graph.ainvoke(initial_state)
                    golden_output = final_state.get("course_content", "")
                    golden_metadata = json.dumps({"iterations": final_state.get("iteration", 0)})

                # Persist golden answer
                async with AsyncSessionLocal() as session:
                    c = await session.get(EvalTestCase, case.id)
                    if c:
                        c.golden_output = golden_output
                        if golden_metadata:
                            c.golden_metadata = golden_metadata
                        await session.commit()

                yield _sse({
                    "type": "case_done",
                    "index": i + 1,
                    "total": len(cases),
                    "case_id": case.id,
                    "preview": (golden_output or "")[:120],
                })

            except Exception as e:
                logger.exception(f"Error generating golden for case {case.id}")
                yield _sse({"type": "case_error", "case_id": case.id, "message": str(e)})

        yield _sse({"type": "complete", "message": "Golden answers generated."})

    return StreamingResponse(stream(), media_type="text/event-stream")


# ── Eval runs ─────────────────────────────────────────────────────────────────

@router.post("/runs", response_model=EvalRunResponse)
async def create_eval_run(
    body: EvalRunCreate,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    ts = await db.get(EvalTestSet, body.test_set_id)
    if not ts:
        raise HTTPException(404, "Test set not found")

    run = EvalRun(
        test_set_id=body.test_set_id,
        threshold_score=body.threshold_score,
        runs_per_case=max(1, min(body.runs_per_case, 5)),
        triggered_by=body.triggered_by,
        notes=body.notes,
    )
    db.add(run)
    await db.flush()
    return run


@router.get("/runs", response_model=list[EvalRunResponse])
async def list_eval_runs(
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(EvalRun).order_by(EvalRun.created_at.desc()).limit(50))
    return result.scalars().all()


@router.get("/runs/{run_id}", response_model=EvalRunResponse)
async def get_eval_run(
    run_id: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    run = await db.get(EvalRun, run_id)
    if not run:
        raise HTTPException(404, "Eval run not found")
    return run


@router.get("/runs/{run_id}/results")
async def get_eval_results(
    run_id: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(EvalResult)
        .where(EvalResult.eval_run_id == run_id)
        .order_by(EvalResult.created_at)
    )
    results = result.scalars().all()
    return [
        {
            "id": r.id,
            "test_case_id": r.test_case_id,
            "actual_output": r.actual_output,
            "llm_score": r.llm_score,
            "llm_reasoning": r.llm_reasoning,
            "content_score": r.content_score,
            "hallucination_score": r.hallucination_score,
            "hallucination_flags": json.loads(r.hallucination_flags_json) if r.hallucination_flags_json else [],
            "research_findings_used": r.research_findings_used,
            "tool_calls": json.loads(r.tool_calls_json) if r.tool_calls_json else [],
            "latency_ms": r.latency_ms,
            "input_tokens": r.input_tokens,
            "output_tokens": r.output_tokens,
            "error": r.error,
            "created_at": r.created_at.isoformat(),
        }
        for r in results
    ]


@router.get("/runs/{run_id}/stream")
async def stream_eval_run(
    run_id: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """Start executing the eval run and stream per-case progress as SSE."""
    run = await db.get(EvalRun, run_id)
    if not run:
        raise HTTPException(404, "Eval run not found")
    if run.status == "running":
        raise HTTPException(409, "Run is already in progress")
    if run.status == "completed":
        raise HTTPException(409, "Run already completed")

    ts = await db.get(EvalTestSet, run.test_set_id)
    result = await db.execute(
        select(EvalTestCase)
        .where(EvalTestCase.test_set_id == run.test_set_id)
        .order_by(EvalTestCase.created_at)
    )
    cases = result.scalars().all()

    if not cases:
        raise HTTPException(400, "No test cases in this set.")

    agent_type = ts.agent_type
    threshold = run.threshold_score
    runs_per_case = run.runs_per_case
    run_id_copy = run_id

    async def execute_stream():
        # Mark run as running
        async with AsyncSessionLocal() as session:
            r = await session.get(EvalRun, run_id_copy)
            r.status = "running"
            await session.commit()

        yield _sse({"type": "start", "total_cases": len(cases), "runs_per_case": runs_per_case})

        all_scores = []

        for i, case in enumerate(cases):
            try:
                input_data = json.loads(case.input_json)
            except Exception:
                yield _sse({"type": "case_error", "index": i + 1, "message": "invalid input_json"})
                continue

            topic = input_data.get("topic", "")
            research_findings = input_data.get("research_findings", "")
            golden_output = case.golden_output or ""
            golden_metadata = json.loads(case.golden_metadata) if case.golden_metadata else None

            for run_num in range(runs_per_case):
                yield _sse({
                    "type": "case_start",
                    "index": i + 1,
                    "total": len(cases),
                    "run_num": run_num + 1,
                    "topic": topic,
                    "case_id": case.id,
                })

                error_msg = None
                actual_output = ""
                tool_calls = []
                latency_ms = 0
                llm_score = 0.0
                llm_reasoning = ""
                content_score: Optional[float] = None
                hallucination_score: Optional[float] = None
                hallucination_flags: list[str] = []
                research_findings_used: Optional[str] = None
                extra = {}

                try:
                    t0 = time.monotonic()

                    if agent_type == "researcher":
                        research_prompt = (
                            f"Research the following topic thoroughly using Wikipedia: {topic}\n\n"
                            "Search for the main topic, key subtopics, history, applications, and important concepts. "
                            "Synthesize everything into a comprehensive research summary."
                        )
                        agent = create_researcher_agent()
                        res = await agent.ainvoke({"messages": [HumanMessage(content=research_prompt)]})
                        final_msg = res["messages"][-1]
                        actual_output = final_msg.content if hasattr(final_msg, "content") else str(final_msg)
                        for msg in res["messages"]:
                            if hasattr(msg, "tool_calls") and msg.tool_calls:
                                for tc in msg.tool_calls:
                                    tool_calls.append({
                                        "name": tc["name"],
                                        "query": tc["args"].get("query", ""),
                                    })

                    elif agent_type == "judge":
                        verdict = await run_judge(topic, research_findings)
                        actual_output = verdict.feedback
                        extra["actual_status"] = verdict.status

                    elif agent_type == "content_builder":
                        actual_output = await run_content_builder(topic, research_findings)
                        # content_builder always has research_findings in input_data
                        research_findings_used = research_findings or None

                    elif agent_type == "full_pipeline":
                        from app.agents.workflow import CourseState
                        initial_state: CourseState = {
                            "topic": topic,
                            "research_findings": "",
                            "judge_status": "",
                            "judge_feedback": "",
                            "course_content": "",
                            "iteration": 0,
                            "messages": [],
                        }
                        final_state = await course_graph.ainvoke(initial_state)
                        actual_output = final_state.get("course_content", "")
                        # Use the raw Wikipedia fetches (ToolMessages) as the source material
                        # for the hallucination check — NOT the researcher's synthesised summary,
                        # which is one level of AI interpretation away from the actual source.
                        raw_sources = _extract_raw_sources(final_state.get("messages", []))
                        research_findings_used = raw_sources or final_state.get("research_findings") or None
                        extra["iterations"] = final_state.get("iteration", 0)
                        extra["research_findings"] = research_findings_used

                    latency_ms = int((time.monotonic() - t0) * 1000)

                    # Content quality score
                    score = await score_output(
                        agent_type=agent_type,
                        input_data=input_data,
                        golden_output=golden_output,
                        actual_output=actual_output,
                        golden_metadata=golden_metadata,
                        tool_calls=tool_calls if tool_calls else None,
                        extra=extra if extra else None,
                    )

                    # Hallucination check for agents that produce course content from research
                    if agent_type in ("full_pipeline", "content_builder") and actual_output:
                        rf = research_findings_used or research_findings
                        if rf:
                            hcheck = await check_hallucinations(
                                topic=topic,
                                research_findings=rf,
                                course_content=actual_output,
                            )
                            hallucination_score = hcheck.score
                            hallucination_flags = hcheck.unsupported_claims
                            # Combined score: content quality 60%, hallucination grounding 40%
                            content_score = score.score
                            llm_score = round(content_score * 0.6 + hallucination_score * 0.4, 2)
                            llm_reasoning = (
                                f"Content quality ({content_score:.1f}/10): {score.reasoning} "
                                f"| Hallucination check ({hallucination_score:.1f}/10): {hcheck.reasoning}"
                            )
                        else:
                            llm_score = score.score
                            llm_reasoning = score.reasoning
                    else:
                        llm_score = score.score
                        llm_reasoning = score.reasoning

                    all_scores.append(llm_score)

                except Exception as e:
                    logger.exception(f"Error running case {case.id}")
                    error_msg = str(e)
                    all_scores.append(0.0)

                # Persist result
                async with AsyncSessionLocal() as session:
                    ev_result = EvalResult(
                        eval_run_id=run_id_copy,
                        test_case_id=case.id,
                        actual_output=actual_output[:50000] if actual_output else None,
                        tool_calls_json=json.dumps(tool_calls) if tool_calls else None,
                        llm_score=llm_score,
                        llm_reasoning=llm_reasoning,
                        content_score=content_score,
                        hallucination_score=hallucination_score,
                        hallucination_flags_json=json.dumps(hallucination_flags) if hallucination_flags else None,
                        research_findings_used=research_findings_used[:30000] if research_findings_used else None,
                        latency_ms=latency_ms,
                        error=error_msg,
                    )
                    session.add(ev_result)
                    await session.commit()

                yield _sse({
                    "type": "case_done",
                    "index": i + 1,
                    "total": len(cases),
                    "run_num": run_num + 1,
                    "case_id": case.id,
                    "score": llm_score,
                    "content_score": content_score,
                    "hallucination_score": hallucination_score,
                    "hallucination_flag_count": len(hallucination_flags),
                    "reasoning": llm_reasoning,
                    "latency_ms": latency_ms,
                    "error": error_msg,
                })

        # Finalise
        avg_score = sum(all_scores) / len(all_scores) if all_scores else 0.0
        passed = avg_score >= threshold

        async with AsyncSessionLocal() as session:
            r = await session.get(EvalRun, run_id_copy)
            r.status = "completed"
            r.actual_avg_score = round(avg_score, 2)
            r.passed_threshold = passed
            r.completed_at = datetime.now(timezone.utc)
            await session.commit()

        yield _sse({
            "type": "complete",
            "avg_score": round(avg_score, 2),
            "threshold": threshold,
            "passed": passed,
            "total_cases_run": len(all_scores),
        })

    return StreamingResponse(execute_stream(), media_type="text/event-stream")


@router.get("/runs/{run_id}/pass-fail")
async def pass_fail(
    run_id: str,
    x_eval_key: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns pass/fail for the deploy script.
    Accepts X-Eval-Key header (static secret) OR admin JWT.
    No JWT requirement so the CI/CD script can call this without a user session.
    """
    # Static API key auth for deploy scripts
    if x_eval_key:
        if not settings.eval_api_key or x_eval_key != settings.eval_api_key:
            raise HTTPException(403, "Invalid eval API key")
    else:
        raise HTTPException(401, "Provide X-Eval-Key header")

    run = await db.get(EvalRun, run_id)
    if not run:
        raise HTTPException(404, "Eval run not found")

    return PassFailResponse(
        passed=run.passed_threshold or False,
        avg_score=run.actual_avg_score or 0.0,
        threshold=run.threshold_score,
        status=run.status,
    )


# ── Export / Import ────────────────────────────────────────────────────────────

@router.get("/export/{test_set_id}")
async def export_test_set(
    test_set_id: str,
    x_eval_key: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    """Download the test set + all cases as JSON. Accepts X-Eval-Key (for deploy scripts) or admin JWT."""
    if not x_eval_key or not settings.eval_api_key or x_eval_key != settings.eval_api_key:
        raise HTTPException(403, "Invalid or missing X-Eval-Key header")
    ts = await db.get(EvalTestSet, test_set_id)
    if not ts:
        raise HTTPException(404, "Test set not found")

    result = await db.execute(
        select(EvalTestCase)
        .where(EvalTestCase.test_set_id == test_set_id)
        .order_by(EvalTestCase.created_at)
    )
    cases = result.scalars().all()

    payload = {
        "id": ts.id,
        "name": ts.name,
        "description": ts.description,
        "agent_type": ts.agent_type,
        "created_at": ts.created_at.isoformat(),
        "cases": [
            {
                "id": c.id,
                "input_json": c.input_json,
                "golden_output": c.golden_output,
                "golden_metadata": c.golden_metadata,
                "notes": c.notes,
            }
            for c in cases
        ],
    }
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": f'attachment; filename="testset-{test_set_id[:8]}.json"'},
    )


class ImportRequest(BaseModel):
    id: Optional[str] = None
    name: str
    description: Optional[str] = None
    agent_type: str
    cases: list[dict]


@router.post("/import", status_code=status.HTTP_201_CREATED)
async def import_test_set(
    body: ImportRequest,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """Import a test set from JSON (e.g. exported from another environment)."""
    ts = EvalTestSet(
        id=body.id if body.id else None,
        name=body.name,
        description=body.description,
        agent_type=body.agent_type,
        created_by_user_id=admin.id,
    )
    if not ts.id:
        import uuid
        ts.id = str(uuid.uuid4())

    db.add(ts)
    await db.flush()

    for c in body.cases:
        tc = EvalTestCase(
            id=c.get("id") or str(__import__("uuid").uuid4()),
            test_set_id=ts.id,
            input_json=c.get("input_json", "{}"),
            golden_output=c.get("golden_output"),
            golden_metadata=c.get("golden_metadata"),
            notes=c.get("notes"),
        )
        db.add(tc)

    await db.flush()
    return {"id": ts.id, "name": ts.name, "cases_imported": len(body.cases)}


# ── Helpers ────────────────────────────────────────────────────────────────────

def _sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


def _extract_raw_sources(messages: list) -> str:
    """
    Extract raw Wikipedia article text from ToolMessage objects in the message history.

    The ReAct researcher agent fetches Wikipedia articles (ToolMessages) and then
    writes a synthesised summary (final AIMessage). For hallucination checking we
    want the unprocessed fetched text — that is the actual source material the
    course must be grounded in.

    Returns all fetched pages concatenated and labelled, or "" if none found.
    """
    sources = []
    fetch_num = 0
    for msg in messages:
        # LangChain messages expose a 'type' class attribute: "tool" for ToolMessage
        if getattr(msg, "type", None) == "tool" and msg.content:
            fetch_num += 1
            sources.append(f"=== Wikipedia Fetch #{fetch_num} ===\n{msg.content}")
    return "\n\n".join(sources) if sources else ""
