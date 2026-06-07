"""
ADK entry point for the Resolution Agent.

Use with ADK CLI:
    adk web agents
    adk run agents/resolution_agent
"""

import os

from src.agents.resolution_agent.agent_factory import build_resolution_agent
from src.config.settings import load_settings

settings = load_settings()
model_name = os.getenv("ADK_MODEL", settings["adk"]["model"])

root_agent = build_resolution_agent(model_name)
