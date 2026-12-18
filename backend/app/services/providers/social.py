from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode
import httpx

from app.core.config import get_settings
from app.core.exceptions import ProviderConfigurationError


@dataclass(frozen=True)
class PlatformOAuthConfig:
    platform: str
    auth_url: str
    token_url: str
    scopes: List[str]
    requires_app_review_for_publish: bool


PLATFORM_OAUTH_CONFIGS: Dict[str, PlatformOAuthConfig] = {
    "youtube": PlatformOAuthConfig(
        platform="youtube",
        auth_url="https://accounts.google.com/o/oauth2/v2/auth",
        token_url="https://oauth2.googleapis.com/token",
        scopes=["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"],
        requires_app_review_for_publish=True,
    ),
    "instagram": PlatformOAuthConfig(
        platform="instagram",
        auth_url="https://www.facebook.com/v21.0/dialog/oauth",
        token_url="https://graph.facebook.com/v21.0/oauth/access_token",
        scopes=["instagram_basic", "instagram_content_publish", "pages_show_list"],
        requires_app_review_for_publish=True,
    ),
    "facebook": PlatformOAuthConfig(
        platform="facebook",
        auth_url="https://www.facebook.com/v21.0/dialog/oauth",
        token_url="https://graph.facebook.com/v21.0/oauth/access_token",
        scopes=["pages_manage_posts", "pages_read_engagement", "pages_show_list"],
        requires_app_review_for_publish=True,
    ),
    "tiktok": PlatformOAuthConfig(
        platform="tiktok",
        auth_url="https://www.tiktok.com/v2/auth/authorize/",
        token_url="https://open.tiktokapis.com/v2/oauth/token/",
        scopes=["user.info.basic", "video.publish", "video.upload"],
        requires_app_review_for_publish=True,
    ),
    "linkedin": PlatformOAuthConfig(
        platform="linkedin",
        auth_url="https://www.linkedin.com/oauth/v2/authorization",
        token_url="https://www.linkedin.com/oauth/v2/accessToken",
        scopes=["openid", "profile", "w_member_social"],
        requires_app_review_for_publish=True,
    ),
}


