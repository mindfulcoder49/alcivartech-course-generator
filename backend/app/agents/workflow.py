import logging
from typing import Annotated, Any

from langchain_core.messages import BaseMessage, HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from app.agents.content_builder import run_content_builder
from app.agents.judge import JudgeFeedback, run_judge
from app.agents.researcher import create_researcher_agent
from app.core.config import settings

logger = logging.getLogger("agents.workflow")


class CourseState(TypedDict):
    topic: str
    research_findings: str
    judge_status: str          # "pass" | "fail" | ""
    judge_feedback: str
    course_content: str
    iteration: int
    messages: Annotated[list[BaseMessage], add_messages]


async def researcher_node(state: CourseState) -> dict[str, Any]:
    topic = state["topic"]
    iteration = state.get("iteration", 0)
    judge_feedback = state.get("judge_feedback", "")

    logger.info(f"Researcher node - iteration {iteration} for topic: {topic}")

    # Build research prompt incorporating judge feedback if available
    if judge_feedback and iteration > 0:
        research_prompt = (
            f"Research the topic: {topic}\n\n"
            f"Previous research was judged insufficient. Feedback:\n{judge_feedback}\n\n"
            f"Please perform thorough research using Wikipedia, specifically addressing the gaps identified above."
        )
    else:
        research_prompt = (
            f"Research the following topic thoroughly using Wikipedia: {topic}\n\n"
            f"Search for the main topic, key subtopics, history, applications, and important concepts. "
            f"Synthesize everything into a comprehensive research summary."
        )

    researcher = create_researcher_agent()
    result = await researcher.ainvoke({"messages": [HumanMessage(content=research_prompt)]})

    # Extract the final message content as research findings
    final_message = result["messages"][-1]
    research_findings = final_message.content if hasattr(final_message, "content") else str(final_message)

    logger.info(f"Research complete: {len(research_findings)} chars for iteration {iteration}")

    return {
        "research_findings": research_findings,
        "iteration": iteration + 1,
        "messages": result["messages"],
    }


async def judge_node(state: CourseState) -> dict[str, Any]:
    topic = state["topic"]
    research_findings = state["research_findings"]
    iteration = state.get("iteration", 1)

    logger.info(f"Judge node - iteration {iteration} for topic: {topic}")

    verdict: JudgeFeedback = await run_judge(topic, research_findings)

    logger.info(f"Judge verdict: {verdict.status}")

    return {
        "judge_status": verdict.status,
        "judge_feedback": verdict.feedback,
        "messages": [
            HumanMessage(
                content=f"[Judge iteration {iteration}] Status: {verdict.status}\nFeedback: {verdict.feedback}"
            )
        ],
    }


async def content_builder_node(state: CourseState) -> dict[str, Any]:
    topic = state["topic"]
    research_findings = state["research_findings"]

    logger.info(f"Content builder node for topic: {topic}")

    course_content = await run_content_builder(topic, research_findings)

    return {
        "course_content": course_content,
        "messages": [HumanMessage(content=f"[Content Builder] Course generated: {len(course_content)} chars")],
    }


def route_after_judge(state: CourseState) -> str:
    judge_status = state.get("judge_status", "fail")
    iteration = state.get("iteration", 0)
    max_iterations = settings.max_research_iterations

    if judge_status == "pass" or iteration >= max_iterations:
        logger.info(f"Routing to content_builder (status={judge_status}, iteration={iteration})")
        return "content_builder"
    else:
        logger.info(f"Routing back to researcher (status={judge_status}, iteration={iteration})")
        return "researcher"


def build_graph() -> StateGraph:
    graph = StateGraph(CourseState)

    graph.add_node("researcher", researcher_node)
    graph.add_node("judge", judge_node)
    graph.add_node("content_builder", content_builder_node)

    graph.add_edge(START, "researcher")
    graph.add_edge("researcher", "judge")
    graph.add_conditional_edges(
        "judge",
        route_after_judge,
        {"researcher": "researcher", "content_builder": "content_builder"},
    )
    graph.add_edge("content_builder", END)

    return graph.compile()


# Compiled graph singleton
course_graph = build_graph()
