"""YouTube helpers: link parsing, title cleaning, search (SP-01, SP-03) and pasted links (SP-02).

Only metadata is fetched. Audio and video are never downloaded; playback happens in the
official embedded player inside the app.
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

import httpx

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YT_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be", "www.youtu.be"}

# Noise that YouTube titles carry but lyric databases do not.
_NOISE_RE = re.compile(
    r"[\(\[][^\)\]]*(official|video|audio|lyric|lyrics|visualizer|visualiser|music video|hd|hq|4k|live|remaster|letra)[^\)\]]*[\)\]]",
    re.IGNORECASE,
)
_FEAT_RE = re.compile(r"\s+(ft\.?|feat\.?|featuring)\s+.*$", re.IGNORECASE)
_CHANNEL_SUFFIX_RE = re.compile(r"(\s*-\s*topic|vevo|official)$", re.IGNORECASE)


class YouTubeNotConfigured(RuntimeError):
    """Raised when search is used without a YOUTUBE_API_KEY on the server."""


class YouTubeError(RuntimeError):
    """Raised when YouTube answers with an error or cannot be reached."""


@dataclass
class Song:
    video_id: str
    title: str
    artist: str
    thumbnail_url: str

    def to_dict(self) -> dict:
        return {
            "videoId": self.video_id,
            "title": self.title,
            "artist": self.artist,
            "thumbnailUrl": self.thumbnail_url,
        }


def extract_video_id(text: str) -> str | None:
    """Return the 11-character video id if `text` is a YouTube link, else None."""
    text = (text or "").strip()
    if not text:
        return None
    candidate = text if "://" in text else f"https://{text}"
    try:
        url = urlparse(candidate)
    except ValueError:
        return None
    host = (url.hostname or "").lower()
    if host not in _YT_HOSTS:
        return None
    video_id: str | None = None
    if host.endswith("youtu.be"):
        video_id = url.path.lstrip("/").split("/")[0]
    elif url.path == "/watch":
        video_id = (parse_qs(url.query).get("v") or [None])[0]
    else:
        parts = [p for p in url.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in {"shorts", "embed", "live", "v"}:
            video_id = parts[1]
    if video_id and _ID_RE.match(video_id):
        return video_id
    return None


def thumbnail_for(video_id: str) -> str:
    return f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg"


def clean_channel(channel: str) -> str:
    return _CHANNEL_SUFFIX_RE.sub("", (channel or "").strip()).strip()


def split_title(raw_title: str, channel: str = "") -> tuple[str, str]:
    """Turn a YouTube title like 'Artist - Song (Official Video)' into (track, artist)."""
    title = html.unescape(raw_title or "")
    title = _NOISE_RE.sub("", title)
    title = re.sub(r"\s{2,}", " ", title).strip(" -|")
    artist = clean_channel(channel)
    for sep in (" - ", " – ", " — ", " | "):
        if sep in title:
            left, right = title.split(sep, 1)
            artist, title = left.strip(), right.strip()
            break
    title = _FEAT_RE.sub("", title).strip()
    artist = _FEAT_RE.sub("", artist).strip()
    return title, artist


async def search(client: httpx.AsyncClient, base_url: str, api_key: str, query: str, limit: int = 10) -> list[Song]:
    if not api_key:
        raise YouTubeNotConfigured("YOUTUBE_API_KEY is not set on the server")
    params = {
        "part": "snippet",
        "type": "video",
        "videoEmbeddable": "true",
        "videoCategoryId": "10",  # Music
        "maxResults": str(limit),
        "q": query,
        "key": api_key,
    }
    try:
        resp = await client.get(f"{base_url}/search", params=params)
    except httpx.HTTPError as exc:
        raise YouTubeError("YouTube could not be reached") from exc
    if resp.status_code != 200:
        raise YouTubeError(f"YouTube search failed with status {resp.status_code}")
    songs: list[Song] = []
    for item in resp.json().get("items", []):
        video_id = (item.get("id") or {}).get("videoId")
        snippet = item.get("snippet") or {}
        if not video_id:
            continue
        thumbs = snippet.get("thumbnails") or {}
        thumb = (thumbs.get("medium") or thumbs.get("default") or {}).get("url") or thumbnail_for(video_id)
        songs.append(
            Song(
                video_id=video_id,
                title=html.unescape(snippet.get("title", "")),
                artist=html.unescape(snippet.get("channelTitle", "")),
                thumbnail_url=thumb,
            )
        )
    return songs


async def lookup_link(client: httpx.AsyncClient, video_id: str) -> Song | None:
    """Fetch title and channel for a pasted link through YouTube's public oEmbed endpoint (no key needed)."""
    url = f"https://www.youtube.com/watch?v={video_id}"
    try:
        resp = await client.get("https://www.youtube.com/oembed", params={"url": url, "format": "json"})
    except httpx.HTTPError as exc:
        raise YouTubeError("YouTube could not be reached") from exc
    if resp.status_code in (400, 401, 403, 404):
        return None
    if resp.status_code != 200:
        raise YouTubeError(f"YouTube link lookup failed with status {resp.status_code}")
    data = resp.json()
    return Song(
        video_id=video_id,
        title=data.get("title", ""),
        artist=data.get("author_name", ""),
        thumbnail_url=thumbnail_for(video_id),
    )
