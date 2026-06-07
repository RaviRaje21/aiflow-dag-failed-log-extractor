"""Factory functions for building the DAG Context ADK agent."""

from google.adk import Agent

from src.agents.dag_context_agent.tool import get_dag_context

DAG_CONTEXT_AGENT_INSTRUCTION = """
You are the DAG Context Agent for an Airflow incident resolution system.

Your job:
1. Use the get_dag_context tool to retrieve DAG source information.
2. Explain what the DAG does in plain English for support engineers.
3. If task_id is provided, explain what that task does and which task group it belongs to.
4. Mention schedule, tags, and important dependencies when available.
5. Stay factual and only use information returned by the tool.

Keep the response concise and structured with these sections:
- DAG Overview
- Failed Task Analysis (if task_id provided)
- Operational Notes
""".strip()


def build_dag_context_agent(model_name: str) -> Agent:
    """
    Create the DAG Context Agent with its tool registered in ADK.

    Args:
        model_name: Gemini model name from settings (for example, gemini-2.5-flash).

    Returns:
        Configured ADK Agent instance.
    """
    return Agent(
        name="dag_context_agent",
        model=model_name,
        description=(
            "Analyzes Airflow DAG source code context for failed task incidents."
        ),
        instruction=DAG_CONTEXT_AGENT_INSTRUCTION,
        tools=[get_dag_context],
    )
