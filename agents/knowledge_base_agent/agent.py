"""
ADK entry point for the Knowledge Base Agent.

Use with ADK CLI:
    adk web agents
    adk run agents/knowledge_base_agent
"""

import os

from src.agents.knowledge_base_agent.agent_factory import build_knowledge_base_agent
from src.config.settings import load_settings

settings = load_settings()
model_name = os.getenv("ADK_MODEL", settings["adk"]["model"])

root_agent = build_knowledge_base_agent(model_name)
