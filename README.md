# mcp-docs-langgraph

Servidores **MCP (Model Context Protocol)** em FastMCP que indexam a documentação oficial do LangChain e a expõem como ferramentas para agentes LangChain/LangGraph. O projeto inclui exemplos de consumo via **stdio**, **HTTP** e **múltiplos servidores**, prontos tanto para execução local quanto para deploy no FastMCP Gateway.

## Sumário

- [Visão geral](#visão-geral)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Pré-requisitos](#pré-requisitos)
- [Instalação](#instalação)
- [Configuração](#configuração)
- [Servidores MCP](#servidores-mcp)
- [Uso: cliente stdio](#uso-cliente-stdio)
- [Uso: agente com MCPAdapter (stdio)](#uso-agente-com-mcpadapter-stdio)
- [Uso: múltiplos servidores e HTTP](#uso-múltiplos-servidores-e-http)
- [Testando com o MCP Inspector](#testando-com-o-mcp-inspector)
- [Deploy no FastMCP Gateway](#deploy-no-fastmcp-gateway)
- [Licença](#licença)

## Visão geral

O `docs_server` baixa o export `llms-full.txt` da documentação do LangChain uma vez na inicialização, quebra o arquivo em páginas indexadas pela URL de origem e registra duas ferramentas:

| Ferramenta | Entrada | Saída | Descrição |
| --- | --- | --- | --- |
| `search_url` | `query: str` | `list[str]` | Busca URLs de páginas que contêm o termo (ex.: `python/langchain/mcp`). |
| `search_docs` | `url: str` | `str` | Retorna o conteúdo de uma página a partir da URL exata retornada por `search_url`. |

O `links_server` complementa o fluxo com `search_links`, que extrai o hostname de uma URL absoluta. Juntos, permitem que um agente encontre uma página de docs, leia seu conteúdo e inspecione a origem — sem alucinar links.

## Estrutura do projeto

```
src/
├── docs_server.py    # Servidor MCP de documentação (search_url, search_docs)
├── links_server.py   # Servidor MCP de URLs (search_links)
├── client.py         # Cliente FastMCP puro, conversa direto via stdio
├── agent.py          # Agente LangChain usando MCPAdapter sobre stdio
├── multi_agent.py    # Agente com ClientGroup (docs + links) e suporte a HTTP
└── llms-full.txt     # Export local da documentação (cache, 408k linhas)
```

| Arquivo | Responsabilidade |
| --- | --- |
| `src/docs_server.py` | Baixa e indexa a documentação; expõe as ferramentas de busca e leitura. |
| `src/links_server.py` | Expõe `search_links` para extrair o hostname de uma URL. |
| `src/client.py` | Demonstra `Client(Path(...))` com `list_tools` e `call_tool`. |
| `src/agent.py` | Demonstra `MCPAdapter(Path(...))` + `create_agent` em um agente único. |
| `src/multi_agent.py` | Demonstra `ClientGroup` com vários servidores e troca de transporte para HTTP. |

## Pré-requisitos

- **Python >= 3.15** (ver `.python-version`)
- [uv](https://docs.astral.sh/uv/) para gerenciar dependências e rodar os scripts
- Chave da [OpenRouter](https://openrouter.ai/) para os agentes (`agent.py`, `multi_agent.py`)

## Instalação

```bash
git clone https://github.com/kenjimaeda54/mcp_docs_langgraph.git
cd mcp_docs_langgraph
uv sync
```

> `uv sync` instala `fastmcp`, `httpx`, `langchain[mcp]`, `langchain-openrouter`, `langgraph`, `langsmith` e `python-dotenv` a partir do `pyproject.toml`/`uv.lock`.

## Configuração

Crie um arquivo `.env` na raiz com as variáveis usadas pelos agentes:

```env
OPENROUTER_API_KEY=sua-chave-aqui
BASE_URL_MODEL=https://openrouter.ai/api/v1
LANGSMITH_API_KEY=sua-chave-aqui
LANGCHAIN_TRACING_V2=true
LANGCHAIN_ENDPOINT=https://api.smith.langchain.com
LANGCHAIN_PROJECT=mcp-docs-langgraph
```

Nunca versionar o `.env` — ele já está no `.gitignore`.

## Servidores MCP

### `docs_server.py`

Na inicialização, `load_docs()` faz o download de `https://docs.langchain.com/llms-full.txt`, separa cada página pelo padrão `\n# ...\nSource: ` e monta um dicionário `URL -> conteúdo`. O servidor é instanciado com `FastMCP(name="mydocs")` e registra as ferramentas via `server.tool(...)`.

```python
from fastmcp import FastMCP

server = FastMCP(name="mydocs")
server.tool(name_or_fn=search_url)
server.tool(name_or_fn=search_docs)

if __name__ == "__main__":
    server.run(transport="stdio")
```

> O export local `src/llms-full.txt` pode ser usado como cache em execuções offline — basta apontar `CACHE_FILE` para ele e ler o arquivo em vez de baixar. No deploy no Gateway, o download direto é mantido para não depender de arquivos no pacote.

### `links_server.py`

```python
from fastmcp import FastMCP

server = FastMCP(name="links")

@server.tool(name="search_links")
def search_link(url: str) -> str:
    """Return the hostname of an absolute document"""
    ...
```

## Uso: cliente stdio

O `client.py` usa `Client(Path(...))`: o FastMCP infere o transporte **stdio** a partir do caminho do arquivo `.py` e inicia o servidor como subprocesso.

```bash
uv run src/client.py
```

```python
import asyncio
from pathlib import Path
from fastmcp import Client

SERVE_FILE = Path(__file__).with_name(name="docs_server.py")

async def main():
    async with Client(transport=SERVE_FILE) as client:
        tools = await client.list_tools()
        for tool in tools:
            print(tool.name)

        result = await client.call_tool(
            name="search_url",
            arguments={"query": "python/langchain/mcp"},
        )
        for url in result.data:
            print(url)

asyncio.run(main())
```

Passos: listar ferramentas → chamar `search_url` → copiar uma URL → chamar `search_docs` com essa URL.

## Uso: agente com MCPAdapter (stdio)

O `agent.py` mostra como conectar um servidor MCP local a um agente LangChain. O ponto-chave: **`MCPAdapter` infere o transporte pelo tipo do `target`**.

- `Path("docs_server.py")` → **stdio** (lança o script como subprocesso)
- `"https://.../mcp"` → **Streamable HTTP**
- instância `FastMCP` → **in-memory** (sem subprocesso, ideal para testes)
- `MCPConfig` / `ClientGroup` → **múltiplos servidores**

```python
import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.mcp import MCPAdapter

load_dotenv()
SEVER_DOCS = Path(__file__).with_name(name="docs_server.py")

async def ask_agent(server_address: Path):
    async with MCPAdapter(target=server_address) as client:
        tools = await client.list_tools()
        llm = init_chat_model(
            model="openrouter:deepseek/deepseek-v4.1-flash-1214",
            api_key=os.getenv("OPENROUTER_API_KEY"),
            reasoning_effort={"effort": "high"},
        )
        chat_model = create_agent(
            model=llm,
            tools=tools,
            system_prompt="Check the official documentation before answering",
        )
        result = await chat_model.ainvoke({
            "messages": [{
                "role": "user",
                "content": "Which import lets create_agent use MCP tools with LangChain's built-in Python integration? Link the guide.",
            }]
        })
    # print fora do `with`: evita manter a conexão MCP aberta durante a impressão
    print(result["messages"][-1].text)

asyncio.run(ask_agent(SEVER_DOCS))
```

> **Por que `Path` e não `str`?** `MCPAdapter` rejeita strings que não sejam URLs http(s). Use `Path` para stdio; uma string só é aceita se for uma URL.

> **Por que o `print` fora do `async with`?** Para fechar a conexão com o servidor antes de processar/imprimir o resultado. Tudo que depende da conexão MCP fica dentro do bloco.

## Uso: múltiplos servidores e HTTP

`multi_agent.py` usa `ClientGroup` para combinar `docs` e `links` em um único adapter. Os nomes das ferramentas são prefixados (`docs_search_url`, `docs_search_docs`, `links_search_links`).

```python
from fastmcp import Client, ClientGroup
from langchain.mcp import MCPAdapter

SERVER_DOCS = Path(__file__).with_name(name="docs_server.py")
SERVER_LINKS = Path(__file__).with_name(name="links_server.py")

group = ClientGroup(clients={
    "docs": Client(transport=SERVER_DOCS),
    "links": Client(transport=SERVER_LINKS),
})
async with MCPAdapter(target=group) as client:
    tools = await client.list_tools()
```

Para trocar stdio por HTTP, basta mudar o `target`:

```python
SERVER_DOCS = "http://localhost:8080/mcp"  # Streamable HTTP
```

Nenhuma outra linha muda — o adaptador infere o transporte a partir do tipo do valor.

```bash
uv run src/agent.py
uv run src/multi_agent.py
```

## Testando com o MCP Inspector

Antes de envolver um LLM, valide o servidor diretamente com o Inspector do FastMCP. Isso isola problemas de transporte/ferramentas de problemas do modelo:

```bash
uv run fastmcp dev src/docs_server.py
```

Se as ferramentas aparecerem e responderem no Inspector, o servidor está correto — qualquer falha posterior está no agente/LLM.

## Deploy no FastMCP Gateway

O `pyproject.toml` está preparado para deploy: `[tool.uv] package = false` e o bloco `[build-system]` comentado, conforme exigido pelo Gateway. O servidor permanece com `server.run(transport="stdio")`; o Gateway cuida do transporte na hospedagem.

## Licença

Defina aqui a licença do projeto (ex.: MIT).
