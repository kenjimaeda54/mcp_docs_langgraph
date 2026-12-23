from urllib.parse import urlsplit

from fastmcp import FastMCP

server = FastMCP(name="links")


@server.tool(name="search_links")
def search_link(url: str) -> str:
    """Return the hostname of an absolute document"""
    hostname = urlsplit(url=url).hostname
    if not hostname:
        raise ValueError("Invalid URL")
    return hostname


if __name__ == '__main__':
    server.run(transport="stdio")