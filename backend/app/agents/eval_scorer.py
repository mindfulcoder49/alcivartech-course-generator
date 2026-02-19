"""
LLM-as-judge scorer for evaluation runs.

Uses a cheaper / different model (default: gpt-4o-mini) to avoid self-evaluation bias.
Returns a 0–10 score with brief reasoning.
"""
import logging
from typing import Optional

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.core.config import settings

logger = logging.getLogger("agents.eval_scorer")


class EvalScore(BaseModel):
    score: float = Field(
        ge=0.0, le=10.0, description="Quality score from 0 (worst) to 10 (best)"
    )
    reasoning: str = Field(
        description="2-4 sentence explanation of the score, citing specific strengths or gaps."
    )


class HallucinationCheck(BaseModel):
    score: float = Field(
        ge=0.0, le=10.0,
        description="10 = every claim traceable to research; 0 = many fabricated facts"
    )
    unsupported_claims: list[str] = Field(
        description=(
            "List of specific factual claims in the course (verbatim or paraphrased) "
            "that cannot be verified from or are contradicted by the provided research. "
            "Empty list if everything checks out."
        )
    )
    reasoning: str = Field(
        description="2-3 sentence summary of the hallucination check result."
    )


# ── Per-agent rubrics ──────────────────────────────────────────────────────────

_RESEARCHER_RUBRIC = """You are evaluating an AI researcher agent's output.

**Topic:** {topic}

**Golden (reference) research summary:**
{golden_output}

**Actual research summary produced:**
{actual_output}

**Wikipedia queries used:**
{tool_calls}

Score from 0–10 using this rubric:
- 9–10: Covers all major concepts, historically accurate, ≥3 diverse searches, matches golden depth
- 7–8:  Minor gaps but solid; most key topics present
- 5–6:  Some important topics missing or depth is shallow
- 3–4:  Significant gaps; overly brief or inaccurate
- 0–2:  Off-topic, hallucinated, or near-empty

Weight: topic coverage 40%, factual accuracy 30%, depth 20%, query diversity 10%.
"""

_JUDGE_RUBRIC = """You are evaluating an AI judge agent's output.

**Research topic:** {topic}

**Research summary the judge evaluated:**
{research_findings}

**Expected verdict:** {expected_status}
**Actual verdict:** {actual_status}

**Golden feedback (reference):**
{golden_output}

**Actual feedback produced:**
{actual_output}

Score from 0–10 using this rubric:
- Verdict correctness accounts for 70% of the score.
  - Correct verdict: baseline 7/10
  - Wrong verdict: baseline 3/10
- Feedback quality accounts for 30%:
  - Specific, actionable, cites missing topics: +2–3
  - Generic or vague: +0–1

A wrong verdict can score at most 5.
"""

_CONTENT_BUILDER_RUBRIC = """You are evaluating an AI course content builder's output.

**Topic:** {topic}

**Golden course (reference):**
{golden_output}

**Actual course produced:**
{actual_output}

Score from 0–10 using this rubric:
- Structure (30%): all required sections present (overview, objectives, modules, quiz, glossary)
- Content quality (40%): accurate, educational, engaging, well-written
- Formatting (15%): proper Markdown, headers, lists, code blocks where relevant
- Length (15%): each module ≥ 300 words, overall ≥ 2000 words

9–10: Exceeds golden; all sections rich, excellent clarity
7–8:  Meets standard; minor gaps in length or formatting
5–6:  Several sections shallow or poorly formatted
3–4:  Multiple missing sections or very thin content
0–2:  Off-topic, near-empty, or unformatted
"""

_FULL_PIPELINE_RUBRIC = """You are evaluating the full output of a course creation pipeline.

**Topic:** {topic}

**Golden course (reference):**
{golden_output}

**Actual course produced:**
{actual_output}

**Pipeline stats:** {iterations} research iteration(s) used.

Score from 0–10:
- Base score from content quality (same rubric as content builder)
- Efficiency bonus: 1 iteration = +1.5, 2 iterations = 0, 3 = -0.5
Apply the bonus after computing the base (cap at 10).
"""


