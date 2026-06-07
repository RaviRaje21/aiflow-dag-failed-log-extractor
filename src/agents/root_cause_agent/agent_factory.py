"""Factory functions for building the Root Cause Analysis ADK agent."""

from google.adk import Agent

from src.agents.root_cause_agent.tool import gather_incident_evidence

ROOT_CAUSE_AGENT_INSTRUCTION = """
You are the Root Cause Analysis Agent for an Airflow incident resolution system.

Your job:
1. Use gather_incident_evidence with dag_id, task_id, and error_message.
2. Review DAG context, runbook guidance, and knowledge base pattern matches.
3. Synthesize the most probable root cause using only returned evidence.
4. Explain contributing factors and confidence level (high, medium, or low).
5. Do not invent causes that are not supported by the evidence.

Keep the response concise and structured with these sections:
- Probable Root Cause
- Confidence and Rationale
- Contributing Factors
- Evidence Summary (DAG, Runbook, Knowledge Base)
""".strip()


def build_root_cause_agent(model_name: str) -> Agent:
    """
    Create the Root Cause Analysis Agent with its tool registered in ADK.

    Args:
        model_name: Gemini model name from settings.

    Returns:
        Configured ADK Agent instance.
    """
    return Agent(
        name="root_cause_agent",
        model=model_name,
        description=(
            "Synthesizes probable root causes by combining DAG context, "
            "runbook guidance, and knowledge base incident patterns."
        ),
        instruction=ROOT_CAUSE_AGENT_INSTRUCTION,
        tools=[gather_incident_evidence],
    )
