import logging

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage

from app.core.config import settings

logger = logging.getLogger("agents.content_builder")

CONTENT_BUILDER_SYSTEM_PROMPT = """You are an expert educational course designer. Your job is to transform research findings into a well-structured, engaging educational course in Markdown format.

Create a comprehensive course that includes:

## Course Structure Requirements:
1. **Course Title** - Clear, descriptive title
2. **Course Overview** - What students will learn and why it matters (2-3 paragraphs)
3. **Learning Objectives** - 5-7 specific, measurable objectives
4. **Prerequisites** - What background knowledge is helpful
5. **Module 1: Foundations** - Core concepts with explanations
6. **Module 2: Core Topics** - Main subject matter, well organized
7. **Module 3: Advanced Concepts** - Deeper dive into complex topics
8. **Module 4: Practical Applications** - Real-world use cases and examples
9. **Module 5: Summary and Next Steps** - Review and further learning resources
10. **Quiz Questions** - 10 questions to test understanding (with answers)
11. **Glossary** - Key terms defined
12. **Further Reading** - Recommended resources

## Formatting Requirements:
- Use proper Markdown with headers (##, ###), bullet points, numbered lists
- Include code examples where relevant
- Use bold and italics for emphasis on key terms
- Create clear section breaks
- Write in an engaging, educational tone appropriate for adult learners
- Each module should have 400-600 words of substantive content

The course should be self-contained and comprehensive enough that a student with basic background knowledge could work through it independently."""


async def run_content_builder(topic: str, research_findings: str) -> str:
    llm = ChatOpenAI(
        model="gpt-4o",
        openai_api_key=settings.openai_api_key or None,
        temperature=0.5,
        max_tokens=8000,
    )

    messages = [
        SystemMessage(content=CONTENT_BUILDER_SYSTEM_PROMPT),
        HumanMessage(
            content=f"""Please create a comprehensive educational course on: **{topic}**

Using the following research findings as your source material:

{research_findings}

Create a well-structured, detailed course in Markdown format following the structure outlined in your instructions."""
        ),
    ]

    logger.info(f"Building course content for topic: {topic}")
    response = await llm.ainvoke(messages)
    content = response.content
    logger.info(f"Course content built: {len(content)} characters")
    return content
