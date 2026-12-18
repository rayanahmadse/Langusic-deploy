"""Search and health API tests (S1-5, S1-6, S1-8), with YouTube mocked so they run offline."""
import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app

YT_SEARCH = "https://www.googleapis.com/youtube/v3/search"
OEMBED = "https://www.youtube.com/oembed"


def _settings(key: str = "test-key") -> Settings:
    return Settings(youtube_api_key=key, _env_file=None)


@pytest.fixture
def client():
    app.dependency_overrides[get_settings] = lambda: _settings()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_empty_search_is_rejected(client):
    resp = client.get("/api/v1/songs/search", params={"q": "   "})
    assert resp.status_code == 400


@respx.mock
def test_search_returns_results(client):
    respx.get(YT_SEARCH).mock(
        return_value=httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": {"videoId": "kJQP7kiw5Fk"},
                        "snippet": {
                            "title": "Luis Fonsi - Despacito ft. Daddy Yankee",
                            "channelTitle": "LuisFonsiVEVO",
                            "thumbnails": {"medium": {"url": "https://i.ytimg.com/vi/kJQP7kiw5Fk/mqdefault.jpg"}},
                        },
                    }
                ]
            },
        )
    )
    body = client.get("/api/v1/songs/search", params={"q": "Despacito"}).json()
    assert body["isLink"] is False
    assert body["results"][0]["videoId"] == "kJQP7kiw5Fk"
    assert body["results"][0]["thumbnailUrl"].endswith("mqdefault.jpg")


@respx.mock
def test_search_with_no_matches_returns_empty_list(client):
    respx.get(YT_SEARCH).mock(return_value=httpx.Response(200, json={"items": []}))
    body = client.get("/api/v1/songs/search", params={"q": "qwertyuiop12345zzzz"}).json()
    assert body["results"] == []


@respx.mock
def test_pasted_link_opens_that_song(client):
    respx.get(OEMBED).mock(return_value=httpx.Response(200, json={"title": "Despacito", "author_name": "LuisFonsiVEVO"}))
    body = client.get("/api/v1/songs/search", params={"q": "https://youtu.be/kJQP7kiw5Fk"}).json()
    assert body["isLink"] is True
    assert body["results"][0]["videoId"] == "kJQP7kiw5Fk"


def test_search_without_api_key_explains_itself():
    app.dependency_overrides[get_settings] = lambda: _settings(key="")
    with TestClient(app) as c:
        resp = c.get("/api/v1/songs/search", params={"q": "Despacito"})
    app.dependency_overrides.clear()
    assert resp.status_code == 503
    assert "YouTube API key" in resp.json()["detail"]
