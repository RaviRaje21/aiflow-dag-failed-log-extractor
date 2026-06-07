"""Runner functions for the Resolution Agent."""

import asyncio

from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from src.agents.resolution_agent.agent_factory import build_resolution_agent
from src.agents.resolution_agent.analysis import build_resolution_plan
from src.agents.resolution_agent.tool import gather_resolution_context
from src.agents.resolution_agent.tool import gather_resolution_context_from_handoff
from src.logging_setup import get_logger

logger = get_logger("agents.resolution.runner")


def build_agent_prompt(
    dag_id: str,
    task_id: str,
    error_message: str,
    search_limit: int,
) -> str:
    """Build the user prompt sent to the Resolution Agent."""
    return (
        f"Create a resolution plan for dag_id={dag_id}, task_id={task_id}, "
        f"error_message={error_message}. "
        f"Call gather_resolution_context with search_limit={search_limit} "
        "and provide support-team-ready remediation guidance."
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


async def run_resolution_agent_with_llm_async(
    dag_id: str,
    task_id: str,
    error_message: str,
    settings: dict,
    search_limit: int,
) -> dict:
    """Run the Resolution Agent with Gemini via ADK Runner."""
    model_name = settings["adk"]["model"]
    agent = build_resolution_agent(model_name)
    session_service = InMemorySessionService()
    runner = Runner(
        app_name="resolution_agent",
        agent=agent,
        session_service=session_service,
    )

    session = await session_service.create_session(
        app_name="resolution_agent",
        user_id="local_user",
    )

    prompt = build_agent_prompt(
        dag_id=dag_id,
        task_id=task_id,
        error_message=error_message,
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
        "Resolution Agent LLM run completed. dag_id=%s task_id=%s",
        dag_id,
        task_id,
    )

    return {
        "agent": "resolution_agent",
        "mode": "llm",
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": error_message,
        "model": model_name,
        "analysis_text": final_text,
        "status": "completed",
    }


def run_resolution_agent_with_llm(
    dag_id: str,
    task_id: str,
    error_message: str,
    settings: dict,
    search_limit: int,
) -> dict:
    """Synchronous wrapper for the async ADK LLM runner."""
    return asyncio.run(
        run_resolution_agent_with_llm_async(
            dag_id=dag_id,
            task_id=task_id,
            error_message=error_message,
            settings=settings,
            search_limit=search_limit,
        )
    )


def run_resolution_agent_dry_run(
    dag_id: str,
    task_id: str,
    error_message: str,
    settings: dict,
    search_limit: int,
    use_rag: bool = False,
    use_api: bool = False,
    agent_handoff: dict | None = None,
) -> dict:
    """
    Run Resolution Agent logic without an LLM.

    Steps:
    1. Call gather_resolution_context tool directly
    2. Build deterministic resolution plan from combined context
    """
    context_source = "direct_gather"
    if agent_handoff and agent_handoff.get("root_cause_analysis"):
        resolution_context = gather_resolution_context_from_handoff(agent_handoff)
        context_source = "agent_handoff"
    else:
        resolution_context = gather_resolution_context(
            dag_id=dag_id,
            task_id=task_id,
            error_message=error_message,
            search_limit=search_limit,
            use_rag=use_rag,
            use_api=use_api,
            settings=settings,
        )

    rag_mode = "api"
    evidence = resolution_context.get("evidence", {})
    if evidence.get("rag_retrieval"):
        rag_mode = evidence["rag_retrieval"].get("mode", "dry_run")

    analysis = build_resolution_plan(
        resolution_context=resolution_context,
        mode=rag_mode if use_rag else "dry_run",
    )

    return {
        "agent": "resolution_agent",
        "mode": analysis["mode"],
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": error_message,
        "resolution_context": resolution_context,
        "analysis": analysis,
        "rag_enabled": use_rag,
        "context_source": context_source,
        "communication": {
            "received_handoff": bool(agent_handoff),
            "reused_upstream_outputs": context_source == "agent_handoff",
            "handoff_type": agent_handoff.get("handoff_type", "") if agent_handoff else "",
            "from_agent": agent_handoff.get("from_agent", "") if agent_handoff else "",
        },
        "status": "completed",
    }


def run_resolution_agent(
    dag_id: str,
    task_id: str,
    error_message: str,
    settings: dict,
    use_llm: bool = False,
    search_limit: int = 5,
    use_rag: bool = False,
    use_api: bool = False,
    agent_handoff: dict | None = None,
) -> dict:
    """
    Run Resolution Agent in dry-run or LLM mode.

    Args:
        dag_id: Airflow DAG identifier.
        task_id: Failed task identifier.
        error_message: Error text from the failed Airflow task.
        settings: Application settings.
        use_llm: When True, run ADK agent with Gemini (API key required).
        search_limit: Maximum knowledge base rows per table.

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
        return run_resolution_agent_with_llm(
            dag_id=dag_id,
            task_id=task_id,
            error_message=error_message,
            settings=settings,
            search_limit=search_limit,
        )

    return run_resolution_agent_dry_run(
        dag_id=dag_id,
        task_id=task_id,
        error_message=error_message,
        settings=settings,
        search_limit=search_limit,
        use_rag=use_rag,
        use_api=use_api,
        agent_handoff=agent_handoff,
    )
