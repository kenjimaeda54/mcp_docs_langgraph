import re

import httpx
from fastmcp import FastMCP

DOCS_URL = "https://docs.langchain.com/llms-full.txt"
DOWNLOAD_TIMEOUT_SECONDS = 60


def load_docs() -> dict[str, str]:
    """Download the export once and index each page by its source URL."""
    response = httpx.get(url=DOCS_URL, timeout=DOWNLOAD_TIMEOUT_SECONDS)
    response.raise_for_status()
    text = response.text

    pages = {}
    for section in re.split(pattern=r"\n# .+\nSource: ", string=text)[1:]:
        url, _, content = section.partition("\n")
        pages[url.strip()] = content.strip()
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


if __name__ == "__main__":
    server.run(transport="stdio")
