"""Factory functions for building the Knowledge Base ADK agent."""

from google.adk import Agent

from src.agents.knowledge_base_agent.tool import search_knowledge
from src.agents.shared.rag_tool import retrieve_similar_context

KNOWLEDGE_BASE_AGENT_INSTRUCTION = """
You are the Knowledge Base Agent for an Airflow incident resolution system.

Your job:
1. Use search_knowledge for structured SQLite incident patterns and fixes.
2. Use retrieve_similar_context for semantic RAG retrieval from runbooks,
   DAG code, and knowledge articles.
3. Combine both sources to identify the most relevant guidance.
4. Highlight severity, category, and top matching document sections.
5. Use only information returned by the tools. Do not invent fixes.

Keep the response concise and structured with these sections:
- SQLite Knowledge Base Findings
- RAG Retrieval Findings
- Combined Guidance Summary
""".strip()


def build_knowledge_base_agent(model_name: str) -> Agent:
    """
    Create the Knowledge Base Agent with its tool registered in ADK.

    Args:
        model_name: Gemini model name from settings.

    Returns:
        Configured ADK Agent instance.
    """
    return Agent(
        name="knowledge_base_agent",
        model=model_name,
        description=(
            "Searches SQLite knowledge base and vector RAG retrieval for "
            "similar incidents, root causes, and proven resolution examples."
        ),
        instruction=KNOWLEDGE_BASE_AGENT_INSTRUCTION,
        tools=[search_knowledge, retrieve_similar_context],
    )
