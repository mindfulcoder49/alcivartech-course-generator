import logging
from typing import Literal

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.core.config import settings

logger = logging.getLogger("agents.judge")

JUDGE_SYSTEM_PROMPT = """You are an expert educational content quality judge. Your role is to evaluate research findings and determine if they are sufficient to create a high-quality educational course.

Evaluate the research based on:
1. **Completeness**: Does it cover the core concepts, history, and applications?
2. **Depth**: Is there enough detail to create meaningful course content?
3. **Accuracy**: Does the information appear accurate and well-sourced?
4. **Structure**: Is the information organized in a way that supports course creation?
5. **Breadth**: Does it cover multiple aspects (theory, practice, examples)?

If you find the research sufficient (status: "pass"), briefly explain what makes it good.
If you find the research insufficient (status: "fail"), provide specific, actionable feedback about:
- What important topics are missing
- What needs more depth or clarification
- What additional searches should be performed

Be constructive — your feedback directly guides the next research iteration."""


class JudgeFeedback(BaseModel):
    status: Literal["pass", "fail"] = Field(
        description="Whether the research passes quality standards"
    )
    feedback: str = Field(
        description="Detailed feedback explaining the verdict and guiding improvements"
    )


def create_judge_agent():
    llm = ChatOpenAI(
        model="gpt-4o",
        openai_api_key=settings.openai_api_key or None,
        temperature=0.1,
    )

    structured_llm = llm.with_structured_output(JudgeFeedback)
    logger.info("Judge agent created with structured output")
    return structured_llm


async def run_judge(topic: str, research_findings: str) -> JudgeFeedback:
    judge = create_judge_agent()

    prompt = f"""Please evaluate the following research findings for creating an educational course on: **{topic}**

## Research Findings:
{research_findings}

Evaluate whether this research is sufficient to create a comprehensive educational course on the topic."""

    logger.info(f"Running judge for topic: {topic}")
    result = await judge.ainvoke(prompt)
    logger.info(f"Judge verdict: {result.status} - {result.feedback[:100]}...")
    return result