class SocialPublishingClient:
    """Official OAuth & Publishing adapters for YouTube, Instagram, Facebook, TikTok, LinkedIn."""

    def _client_creds(self, platform: str) -> tuple[str, str]:
        s = get_settings()
        mapping = {
            "youtube": (s.YOUTUBE_CLIENT_ID, s.YOUTUBE_CLIENT_SECRET),
            "instagram": (s.META_APP_ID, s.META_APP_SECRET),
            "facebook": (s.META_APP_ID, s.META_APP_SECRET),
            "tiktok": (s.TIKTOK_CLIENT_KEY, s.TIKTOK_CLIENT_SECRET),
            "linkedin": (s.LINKEDIN_CLIENT_ID, s.LINKEDIN_CLIENT_SECRET),
        }
        if platform not in mapping:
            raise ProviderConfigurationError(platform, f"Unsupported social platform '{platform}'.")
        cid, secret = mapping[platform]
        if not cid or not secret:
            raise ProviderConfigurationError(
                platform,
                f"Official OAuth client credentials for '{platform}' are not configured.",
                f"Set the OAuth client ID and secret for {platform} in environment variables.",
            )
        return cid, secret

    def build_authorization_url(self, platform: str, state: str) -> str:
        cfg = PLATFORM_OAUTH_CONFIGS[platform]
        cid, _ = self._client_creds(platform)
        redirect_uri = f"{get_settings().BACKEND_PUBLIC_URL}/api/v1/social/oauth/{platform}/callback"
        if platform == "tiktok":
            params = {
                "client_key": cid,
                "scope": ",".join(cfg.scopes),
                "response_type": "code",
                "redirect_uri": redirect_uri,
                "state": state,
            }
        else:
            params = {
                "client_id": cid,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": " ".join(cfg.scopes),
                "state": state,
                "access_type": "offline",
                "prompt": "consent",
            }
        return f"{cfg.auth_url}?{urlencode(params)}"

    async def exchange_code(self, platform: str, code: str) -> Dict[str, Any]:
        cfg = PLATFORM_OAUTH_CONFIGS[platform]
        cid, secret = self._client_creds(platform)
        redirect_uri = f"{get_settings().BACKEND_PUBLIC_URL}/api/v1/social/oauth/{platform}/callback"
        payload = {
            "code": code,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
        if platform == "tiktok":
            payload["client_key"] = cid
            payload["client_secret"] = secret
        else:
            payload["client_id"] = cid
            payload["client_secret"] = secret

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(cfg.token_url, data=payload)
            resp.raise_for_status()
            return resp.json()

    async def publish_video(
        self,
        *,
        platform: str,
        access_token: str,
        external_account_id: str,
        video_file_path: str,
        title: str,
        caption: str,
        hashtags: List[str],
        platform_settings: Dict[str, Any],
    ) -> Dict[str, Any]:
        full_description = f"{caption}\n\n{' '.join('#' + h.lstrip('#') for h in hashtags)}".strip()

        if platform == "youtube":
            return await self._publish_youtube(
                access_token=access_token,
                video_file_path=video_file_path,
                title=title or caption[:90] or "OmniStudio AI Video",
                description=full_description,
                privacy_status=platform_settings.get("privacy_status", "private"),
            )
        if platform == "facebook":
            return await self._publish_facebook_page(
                access_token=access_token,
                page_id=external_account_id,
                video_file_path=video_file_path,
                description=full_description,
            )
        if platform == "linkedin":
            return await self._publish_linkedin(
                access_token=access_token,
                author_urn=external_account_id,
                video_file_path=video_file_path,
                commentary=full_description,
            )
        if platform in ("instagram", "tiktok"):
            # Both IG Graph Reels & TikTok Content Posting API require a publicly reachable HTTPS video URL
            public_video_url = platform_settings.get("public_video_url", "")
            if not public_video_url:
                raise ProviderConfigurationError(
                    platform,
                    f"{platform.title()} API requires a publicly accessible HTTPS video URL (CDN/S3) and approved Business/Creator app permissions.",
                    "Provide S3/CDN public URL or use the Supported Manual Publishing Package.",
                )
            if platform == "instagram":
                return await self._publish_instagram_reel(
                    access_token=access_token,
                    ig_user_id=external_account_id,
                    video_url=public_video_url,
                    caption=full_description,
                )
            return await self._publish_tiktok(
                access_token=access_token,
                video_url=public_video_url,
                title=full_description[:150],
            )
        raise ProviderConfigurationError(platform, f"Unsupported platform '{platform}'")

    async def _publish_youtube(
        self, *, access_token: str, video_file_path: str, title: str, description: str, privacy_status: str
    ) -> Dict[str, Any]:
        with open(video_file_path, "rb") as f:
            video_bytes = f.read()
        async with httpx.AsyncClient(timeout=120.0) as client:
            init_resp = await client.post(
                "https://www.googleapis.com/upload/youtube/v3/videos",
                params={"uploadType": "resumable", "part": "snippet,status"},
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "X-Upload-Content-Length": str(len(video_bytes)),
                    "X-Upload-Content-Type": "video/mp4",
                },
                json={
                    "snippet": {"title": title[:100], "description": description[:4900]},
                    "status": {"privacyStatus": privacy_status},
                },
            )
            init_resp.raise_for_status()
            upload_url = init_resp.headers["Location"]
            up_resp = await client.put(
                upload_url,
                content=video_bytes,
                headers={"Content-Type": "video/mp4"},
            )
            up_resp.raise_for_status()
            data = up_resp.json()
            vid = data.get("id", "")
            return {
                "external_post_id": vid,
                "published_url": f"https://www.youtube.com/watch?v={vid}",
                "raw": data,
            }

    async def _publish_facebook_page(
        self, *, access_token: str, page_id: str, video_file_path: str, description: str
    ) -> Dict[str, Any]:
        with open(video_file_path, "rb") as f:
            files = {"source": ("video.mp4", f, "video/mp4")}
            async with httpx.AsyncClient(timeout=120.0) as client:
                resp = await client.post(
                    f"https://graph-video.facebook.com/v21.0/{page_id}/videos",
                    data={"access_token": access_token, "description": description},
                    files=files,
                )
                resp.raise_for_status()
                data = resp.json()
                vid = data.get("id", "")
                return {
                    "external_post_id": vid,
                    "published_url": f"https://www.facebook.com/{page_id}/videos/{vid}",
                    "raw": data,
                }

    async def _publish_instagram_reel(
        self, *, access_token: str, ig_user_id: str, video_url: str, caption: str
    ) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            c_resp = await client.post(
                f"https://graph.facebook.com/v21.0/{ig_user_id}/media",
                data={
                    "media_type": "REELS",
                    "video_url": video_url,
                    "caption": caption,
                    "access_token": access_token,
                },
            )
            c_resp.raise_for_status()
            creation_id = c_resp.json()["id"]
            pub_resp = await client.post(
                f"https://graph.facebook.com/v21.0/{ig_user_id}/media_publish",
                data={"creation_id": creation_id, "access_token": access_token},
            )
            pub_resp.raise_for_status()
            media_id = pub_resp.json()["id"]
            return {
                "external_post_id": media_id,
                "published_url": f"https://www.instagram.com/reel/{media_id}/",
                "raw": pub_resp.json(),
            }

    async def _publish_tiktok(self, *, access_token: str, video_url: str, title: str) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                "https://open.tiktokapis.com/v2/post/publish/video/init/",
                headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"},
                json={
                    "post_info": {"title": title, "privacy_level": "SELF_ONLY"},
                    "source_info": {"source": "PULL_FROM_URL", "video_url": video_url},
                },
            )
            resp.raise_for_status()
            data = resp.json().get("data", {})
            return {
                "external_post_id": data.get("publish_id", ""),
                "published_url": "",
                "raw": data,
            }

    async def _publish_linkedin(
        self, *, access_token: str, author_urn: str, video_file_path: str, commentary: str
    ) -> Dict[str, Any]:
        with open(video_file_path, "rb") as f:
            video_bytes = f.read()
        headers = {
            "Authorization": f"Bearer {access_token}",
            "LinkedIn-Version": "202411",
            "X-Restli-Protocol-Version": "2.0.0",
        }
        async with httpx.AsyncClient(timeout=90.0) as client:
            init_resp = await client.post(
                "https://api.linkedin.com/rest/videos?action=initializeUpload",
                headers=headers,
                json={"initializeUploadRequest": {"owner": author_urn, "fileSizeBytes": len(video_bytes)}},
            )
            init_resp.raise_for_status()
            val = init_resp.json()["value"]
            upload_url = val["uploadInstructions"][0]["uploadUrl"]
            video_urn = val["video"]
            await client.put(upload_url, content=video_bytes, headers={"Content-Type": "application/octet-stream"})
            post_resp = await client.post(
                "https://api.linkedin.com/rest/posts",
                headers=headers,
                json={
                    "author": author_urn,
                    "commentary": commentary[:3000],
                    "visibility": "PUBLIC",
                    "distribution": {"feedDistribution": "MAIN_FEED"},
                    "content": {"media": {"id": video_urn}},
                    "lifecycleState": "PUBLISHED",
                },
            )
            post_resp.raise_for_status()
            post_id = post_resp.headers.get("x-restli-id", video_urn)
            return {
                "external_post_id": post_id,
                "published_url": f"https://www.linkedin.com/feed/update/{post_id}/",
                "raw": {"video_urn": video_urn},
            }


social_client = SocialPublishingClient()
