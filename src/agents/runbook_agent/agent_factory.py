"""Factory functions for building the Runbook ADK agent."""

from google.adk import Agent

from src.agents.runbook_agent.tool import get_runbook

RUNBOOK_AGENT_INSTRUCTION = """
You are the Runbook Agent for an Airflow incident resolution system.

Your job:
1. Use the get_runbook tool to load the runbook for the provided dag_id.
2. Explain the DAG business purpose and operational context.
3. If task_id is provided, highlight runbook guidance related to that failed task.
4. Summarize likely failure scenarios, resolution steps, and escalation rules.
5. Use only information returned by the tool. Do not invent steps.

Keep the response concise and structured with these sections:
- Runbook Overview
- Failed Task Guidance (if task_id provided)
- Recommended Resolution Steps
- Escalation and Validation Notes
""".strip()


def build_runbook_agent(model_name: str) -> Agent:
    """
    Create the Runbook Agent with its tool registered in ADK.

    Args:
        model_name: Gemini model name from settings.

    Returns:
        Configured ADK Agent instance.
    """
    return Agent(
        name="runbook_agent",
        model=model_name,
        description=(
            "Retrieves and interprets operational runbooks for failed Airflow DAG incidents."
        ),
        instruction=RUNBOOK_AGENT_INSTRUCTION,
        tools=[get_runbook],
    )
