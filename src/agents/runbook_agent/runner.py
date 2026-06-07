"""Runner functions for the Runbook Agent."""

import asyncio

from google.adk import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from src.agents.runbook_agent.agent_factory import build_runbook_agent
from src.agents.runbook_agent.analysis import build_runbook_analysis
from src.agents.runbook_agent.tool import get_runbook
from src.logging_setup import get_logger

logger = get_logger("agents.runbook.runner")


def build_agent_prompt(dag_id: str, task_id: str) -> str:
    """Build the user prompt sent to the Runbook Agent."""
    if task_id.strip():
        return (
            f"Analyze runbook guidance for dag_id={dag_id} and failed task_id={task_id}. "
            "Call get_runbook and provide support-team-ready operational guidance."
        )

    return (
        f"Analyze runbook guidance for dag_id={dag_id}. "
        "Call get_runbook and provide support-team-ready operational guidance."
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


async def run_runbook_agent_with_llm_async(
    dag_id: str,
    task_id: str,
    settings: dict,
) -> dict:
    """Run the Runbook Agent with Gemini via ADK Runner."""
    model_name = settings["adk"]["model"]
    agent = build_runbook_agent(model_name)
    session_service = InMemorySessionService()
    runner = Runner(
        app_name="runbook_agent",
        agent=agent,
        session_service=session_service,
    )

    session = await session_service.create_session(
        app_name="runbook_agent",
        user_id="local_user",
    )

    prompt = build_agent_prompt(dag_id=dag_id, task_id=task_id)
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
        "Runbook Agent LLM run completed. dag_id=%s task_id=%s",
        dag_id,
        task_id,
    )

    return {
        "agent": "runbook_agent",
        "mode": "llm",
        "dag_id": dag_id,
        "task_id": task_id,
        "model": model_name,
        "analysis_text": final_text,
        "status": "completed",
    }


def run_runbook_agent_with_llm(
    dag_id: str,
    task_id: str,
    settings: dict,
) -> dict:
    """Synchronous wrapper for the async ADK LLM runner."""
    return asyncio.run(
        run_runbook_agent_with_llm_async(
            dag_id=dag_id,
            task_id=task_id,
            settings=settings,
        )
    )


def run_runbook_agent_dry_run(dag_id: str, task_id: str) -> dict:
    """
    Run Runbook Agent logic without an LLM.

    Steps:
    1. Call get_runbook tool directly
    2. Build deterministic analysis from tool output
    """
    tool_result = get_runbook(dag_id=dag_id)
    analysis = build_runbook_analysis(
        runbook_result=tool_result,
        task_id=task_id,
        mode="dry_run",
    )

    return {
        "agent": "runbook_agent",
        "mode": "dry_run",
        "dag_id": dag_id,
        "task_id": task_id,
        "tool_result": tool_result,
        "analysis": analysis,
        "status": "completed",
    }


def run_runbook_agent(
    dag_id: str,
    task_id: str,
    settings: dict,
    use_llm: bool = False,
) -> dict:
    """
    Run Runbook Agent in dry-run or LLM mode.

    Args:
        dag_id: Airflow DAG identifier.
        task_id: Failed task identifier.
        settings: Application settings.
        use_llm: When True, run ADK agent with Gemini (API key required).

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
        return run_runbook_agent_with_llm(
            dag_id=dag_id,
            task_id=task_id,
            settings=settings,
        )

    return run_runbook_agent_dry_run(dag_id=dag_id, task_id=task_id)
