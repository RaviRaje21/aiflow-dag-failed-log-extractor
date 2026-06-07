"""Factory functions for building the Resolution ADK agent."""

from google.adk import Agent

from src.agents.resolution_agent.tool import gather_resolution_context

RESOLUTION_AGENT_INSTRUCTION = """
You are the Resolution Agent for an Airflow incident resolution system.

Your job:
1. Use gather_resolution_context with dag_id, task_id, and error_message.
2. Review the probable root cause and supporting evidence.
3. Produce concrete, ordered resolution steps for the support team.
4. Include validation steps, escalation guidance, and rerun instructions.
5. Use only information returned by the tool. Do not invent fixes.

Keep the response concise and structured with these sections:
- Incident Summary
- Probable Root Cause
- Recommended Resolution Steps
- Validation Checklist
- Escalation and Rerun Guidance
""".strip()


def build_resolution_agent(model_name: str) -> Agent:
    """
    Create the Resolution Agent with its tool registered in ADK.

    Args:
        model_name: Gemini model name from settings.

    Returns:
        Configured ADK Agent instance.
    """
    return Agent(
        name="resolution_agent",
        model=model_name,
        description=(
            "Generates support-team-ready resolution plans from root cause "
            "analysis, runbook guidance, and knowledge base examples."
        ),
        instruction=RESOLUTION_AGENT_INSTRUCTION,
        tools=[gather_resolution_context],
    )
