"""
Generates N unique evaluation test cases in a single LLM call.

For researcher / full_pipeline:  generates diverse topic strings.
For judge / content_builder:      generates topic + synthetic research_findings pairs.
"""
import logging
from typing import Optional

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.core.config import settings

logger = logging.getLogger("agents.eval_test_creator")


class GeneratedTestCase(BaseModel):
    topic: str = Field(description="The course topic to research / evaluate")
    research_findings: Optional[str] = Field(
        default=None,
        description=(
            "A realistic 400-600 word research summary for this topic. "
            "Required for judge and content_builder agent types."
        ),
    )
    notes: str = Field(
        description="One sentence describing what edge case or scenario this test case targets."
    )


class TestCaseList(BaseModel):
    cases: list[GeneratedTestCase]


_RESEARCHER_PROMPT = """You are generating evaluation test cases for an AI researcher agent.
The researcher takes a topic and uses Wikipedia to produce a research summary.

Generate {n} unique, diverse test topics. Cover a range of:
- Popular / well-documented topics (should be easy)
- Niche or technical topics (moderate difficulty)
- Interdisciplinary topics (harder)
- Very recent concepts (stress test)

Return exactly {n} test cases. Each needs only a topic and a one-sentence notes field.
Do NOT populate research_findings — leave it null.
"""

_JUDGE_PROMPT = """You are generating evaluation test cases for an AI research judge agent.
The judge receives a topic + research summary and must decide pass/fail.

Generate {n} unique test cases. Include a mix of:
- High-quality research summaries that clearly deserve "pass"
- Weak summaries missing key concepts that clearly deserve "fail"
- Borderline cases that test nuanced judgment

For each case:
- Write a realistic 400-600 word research_findings summary
- Set notes to indicate the expected verdict ("should pass — comprehensive", "should fail — missing X", etc.)
"""

_CONTENT_BUILDER_PROMPT = """You are generating evaluation test cases for an AI course content builder.
The builder receives a topic + research summary and produces full course markdown.

Generate {n} unique test cases covering diverse subjects. For each:
- Write a realistic 400-600 word research_findings summary with good coverage
- notes should describe what aspect of course quality this case targets
  (e.g. "tests technical depth", "tests inclusion of practical examples")
"""

_FULL_PIPELINE_PROMPT = """You are generating evaluation test cases for a full AI course creation pipeline
(researcher → judge loop → content builder).

Generate {n} unique, diverse course topics that would make interesting courses.
Cover a range of domains: science, history, technology, arts, social sciences.
Do NOT populate research_findings — leave it null."""


def _get_prompt(agent_type: str, n: int) -> str:
    prompts = {
        "researcher": _RESEARCHER_PROMPT,
        "judge": _JUDGE_PROMPT,
        "content_builder": _CONTENT_BUILDER_PROMPT,
        "full_pipeline": _FULL_PIPELINE_PROMPT,
    }
    return prompts[agent_type].format(n=n)


async def generate_test_cases(agent_type: str, n: int) -> list[GeneratedTestCase]:
    """Generate n test cases for the given agent_type in one LLM call."""
    if agent_type not in ("researcher", "judge", "content_builder", "full_pipeline"):
        raise ValueError(f"Unknown agent_type: {agent_type}")

    llm = ChatOpenAI(
        model="gpt-4o",
        openai_api_key=settings.openai_api_key or None,
        temperature=0.9,  # high diversity
    )
    structured = llm.with_structured_output(TestCaseList)

    prompt = _get_prompt(agent_type, n)
    logger.info(f"Generating {n} test cases for agent_type={agent_type}")
    result: TestCaseList = await structured.ainvoke(prompt)
    logger.info(f"Generated {len(result.cases)} test cases")
    return result.cases
