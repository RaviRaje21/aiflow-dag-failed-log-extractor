"""Runner functions for the Root Cause Analysis Agent."""

import asyncio

from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from src.agents.root_cause_agent.agent_factory import build_root_cause_agent
from src.agents.root_cause_agent.analysis import build_root_cause_analysis
from src.agents.shared.agent_handoff import handoff_evidence_is_complete
from src.agents.root_cause_agent.tool import gather_incident_evidence_from_handoff
from src.agents.root_cause_agent.tool import gather_incident_evidence_with_rag
from src.logging_setup import get_logger

logger = get_logger("agents.root_cause.runner")


def build_agent_prompt(
    dag_id: str,
    task_id: str,
    error_message: str,
    search_limit: int,
) -> str:
    """Build the user prompt sent to the Root Cause Analysis Agent."""
    return (
        f"Perform root cause analysis for dag_id={dag_id}, "
        f"task_id={task_id}, error_message={error_message}. "
        f"Call gather_incident_evidence with search_limit={search_limit} "
        "and provide a support-team-ready root cause assessment."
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


async def run_root_cause_agent_with_llm_async(
    dag_id: str,
    task_id: str,
    error_message: str,
    settings: dict,
    search_limit: int,
) -> dict:
    """Run the Root Cause Analysis Agent with Gemini via ADK Runner."""
    model_name = settings["adk"]["model"]
    agent = build_root_cause_agent(model_name)
    session_service = InMemorySessionService()
    runner = Runner(
        app_name="root_cause_agent",
        agent=agent,
        session_service=session_service,
    )

    session = await session_service.create_session(
        app_name="root_cause_agent",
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
        "Root Cause Agent LLM run completed. dag_id=%s task_id=%s",
        dag_id,
        task_id,
    )

    return {
        "agent": "root_cause_agent",
        "mode": "llm",
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": error_message,
        "model": model_name,
        "analysis_text": final_text,
        "status": "completed",
    }


def run_root_cause_agent_with_llm(
    dag_id: str,
    task_id: str,
    error_message: str,
    settings: dict,
    search_limit: int,
) -> dict:
    """Synchronous wrapper for the async ADK LLM runner."""
    return asyncio.run(
        run_root_cause_agent_with_llm_async(
            dag_id=dag_id,
            task_id=task_id,
            error_message=error_message,
            settings=settings,
            search_limit=search_limit,
        )
    )


def run_root_cause_agent_dry_run(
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
    Run Root Cause Analysis Agent logic without an LLM.

    Steps:
    1. Call gather_incident_evidence tool directly
    2. Build deterministic root cause synthesis from combined evidence
    """
    evidence_source = "direct_gather"
    if agent_handoff and handoff_evidence_is_complete(agent_handoff):
        evidence = gather_incident_evidence_from_handoff(agent_handoff)
        evidence_source = "agent_handoff"
    else:
        evidence = gather_incident_evidence_with_rag(
            settings=settings,
            dag_id=dag_id,
            task_id=task_id,
            error_message=error_message,
            search_limit=search_limit,
            use_rag=use_rag,
            use_api=use_api,
        )

    analysis = build_root_cause_analysis(
        evidence=evidence,
        mode="api" if use_rag and evidence.get("rag_retrieval", {}).get("mode") == "api" else "dry_run",
    )

    return {
        "agent": "root_cause_agent",
        "mode": analysis["mode"],
        "dag_id": dag_id,
        "task_id": task_id,
        "error_message": error_message,
        "evidence": evidence,
        "analysis": analysis,
        "rag_enabled": use_rag,
        "evidence_source": evidence_source,
        "communication": {
            "received_handoff": bool(agent_handoff),
            "reused_upstream_outputs": evidence_source == "agent_handoff",
            "handoff_type": agent_handoff.get("handoff_type", "") if agent_handoff else "",
            "from_steps": agent_handoff.get("from_steps", []) if agent_handoff else [],
        },
        "status": "completed",
    }


def run_root_cause_agent(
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
    Run Root Cause Analysis Agent in dry-run or LLM mode.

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
        return run_root_cause_agent_with_llm(
            dag_id=dag_id,
            task_id=task_id,
            error_message=error_message,
            settings=settings,
            search_limit=search_limit,
        )

    return run_root_cause_agent_dry_run(
        dag_id=dag_id,
        task_id=task_id,
        error_message=error_message,
        settings=settings,
        search_limit=search_limit,
        use_rag=use_rag,
        use_api=use_api,
        agent_handoff=agent_handoff,
    )
