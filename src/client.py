import asyncio
from pathlib import Path
from fastmcp import Client

#ambos estao dentro do src por isso pode chamar direto server.py
SERVE_FILE = Path(__file__).with_name(name="docs_server.py")


async def main():
    async  with Client(transport=SERVE_FILE) as client:
        tools = await client.list_tools()

        for tool in tools:
              print(tool.name)

        search_result = await client.call_tool(
                name="search_url", arguments={
                    "query": "python/langchain/mcp"
                }
        )
        for url in search_result.data:
            print(url)

        guide_url = input("Paste a URL from the results:").strip()
        page = await  client.call_tool(name="search_docs", arguments={
                "url": guide_url
            })
        print(page)

if __name__   == "__main__":
    asyncio.run(main())



