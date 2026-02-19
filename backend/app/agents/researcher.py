import logging
from langchain_openai import ChatOpenAI
from langchain_community.tools import WikipediaQueryRun
from langchain_community.utilities import WikipediaAPIWrapper
from langgraph.prebuilt import create_react_agent

from app.core.config import settings

logger = logging.getLogger("agents.researcher")

RESEARCHER_SYSTEM_PROMPT = """You are an expert educational researcher. Your job is to research topics thoroughly using Wikipedia to gather accurate, comprehensive information that will be used to build an educational course.

When given a topic:
1. Search Wikipedia for the main topic
2. Search for key subtopics, related concepts, and foundational knowledge
3. Gather information about history, applications, and current state of the field
4. If you have judge feedback from a previous iteration, use it to fill gaps and improve your research

Always perform at least 3 Wikipedia searches to ensure comprehensive coverage.
Synthesize all findings into a well-organized research summary that covers:
- Core concepts and definitions
- Historical background
- Key components or subtopics
- Practical applications
- Important figures or milestones

If you received feedback indicating what was missing, specifically address those gaps in this research iteration."""


def create_researcher_agent():
    llm = ChatOpenAI(
        model="gpt-4o",
        openai_api_key=settings.openai_api_key or None,
        temperature=0.3,
    )

    wikipedia_tool = WikipediaQueryRun(
        api_wrapper=WikipediaAPIWrapper(top_k_results=3, doc_content_chars_max=4000)
    )

    agent = create_react_agent(
        model=llm,
        tools=[wikipedia_tool],
        prompt=RESEARCHER_SYSTEM_PROMPT,
    )

    logger.info("Researcher agent created with Wikipedia tool")
    return agent