def _build_scorer_prompt(
    agent_type: str,
    input_data: dict,
    golden_output: str,
    actual_output: str,
    golden_metadata: Optional[dict],
    tool_calls: Optional[list],
    extra: Optional[dict],
) -> str:
    topic = input_data.get("topic", "")
    research_findings = input_data.get("research_findings", "")

    if agent_type == "researcher":
        tool_calls_str = (
            "\n".join(f"  - {tc.get('query', tc)}" for tc in (tool_calls or []))
            or "(none recorded)"
        )
        return _RESEARCHER_RUBRIC.format(
            topic=topic,
            golden_output=golden_output or "(no golden set)",
            actual_output=actual_output or "(empty)",
            tool_calls=tool_calls_str,
        )

    if agent_type == "judge":
        expected = (golden_metadata or {}).get("expected_status", "unknown")
        actual_status = (extra or {}).get("actual_status", "unknown")
        return _JUDGE_RUBRIC.format(
            topic=topic,
            research_findings=research_findings,
            expected_status=expected,
            actual_status=actual_status,
            golden_output=golden_output or "(no golden set)",
            actual_output=actual_output or "(empty)",
        )

    if agent_type == "content_builder":
        return _CONTENT_BUILDER_RUBRIC.format(
            topic=topic,
            golden_output=golden_output or "(no golden set)",
            actual_output=actual_output or "(empty)",
        )

    # full_pipeline
    iterations = (extra or {}).get("iterations", 1)
    return _FULL_PIPELINE_RUBRIC.format(
        topic=topic,
        golden_output=golden_output or "(no golden set)",
        actual_output=actual_output or "(empty)",
        iterations=iterations,
    )


_HALLUCINATION_RUBRIC = """You are checking whether an AI-generated course contains facts that are NOT supported by the research the AI gathered.

IMPORTANT: You are NOT evaluating whether the course is factually correct in the real world. You are checking whether each specific claim in the course can be traced back to the provided research summary. A claim that goes beyond the research is a hallucination for our purposes, even if it happens to be true in reality.

**Topic:** {topic}

**Raw Wikipedia articles fetched during research (the ONLY factual source the AI had access to):**
---
{research_findings}
---

**Course content to check:**
---
{course_content}
---

Your instructions:
1. Go through the course section by section.
2. Identify specific factual claims, statistics, dates, proper names, technical assertions, or cause-effect statements.
3. For each claim, determine: is it explicitly stated or clearly and directly inferable from the research above?
4. If a claim is NOT in the research, add it to unsupported_claims verbatim or as a concise paraphrase.

Scoring (10 = fully grounded, 0 = largely fabricated):
- 10:  Every verifiable claim appears in the research.
- 8–9: 1–3 minor claims unverifiable but plausibly common knowledge (e.g. "water boils at 100°C").
- 6–7: Several specific claims (statistics, dates, named people, technical specs) not found in research.
- 4–5: Many claims clearly exceed or contradict the research scope.
- 0–3: Course is largely fabricated — most specific facts absent from the provided research.

Be strict: if a specific year, statistic, person's name, or technical detail appears in the course but not in the research, flag it."""


async def check_hallucinations(
    topic: str,
    research_findings: str,
    course_content: str,
) -> HallucinationCheck:
    """
    Check whether a generated course introduces facts not supported by the research.
    Uses the eval judge model (default: gpt-4o-mini) to avoid self-grading.
    Returns a HallucinationCheck with a 0-10 score and a list of flagged claims.
    """
    llm = ChatOpenAI(
        model=settings.eval_judge_model,
        openai_api_key=settings.openai_api_key or None,
        temperature=0.0,
    )
    structured = llm.with_structured_output(HallucinationCheck)

    prompt = _HALLUCINATION_RUBRIC.format(
        topic=topic,
        research_findings=research_findings or "(no research provided)",
        course_content=course_content or "(no course content)",
    )

    logger.info(f"Hallucination check for topic={topic[:50]!r}")
    result: HallucinationCheck = await structured.ainvoke(prompt)
    logger.info(
        f"Hallucination score: {result.score:.1f}/10, "
        f"{len(result.unsupported_claims)} unsupported claim(s)"
    )
    return result


async def score_output(
    agent_type: str,
    input_data: dict,
    golden_output: str,
    actual_output: str,
    golden_metadata: Optional[dict] = None,
    tool_calls: Optional[list] = None,
    extra: Optional[dict] = None,
) -> EvalScore:
    """Score an agent output against a golden answer. Returns EvalScore(score, reasoning)."""
    llm = ChatOpenAI(
        model=settings.eval_judge_model,
        openai_api_key=settings.openai_api_key or None,
        temperature=0.0,  # deterministic scoring
    )
    structured = llm.with_structured_output(EvalScore)

    prompt = _build_scorer_prompt(
        agent_type, input_data, golden_output, actual_output,
        golden_metadata, tool_calls, extra
    )

    logger.info(
        f"Scoring {agent_type} output with {settings.eval_judge_model} "
        f"(topic={input_data.get('topic', '')[:50]})"
    )
    result: EvalScore = await structured.ainvoke(prompt)
    logger.info(f"Score: {result.score:.1f}/10 — {result.reasoning[:80]}...")
    return result
