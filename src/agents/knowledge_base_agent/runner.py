"""Runner functions for the Knowledge Base Agent."""

import asyncio

from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from src.agents.knowledge_base_agent.agent_factory import build_knowledge_base_agent
from src.agents.knowledge_base_agent.analysis import build_knowledge_base_analysis
from src.agents.knowledge_base_agent.analysis import build_knowledge_search_query
from src.agents.knowledge_base_agent.rag_analysis import build_hybrid_knowledge_analysis
from src.agents.knowledge_base_agent.tool import search_knowledge
from src.logging_setup import get_logger
from src.rag.retrieval.helpers import should_use_api_embeddings_for_rag
from src.rag.retrieval.pipeline import retrieve_context

logger = get_logger("agents.knowledge_base.runner")


def build_agent_prompt(
    error_message: str,
    dag_id: str,
    task_id: str,
    search_limit: int,
) -> str:
    """Build the user prompt sent to the Knowledge Base Agent."""
    context_parts = []
    if dag_id.strip():
        context_parts.append(f"dag_id={dag_id}")
    if task_id.strip():
        context_parts.append(f"task_id={task_id}")

    context_text = ""
    if context_parts:
        context_text = f" Incident context: {', '.join(context_parts)}."

    return (
        f"Search the knowledge base for incidents similar to this error: "
        f"{error_message}.{context_text} "
        f"Call search_knowledge and retrieve_similar_context with limit={search_limit}. "
        "Provide support-team-ready guidance from both sources."
    )


def extract_text_from_event(event) -> str:
    """Extract plain text from an ADK event if present."""
    if event.content is None or event.content.parts is None:
        return ""

    text_parts = []
    for part in event.content.parts:
        if part.text:
            text_parts.append(part.text)

    return "\n".join(text_parts).strip()


async def run_knowledge_base_agent_with_llm_async(
    error_message: str,
    dag_id: str,
    task_id: str,
    settings: dict,
    search_limit: int,
) -> dict:
    """Run the Knowledge Base Agent with Gemini via ADK Runner."""
    model_name = settings["adk"]["model"]
    agent = build_knowledge_base_agent(model_name)
    session_service = InMemorySessionService()
    runner = Runner(
        app_name="knowledge_base_agent",
        agent=agent,
        session_service=session_service,
    )

    session = await session_service.create_session(
        app_name="knowledge_base_agent",
        user_id="local_user",
    )

    prompt = build_agent_prompt(
        error_message=error_message,
        dag_id=dag_id,
        task_id=task_id,
        search_limit=search_limit,
    )
    user_message = types.Content(
        role="user",
        parts=[types.Part.from_text(text=prompt)],
    )

    final_text = ""
    async for event in runner.run_async(
        user_id=session.user_id,
        session_id=session.id,
        new_message=user_message,
    ):
        event_text = extract_text_from_event(event)
        if event_text:
            final_text = event_text

    logger.info(
        "Knowledge Base Agent LLM run completed. dag_id=%s task_id=%s",
        dag_id,
        task_id,
    )

    return {
        "agent": "knowledge_base_agent",
        "mode": "llm",
        "error_message": error_message,
        "dag_id": dag_id,
        "task_id": task_id,
        "model": model_name,
        "analysis_text": final_text,
        "status": "completed",
    }


def run_knowledge_base_agent_with_llm(
    error_message: str,
    dag_id: str,
    task_id: str,
    settings: dict,
    search_limit: int,
) -> dict:
    """Synchronous wrapper for the async ADK LLM runner."""
    return asyncio.run(
        run_knowledge_base_agent_with_llm_async(
            error_message=error_message,
            dag_id=dag_id,
            task_id=task_id,
            settings=settings,
            search_limit=search_limit,
        )
    )


def run_rag_retrieval_for_agent(
    settings: dict,
    error_message: str,
    dag_id: str,
    task_id: str,
    search_limit: int,
    use_api: bool,
) -> dict:
    """Run vector retrieval for an agent when RAG is enabled."""
    return retrieve_context(
        settings=settings,
        error_message=error_message,
        dag_id=dag_id,
        task_id=task_id,
        limit=search_limit,
        use_api=should_use_api_embeddings_for_rag(settings, use_api),
    )


