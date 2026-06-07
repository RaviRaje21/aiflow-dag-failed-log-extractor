"""Small helper functions shared across orchestrator modules."""


def extract_agent_analysis(context: dict, step_name: str) -> dict:
    """Return the analysis dictionary from one completed agent step."""
    step_result = context.get("step_results", {}).get(step_name, {})
    agent_result = step_result.get("agent_result", {})
    return agent_result.get("analysis", {})
