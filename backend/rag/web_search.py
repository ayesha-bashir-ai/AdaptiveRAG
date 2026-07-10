"""
Web-search fallback. Used only when the self-grading step decides the PDF
context is NOT sufficient to answer the question.
"""
from typing import List, Dict
from tavily import TavilyClient
from backend.config import settings


def web_search(query: str, max_results: int = 4) -> List[Dict]:
    """
    Queries Tavily and returns a normalized list of results:
    [{title, url, content}, ...]
    """
    if not settings.TAVILY_API_KEY:
        raise RuntimeError(
            "TAVILY_API_KEY is not set. Add it to your .env to enable web-search fallback."
        )

    client = TavilyClient(api_key=settings.TAVILY_API_KEY)
    response = client.search(
        query=query,
        search_depth="advanced",
        max_results=max_results,
        include_answer=False,
    )

    results = []
    for r in response.get("results", []):
        results.append({
            "title": r.get("title", "Untitled"),
            "url": r.get("url", ""),
            "content": r.get("content", ""),
        })
    return results
