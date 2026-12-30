import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv
from fastmcp import ClientGroup, Client
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.mcp import MCPAdapter

load_dotenv()

SERVER_DOCS = Path(__file__).with_name(name="docs_server.py")
SERVER_LINKS = Path(__file__).with_name(name="links_server.py")
TOKEN_OPEN_ROUTER = os.getenv("OPENROUTER_API_KEY")


async def main():
    group = ClientGroup(
        clients={
            "docs": Client(transport=SERVER_DOCS),
            "links": Client(transport=SERVER_LINKS),
        }
    )
    async with MCPAdapter(target=group) as client:
        tools = await client.list_tools()

        for tool in tools:
            print("Available:", tool.name, "-", tool.description)
            print("LangChain tool:", type(tool).__name__, "Inputs:", tool.args)

        llm = init_chat_model(
            model="openrouter:deepseek/deepseek-v4.1-flash-1214",
            api_key=TOKEN_OPEN_ROUTER,
            reasoning_effort={"effort": "high"},
        )
        chat_model = create_agent(
            model=llm,
            tools=tools,
            system_prompt="Check the official documentation before answering"
        )
        result = await chat_model.ainvoke(
            input={
                "messages": [
                    {
                        "role": "user",
                        "content": (
                            "Use docs_search_url to find the Python MCP overview "
                            "with the query 'python/langchain/mcp/index'. "
                            "Pass the URL it returns to links_search_links. "
                            "Give me the URL and the hostname."
                        )
                    }
                ]
            }
        )

    for message in result["messages"]:
        if message.type == "ai":
            for call in message.tool_calls:
                print("Requested:", call["name"], call["args"])
        elif message.type == "tool":
            print("Returned:", message.name, message.status)
    print(result["messages"][-1].text)


if __name__ == "__main__":
    asyncio.run(main())
