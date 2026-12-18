from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProviderConfigurationError
from app.services.providers.credentials import resolve_provider_api_key


class ResearchDataClient:
    """
    Collects real trend evidence & citations via Tavily, Serper, YouTube Data API v3,
    and public Reddit JSON search. Never fabricates search metrics or citations.
    """

    async def gather_topic_signals(
        self,
        *,
        db: Optional[AsyncSession],
        tenant_id: str,
        query: str,
        include_youtube: bool = True,
        max_results: int = 8,
    ) -> Dict[str, Any]:
        sources: List[Dict[str, str]] = []
        providers_used: List[str] = []

        tavily_key = await resolve_provider_api_key(db, tenant_id, "tavily")
        serper_key = await resolve_provider_api_key(db, tenant_id, "serper")
        yt_key = await resolve_provider_api_key(db, tenant_id, "youtube")

        async with httpx.AsyncClient(timeout=20.0) as client:
            if tavily_key:
                try:
                    resp = await client.post(
                        "https://api.tavily.com/search",
                        json={
                            "api_key": tavily_key,
                            "query": query,
                            "search_depth": "advanced",
                            "max_results": max_results,
                        },
                    )
                    resp.raise_for_status()
                    for item in resp.json().get("results", []):
                        sources.append(
                            {
                                "source_name": "tavily",
                                "title": item.get("title", ""),
                                "url": item.get("url", ""),
                                "snippet": item.get("content", "")[:500],
                            }
                        )
                    providers_used.append("tavily")
                except Exception:
                    pass

            if serper_key and len(sources) < max_results:
                try:
                    resp = await client.post(
                        "https://google.serper.dev/search",
                        headers={"X-API-KEY": serper_key},
                        json={"q": query, "num": max_results},
                    )
                    resp.raise_for_status()
                    for item in resp.json().get("organic", []):
                        sources.append(
                            {
                                "source_name": "serper_google",
                                "title": item.get("title", ""),
                                "url": item.get("link", ""),
                                "snippet": item.get("snippet", "")[:500],
                            }
                        )
                    providers_used.append("serper")
                except Exception:
                    pass

            if include_youtube and yt_key:
                try:
                    resp = await client.get(
                        "https://www.googleapis.com/youtube/v3/search",
                        params={
                            "part": "snippet",
                            "q": query,
                            "type": "video",
                            "order": "viewCount",
                            "maxResults": 6,
                            "key": yt_key,
                        },
                    )
                    resp.raise_for_status()
                    for item in resp.json().get("items", []):
                        vid = item.get("id", {}).get("videoId")
                        snip = item.get("snippet", {})
                        if vid:
                            sources.append(
                                {
                                    "source_name": "youtube_data_api",
                                    "title": snip.get("title", ""),
                                    "url": f"https://www.youtube.com/watch?v={vid}",
                                    "snippet": snip.get("description", "")[:400],
                                }
                            )
                    providers_used.append("youtube_data_api")
                except Exception:
                    pass

            # Public Reddit discussion signals (no auth required for public search JSON)
            if len(sources) < max_results:
                try:
                    resp = await client.get(
                        "https://www.reddit.com/search.json",
                        params={"q": query, "sort": "hot", "limit": 5},
                        headers={"User-Agent": "OmniStudioAI-ResearchBot/1.0"},
                    )
                    if resp.status_code == 200:
                        children = resp.json().get("data", {}).get("children", [])
                        for c in children:
                            post = c.get("data", {})
                            permalink = post.get("permalink", "")
                            if permalink:
                                sources.append(
                                    {
                                        "source_name": "reddit_public",
                                        "title": post.get("title", ""),
                                        "url": f"https://www.reddit.com{permalink}",
                                        "snippet": (post.get("selftext") or f"Score: {post.get('score', 0)}, Comments: {post.get('num_comments', 0)}")[:400],
                                    }
                                )
                        if children:
                            providers_used.append("reddit_public")
                except Exception:
                    pass

        if not sources:
            raise ProviderConfigurationError(
                "research",
                "Unable to retrieve live research sources. Paid search keys (Tavily/Serper/YouTube) are not configured or public feeds returned no results.",
                "Configure TAVILY_API_KEY, SERPER_API_KEY, or YOUTUBE_API_KEY in Organization Settings -> AI Credentials.",
            )

        return {"providers_used": providers_used, "sources": sources}


research_client = ResearchDataClient()
