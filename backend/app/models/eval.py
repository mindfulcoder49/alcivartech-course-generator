import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class EvalTestSet(Base):
    __tablename__ = "eval_test_sets"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # "researcher" | "judge" | "content_builder" | "full_pipeline"
    agent_type: Mapped[str] = mapped_column(String(50), nullable=False)
    created_by_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id"), nullable=False
    )
    # True for the single test set used as the deploy gate
    is_gate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    cases = relationship(
        "EvalTestCase", back_populates="test_set", cascade="all, delete-orphan"
    )
    runs = relationship(
        "EvalRun", back_populates="test_set", cascade="all, delete-orphan"
    )
    created_by = relationship("User")


class EvalTestCase(Base):
    __tablename__ = "eval_test_cases"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    test_set_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("eval_test_sets.id"), nullable=False
    )
    # JSON: { "topic": "...", "research_findings": "..." (optional) }
    input_json: Mapped[str] = mapped_column(Text, nullable=False)
    # Expected freeform output (research summary, course markdown, etc.)
    golden_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # JSON: { "expected_status": "pass"|"fail" } for judge tests
    golden_metadata: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Admin-editable label or annotation
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    test_set = relationship("EvalTestSet", back_populates="cases")
    results = relationship(
        "EvalResult", back_populates="test_case", cascade="all, delete-orphan"
    )


class EvalRun(Base):
    __tablename__ = "eval_runs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    test_set_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("eval_test_sets.id"), nullable=False
    )
    # "pending" | "running" | "completed" | "failed"
    status: Mapped[str] = mapped_column(String(20), default="pending")
    threshold_score: Mapped[float] = mapped_column(Float, default=7.0)
    runs_per_case: Mapped[int] = mapped_column(Integer, default=1)
    actual_avg_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    passed_threshold: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    # "manual" | "deploy_script"
    triggered_by: Mapped[str] = mapped_column(String(50), default="manual")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    test_set = relationship("EvalTestSet", back_populates="runs")
    results = relationship(
        "EvalResult", back_populates="eval_run", cascade="all, delete-orphan"
    )


class EvalResult(Base):
    __tablename__ = "eval_results"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    eval_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("eval_runs.id"), nullable=False
    )
    test_case_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("eval_test_cases.id"), nullable=False
    )
    actual_output: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # JSON list: [{ "name": "wikipedia", "query": "..." }, ...]
    tool_calls_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Combined (weighted) score used for gate decisions
    llm_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    llm_reasoning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Raw content quality score (pre-weighting); populated for full_pipeline + content_builder
    content_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # Hallucination sub-score: 10 = all claims traceable to research, 0 = many fabricated facts
    hallucination_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    # JSON list of strings — specific course claims not supported by the research gathered
    hallucination_flags_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # The actual research text the pipeline used (stored for human review in the UI)
    research_findings_used: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    eval_run = relationship("EvalRun", back_populates="results")
    test_case = relationship("EvalTestCase", back_populates="results")
