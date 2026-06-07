"""
ADK entry point for the Root Cause Analysis Agent.

Use with ADK CLI:
    adk web agents
    adk run agents/root_cause_agent
"""

import os

from src.agents.root_cause_agent.agent_factory import build_root_cause_agent
from src.config.settings import load_settings

settings = load_settings()
model_name = os.getenv("ADK_MODEL", settings["adk"]["model"])

root_agent = build_root_cause_agent(model_name)
