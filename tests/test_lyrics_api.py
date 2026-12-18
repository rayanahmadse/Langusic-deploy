"""Lyrics API tests (S1-9, S1-10), with LRCLIB mocked so they run offline."""
import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app

LRCLIB = "https://lrclib.net/api/search"


def _settings(key: str = "test-key") -> Settings:
    return Settings(youtube_api_key=key, _env_file=None)


@pytest.fixture
def client():
    app.dependency_overrides[get_settings] = lambda: _settings()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@respx.mock
def test_lyrics_found(client):
    respx.get(LRCLIB).mock(
        return_value=httpx.Response(
            200,
            json=[
                {"trackName": "Despacito", "artistName": "Luis Fonsi", "duration": 229, "syncedLyrics": "[00:01.00] uno\n[00:02.50] dos"}
            ],
        )
    )
    body = client.get(
        "/api/v1/songs/lyrics", params={"title": "Luis Fonsi - Despacito (Official Video)", "artist": "LuisFonsiVEVO"}
    ).json()
    assert body["supported"] is True
    assert body["lines"] == [{"startMs": 1000, "text": "uno"}, {"startMs": 2500, "text": "dos"}]


@respx.mock
def test_lyrics_missing_marks_song_unsupported(client):
    respx.get(LRCLIB).mock(return_value=httpx.Response(200, json=[{"trackName": "x", "syncedLyrics": None, "plainLyrics": "x"}]))
    body = client.get("/api/v1/songs/lyrics", params={"title": "A Rare Demo", "artist": "Nobody"}).json()
    assert body["supported"] is False
    assert body["lines"] == []


@respx.mock
def test_lyrics_prefers_version_with_matching_length(client):
    respx.get(LRCLIB).mock(
        return_value=httpx.Response(
            200,
            json=[
                {"trackName": "Song", "artistName": "A", "duration": 400, "syncedLyrics": "[00:01.00] live"},
                {"trackName": "Song", "artistName": "A", "duration": 200, "syncedLyrics": "[00:01.00] studio"},
            ],
        )
    )
    body = client.get("/api/v1/songs/lyrics", params={"title": "A - Song", "duration": 201}).json()
    assert body["lines"][0]["text"] == "studio"