def run_knowledge_base_agent_dry_run(
    error_message: str,
    dag_id: str,
    task_id: str,
    settings: dict,
    search_limit: int,
    use_rag: bool = False,
    use_api: bool = False,
) -> dict:
    """
    Run Knowledge Base Agent logic without an LLM.

    Steps:
    1. Build search query from error message and incident context
    2. Call search_knowledge tool directly
    3. Build deterministic analysis from tool output
    """
    search_query = build_knowledge_search_query(
        error_message=error_message,
        dag_id=dag_id,
        task_id=task_id,
    )
    tool_result = search_knowledge(
        query_text=search_query,
        limit=search_limit,
    )

    # If we matched a pattern but no resolution example, search by pattern name.
    incident_patterns = tool_result.get("incident_patterns", [])
    resolution_examples = tool_result.get("resolution_examples", [])
    if incident_patterns and not resolution_examples:
        pattern_name = incident_patterns[0]["pattern_name"]
        follow_up_result = search_knowledge(
            query_text=pattern_name,
            limit=search_limit,
        )
        tool_result["resolution_examples"] = follow_up_result.get(
            "resolution_examples", []
        )
        tool_result["knowledge_articles"] = (
            tool_result.get("knowledge_articles", [])
            + follow_up_result.get("knowledge_articles", [])
        )
        tool_result["total_matches"] = (
            len(tool_result.get("knowledge_articles", []))
            + len(tool_result.get("incident_patterns", []))
            + len(tool_result.get("resolution_examples", []))
        )
        tool_result["follow_up_query"] = pattern_name

    sqlite_analysis = build_knowledge_base_analysis(
        search_result=tool_result,
        error_message=error_message,
        dag_id=dag_id,
        task_id=task_id,
        mode="dry_run",
    )

    rag_result = None
    if use_rag:
        rag_result = run_rag_retrieval_for_agent(
            settings=settings,
            error_message=error_message,
            dag_id=dag_id,
            task_id=task_id,
            search_limit=search_limit,
            use_api=use_api,
        )

    analysis = build_hybrid_knowledge_analysis(
        sqlite_analysis=sqlite_analysis,
        rag_result=rag_result,
        mode="api" if use_rag and should_use_api_embeddings_for_rag(settings, use_api) else "dry_run",
    )

    return {
        "agent": "knowledge_base_agent",
        "mode": analysis["mode"],
        "error_message": error_message,
        "dag_id": dag_id,
        "task_id": task_id,
        "search_query": search_query,
        "tool_result": tool_result,
        "rag_result": rag_result,
        "analysis": analysis,
        "rag_enabled": use_rag,
        "status": "completed",
    }


def run_knowledge_base_agent(
    error_message: str,
    dag_id: str,
    task_id: str,
    settings: dict,
    use_llm: bool = False,
    search_limit: int = 5,
    use_rag: bool = False,
    use_api: bool = False,
) -> dict:
    """
    Run Knowledge Base Agent in dry-run or LLM mode.

    Args:
        error_message: Error text from the failed Airflow task.
        dag_id: Airflow DAG identifier (optional context).
        task_id: Failed task identifier (optional context).
        settings: Application settings.
        use_llm: When True, run ADK agent with Gemini (API key required).
        search_limit: Maximum rows per knowledge base table.

    Returns:
        Agent result dictionary.
    """
    if use_llm:
        if not settings["adk"]["auth_ready"]:
            raise ValueError(
                "LLM mode requires Google auth. "
                "Set GOOGLE_API_KEY or configure Vertex AI with "
                "GOOGLE_APPLICATION_CREDENTIALS."
            )
        return run_knowledge_base_agent_with_llm(
            error_message=error_message,
            dag_id=dag_id,
            task_id=task_id,
            settings=settings,
            search_limit=search_limit,
        )

    return run_knowledge_base_agent_dry_run(
        error_message=error_message,
        dag_id=dag_id,
        task_id=task_id,
        settings=settings,
        search_limit=search_limit,
        use_rag=use_rag,
        use_api=use_api,
    )
