"""Song endpoints: search or paste a link (SP-01, SP-02, SP-03) and synced lyrics (SP-05, SP-06)."""
from __future__ import annotations

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.config import Settings, get_settings
from app.services import lyrics as lyrics_service
from app.services import youtube

router = APIRouter(prefix="/api/v1/songs", tags=["songs"])


def get_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.http


@router.get("/search")
async def search_songs(
    q: str = Query("", description="Song title, artist, or a YouTube link"),
    client: httpx.AsyncClient = Depends(get_client),
    settings: Settings = Depends(get_settings),
):
    """Search YouTube, or open a pasted YouTube link directly.

    Follows the 'opening a song' decision table: a valid link returns that one song,
    text is searched, and an empty result is returned as an empty list for the app's
    'no songs found' message.
    """
    query = q.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Enter a song title, an artist or a YouTube link.")

    video_id = youtube.extract_video_id(query)
    try:
        if video_id:
            song = await youtube.lookup_link(client, video_id)
            if song is None:
                raise HTTPException(status_code=404, detail="That YouTube video could not be found.")
            return {"isLink": True, "results": [song.to_dict()]}
        songs = await youtube.search(client, settings.youtube_api_base_url, settings.youtube_api_key, query)
    except youtube.YouTubeNotConfigured:
        raise HTTPException(status_code=503, detail="Song search is not set up on the server yet (missing YouTube API key).")
    except youtube.YouTubeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return {"isLink": False, "results": [s.to_dict() for s in songs]}


@router.get("/lyrics")
async def get_lyrics(
    title: str = Query(..., min_length=1, description="YouTube video title"),
    artist: str = Query("", description="YouTube channel or artist name"),
    duration: float | None = Query(None, ge=0, description="Video length in seconds, used to pick the right version"),
    client: httpx.AsyncClient = Depends(get_client),
    settings: Settings = Depends(get_settings),
):
    """Return time-stamped lyric lines, or supported=false when no synced lyrics exist (SP-06)."""
    track, guessed_artist = youtube.split_title(title, artist)
    try:
        found = await lyrics_service.find_synced_lyrics(client, settings.lrclib_base_url, track, guessed_artist, duration)
    except lyrics_service.LyricsError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    if not found:
        return {"supported": False, "trackName": track, "artistName": guessed_artist, "lines": []}
    return {"supported": True, **found}
