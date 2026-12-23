import asyncio
import os

from  dotenv import load_dotenv
from pathlib import Path

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.mcp import MCPAdapter

load_dotenv()

SEVER_DOCS =  Path(__file__).with_name(name="docs_server.py")
TOKEN_OPEN_ROUTER = os.getenv("OPENROUTER_API_KEY")

async def ask_agent(server_address: Path):
        async  with MCPAdapter(target=server_address) as client:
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
                 model= llm,
                 tools = tools,
                 system_prompt="Check the official documentation before answering"
             )
             result = await chat_model.ainvoke(
                 input={
                     "messages": [
                         {
                             "role": "user",
                             "content": (
                                 "Which import lets create_agent use MCP tools with "
                                 "LangChain's built-in Python integration? Link the guide." #pergunta sendo forçada no codigo
                             )
                         }
                     ]
                 }
             )

        #matem for pois se não a conexão vai ficar do MPC aberta durante a impressão
        #mantem tudo que depende da conexao do MCP dentro  oque não pertence pode ficar fora
        #essa identação tambem funciona no mesmo nivel que result mas dai fica semrpe aberto
        for message in result["messages"]:
            if message.type == "ai":
                for call in message.tool_calls:
                    print("Requested:", call["name"], call["args"])
            elif message.type == "tool":
                          print("Returned:", message.name, message.status)
        print(result["messages"][-1].text)

if __name__ == "__main__":
    asyncio.run(ask_agent(server_address = SEVER_DOCS))





