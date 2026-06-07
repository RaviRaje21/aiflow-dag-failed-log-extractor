"""
ADK entry point for the Runbook Agent.

Use with ADK CLI:
    adk web agents
    adk run agents/runbook_agent
"""

import os

from src.agents.runbook_agent.agent_factory import build_runbook_agent
from src.config.settings import load_settings

settings = load_settings()
model_name = os.getenv("ADK_MODEL", settings["adk"]["model"])

root_agent = build_runbook_agent(model_name)
