"""Factory for creating and configuring Pydantic-AI agents."""

import os
from typing import Any

from pydantic_ai import Agent, RunContext
from pydantic_ai.models.openai import OpenAIModel

from ..utils import MCPClientManager, get_logger, settings

logger = get_logger(__name__)

BRAVE_WEB_SEARCH_LIMIT = int(os.getenv("BRAVE_WEB_SEARCH_LIMIT", "20"))


class AgentFactory:
    """A factory for creating pre-configured Pydantic-AI agents."""

    def __init__(self, mcp_manager: MCPClientManager):
        self.mcp_manager = mcp_manager
        # Prioritize the new LLM_API_KEY, fall back to OPENAI_API_KEY
        api_key = settings.llm_api_key or settings.openai_api_key
        if api_key:
            os.environ["OPENAI_API_KEY"] = api_key
        # If a custom base URL is provided (e.g., local OpenAI-compatible server), set it
        if settings.llm_api_base_url:
            os.environ["OPENAI_BASE_URL"] = settings.llm_api_base_url

    def create_agent(self, system_prompt: str) -> Agent:
        """Creates a new Pydantic-AI Agent with all tools registered."""
        logger.info(
            f"Creating agent with LLM provider: {settings.llm_provider}",
            model=settings.llm_model_name,
            base_url=settings.llm_api_base_url,
        )

        # Construct the OpenAI model using environment variables for API key and base URL
        llm = OpenAIModel(settings.llm_model_name)

        agent = Agent(
            model=llm,
            system_prompt=system_prompt,
        )
        self._register_tools(agent)
        return agent

    def _register_tools(self, agent: Agent) -> None:
        """Registers all available MCP tools with the given agent."""

        @agent.tool
        async def search_brave(ctx: RunContext[Any], query: str, freshness: str = "pm"):
            """Search using Brave Search MCP server."""
            client = self.mcp_manager.get_client("brave_search")
            if not client:
                return {"error": "Brave Search MCP client not available"}
            try:
                response = await client.call_tool(
                    "brave_web_search",
                    {"query": query, "freshness": freshness, "count": BRAVE_WEB_SEARCH_LIMIT},
                )
                # Unwrap {"result": ...} payloads if present
                if isinstance(response, dict) and "result" in response:
                    return response["result"]
                return response
            except Exception as e:
                logger.error(f"Brave search failed: {e}")
                return {"error": "mcp_connection_failed", "details": str(e)}

        @agent.tool
        async def get_hacker_news_stories(
            ctx: RunContext[Any], story_type: str = "top", limit: int = 10
        ):
            """Get stories from Hacker News MCP server."""
            client = self.mcp_manager.get_client("hacker_news")
            if not client:
                return {"error": "Hacker News MCP client not available"}
            try:
                type_map = {"top": "topstories", "new": "newstories", "best": "beststories"}
                hn_story_type = type_map.get(story_type.lower(), story_type)
                response = await client.call_tool(
                    "get_stories", {"story_type": hn_story_type, "limit": limit}
                )
                if isinstance(response, dict) and "result" in response:
                    return response["result"]
                return response
            except Exception as e:
                logger.error(f"Hacker News fetch failed: {e}")
                return {"error": "mcp_connection_failed", "details": str(e)}

        @agent.tool
        async def search_github_repos(
            ctx: RunContext[Any], query: str, sort: str = "stars", limit: int = 10
        ):
            """Search GitHub repositories using GitHub MCP server."""
            client = self.mcp_manager.get_client("github")
            if not client:
                return {"error": "GitHub MCP client not available"}
            try:
                response = await client.call_tool(
                    "search_repositories", {"query": query, "sort": sort, "per_page": limit}
                )
                if isinstance(response, dict) and "result" in response:
                    return response["result"]
                return response
            except Exception as e:
                logger.error(f"GitHub search failed: {e}")
                return {"error": str(e)}

        @agent.tool
        async def get_github_repo_details(ctx: RunContext[Any], owner: str, repo: str):
            """Get detailed information about a GitHub repository."""
            client = self.mcp_manager.get_client("github")
            if not client:
                return {"error": "GitHub MCP client not available"}
            try:
                response = await client.call_tool("get_repository", {"owner": owner, "repo": repo})
                if isinstance(response, dict) and "result" in response:
                    return response["result"]
                return response
            except Exception as e:
                logger.error(f"GitHub repo details fetch failed: {e}")
                return {"error": str(e)}
