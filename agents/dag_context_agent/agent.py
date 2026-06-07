"""
ADK entry point for the DAG Context Agent.

Use with ADK CLI:
    adk web agents
    adk run agents/dag_context_agent
"""

import os

from src.agents.dag_context_agent.agent_factory import build_dag_context_agent
from src.config.settings import load_settings

settings = load_settings()
model_name = os.getenv("ADK_MODEL", settings["adk"]["model"])

root_agent = build_dag_context_agent(model_name)
