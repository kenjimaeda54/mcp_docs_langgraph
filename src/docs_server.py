import re
from pathlib import Path

import httpx
from fastmcp import FastMCP

DOCS_URL = "https://docs.langchain.com/llms-full.txt"
#para usar stdio local pode manter o CACHE_FILE
#estou comentando porque vou fazer deploy no FastMPC Gateway
#CACHE_FILE = Path(__file__).with_name(name="llms-full.txt")
DOWNLOAD_TIMEOUT_SECONDS = 60

def load_docs() -> dict[str, str]:
    """Download the export once and index each page by its source URL."""
    # if CACHE_FILE.exists():
    #     text = CACHE_FILE.read_text(encoding="utf-8")
    # else:
    response = httpx.get(url=DOCS_URL, timeout=DOWNLOAD_TIMEOUT_SECONDS)
    response.raise_for_status()
    text = response.text

    pages = {}
    for section in re.split(pattern=r"\n# .+\nSource: ", string=text)[1:]:
        url, _, content = section.partition("\n")
        pages[url.strip()] = content.strip()

    #comentando porque vou usar deploy no FastMCP Gateway
    # if not pages:
    #     raise ValueError("No documentation pages found. Check the export format.")
    # if not CACHE_FILE.exists():
    #     CACHE_FILE.write_text(data=text, encoding="utf-8")
    return pages

docs = load_docs()

def search_url(query: str) -> list[str]:
    """Find URLs by keyword or path, such as 'python/langchain/mcp'."""
    return [url for url in docs if query.lower() in url.lower()]

def search_docs(url: str) -> str:
    """Read a page using an exact URL returned by search_docs."""
    return docs.get(url, "Documentation not found.")

server = FastMCP(name="mydocs")
server.tool(name_or_fn=search_url)
server.tool(name_or_fn=search_docs)

# para testar sem depender de um LLM podemos usar mcp inspector assim
#garantirmos que esta funcionando tudo corretamente e se falhar pode ser o LLM que esta com problema
#uv run fastmcp dev inspector <onde esta o servidor nesse caso src/main>
if __name__ == "__main__":
    server.run(transport="stdio")