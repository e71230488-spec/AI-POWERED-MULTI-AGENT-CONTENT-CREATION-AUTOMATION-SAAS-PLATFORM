import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
from bs4 import BeautifulSoup
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ProviderConfigurationError
from app.services.providers.credentials import resolve_provider_api_key


class CompetitorDataClient:
    """
    Retrieves strictly public competitor metadata using official APIs (YouTube Data API v3)
    or unauthenticated public HTML/OpenGraph/RSS endpoints.
    Never bypasses authentication or fabricates engagement numbers.
    """

    async def fetch_public_profile_data(
        self,
        *,
        db: Optional[AsyncSession],
        tenant_id: str,
        platform: str,
        profile_url: str,
    ) -> Dict[str, Any]:
        parsed = urlparse(profile_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("Invalid competitor profile URL")

        if platform == "youtube":
            yt_key = await resolve_provider_api_key(db, tenant_id, "youtube")
            if yt_key:
                yt_data = await self._fetch_youtube_channel(yt_key, profile_url)
                if yt_data:
                    return yt_data

        # Public unauthenticated page metadata fallback (OpenGraph / RSS / meta tags)
        async with httpx.AsyncClient(
            timeout=15.0,
            follow_redirects=True,
            headers={"User-Agent": "OmniStudioAI-PublicAnalyzer/1.0"},
        ) as client:
            resp = await client.get(profile_url)
            if resp.status_code in (401, 403):
                return {
                    "data_source": "restricted_public_page",
                    "access_status": f"HTTP {resp.status_code} - Platform requires official OAuth/Business API approval for this profile.",
                    "public_posts": [],
                    "engagement_metrics": {"status": "unavailable_requires_official_api"},
                }
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            title = (soup.title.string or "").strip() if soup.title else ""
            og_desc = ""
            meta_desc = soup.find("meta", attrs={"property": "og:description"}) or soup.find(
                "meta", attrs={"name": "description"}
            )
            if meta_desc and meta_desc.get("content"):
                og_desc = str(meta_desc["content"]).strip()

            headings = [h.get_text(" ", strip=True) for h in soup.find_all(["h1", "h2", "h3"])[:12]]
            return {
                "data_source": "public_html_metadata",
                "profile_title": title,
                "profile_description": og_desc,
                "visible_headings": headings,
                "public_posts": [],
                "engagement_metrics": {"status": "unavailable_without_official_platform_api"},
            }

    async def _fetch_youtube_channel(self, api_key: str, profile_url: str) -> Optional[Dict[str, Any]]:
        handle_match = re.search(r"/@([A-Za-z0-9_.-]+)", profile_url)
        channel_match = re.search(r"/channel/(UC[A-Za-z0-9_-]+)", profile_url)
        params: Dict[str, Any] = {"part": "snippet,statistics,contentDetails", "key": api_key}
        if handle_match:
            params["forHandle"] = handle_match.group(1)
        elif channel_match:
            params["id"] = channel_match.group(1)
        else:
            return None

        async with httpx.AsyncClient(timeout=20.0) as client:
            ch_resp = await client.get("https://www.googleapis.com/youtube/v3/channels", params=params)
            ch_resp.raise_for_status()
            items = ch_resp.json().get("items", [])
            if not items:
                return None
            ch = items[0]
            stats = ch.get("statistics", {})
            uploads_playlist = ch.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
            videos: List[Dict[str, Any]] = []
            if uploads_playlist:
                pl_resp = await client.get(
                    "https://www.googleapis.com/youtube/v3/playlistItems",
                    params={
                        "part": "snippet",
                        "playlistId": uploads_playlist,
                        "maxResults": 10,
                        "key": api_key,
                    },
                )
                if pl_resp.status_code == 200:
                    vid_ids = [
                        v["snippet"]["resourceId"]["videoId"]
                        for v in pl_resp.json().get("items", [])
                        if v.get("snippet", {}).get("resourceId", {}).get("videoId")
                    ]
                    if vid_ids:
                        v_resp = await client.get(
                            "https://www.googleapis.com/youtube/v3/videos",
                            params={
                                "part": "snippet,statistics,contentDetails",
                                "id": ",".join(vid_ids),
                                "key": api_key,
                            },
                        )
                        if v_resp.status_code == 200:
                            for v in v_resp.json().get("items", []):
                                videos.append(
                                    {
                                        "title": v["snippet"].get("title", ""),
                                        "description": v["snippet"].get("description", "")[:300],
                                        "duration": v["contentDetails"].get("duration", ""),
                                        "views": int(v.get("statistics", {}).get("viewCount", 0)),
                                        "likes": int(v.get("statistics", {}).get("likeCount", 0)),
                                        "comments": int(v.get("statistics", {}).get("commentCount", 0)),
                                    }
                                )
            return {
                "data_source": "youtube_data_api_v3",
                "profile_title": ch["snippet"].get("title", ""),
                "profile_description": ch["snippet"].get("description", ""),
                "engagement_metrics": {
                    "subscribers": int(stats.get("subscriberCount", 0)),
                    "total_views": int(stats.get("viewCount", 0)),
                    "video_count": int(stats.get("videoCount", 0)),
                },
                "public_posts": videos,
            }


competitor_client = CompetitorDataClient()
