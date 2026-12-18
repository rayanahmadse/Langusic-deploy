"""Synced lyrics from LRCLIB (SP-05, SP-06, LY-01).

Lyrics are fetched at request time and passed straight to the app. They are never stored
on the server, in line with the project's licensing constraints.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import httpx

_LRC_LINE_RE = re.compile(r"\[(\d{1,3}):(\d{2})(?:[.:](\d{1,3}))?\]")


class LyricsError(RuntimeError):
    """Raised when the lyrics source cannot be reached or answers with an error."""


@dataclass
class LyricLine:
    start_ms: int
    text: str

    def to_dict(self) -> dict:
        return {"startMs": self.start_ms, "text": self.text}


def parse_lrc(lrc: str) -> list[LyricLine]:
    """Parse LRC text ('[01:02.34] words') into lines sorted by time.

    A line may carry several timestamps; each becomes its own entry. Empty lines are kept
    as instrumental breaks only when they have a timestamp, so highlighting stays in step.
    """
    lines: list[LyricLine] = []
    for raw in (lrc or "").splitlines():
        stamps = list(_LRC_LINE_RE.finditer(raw))
        if not stamps:
            continue
        text = _LRC_LINE_RE.sub("", raw).strip()
        for m in stamps:
            minutes, seconds, frac = m.group(1), m.group(2), m.group(3) or "0"
            frac_ms = int(frac.ljust(3, "0")[:3])
            start = (int(minutes) * 60 + int(seconds)) * 1000 + frac_ms
            lines.append(LyricLine(start_ms=start, text=text))
    lines.sort(key=lambda line: line.start_ms)
    return lines


def _pick(results: list[dict], duration_s: float | None) -> dict | None:
    synced = [r for r in results if r.get("syncedLyrics") and not r.get("instrumental")]
    if not synced:
        return None
    if duration_s:
        synced.sort(key=lambda r: abs((r.get("duration") or 0) - duration_s))
    return synced[0]


async def find_synced_lyrics(
    client: httpx.AsyncClient,
    base_url: str,
    track: str,
    artist: str,
    duration_s: float | None = None,
) -> dict | None:
    """Return {'trackName', 'artistName', 'lines': [...]} or None when no synced lyrics exist."""
    attempts: list[dict] = []
    if track and artist:
        attempts.append({"track_name": track, "artist_name": artist})
    if track:
        attempts.append({"q": f"{artist} {track}".strip()})
        attempts.append({"track_name": track})
    headers = {"User-Agent": "Langusic/0.1 (university project)"}
    for params in attempts:
        try:
            resp = await client.get(f"{base_url}/api/search", params=params, headers=headers)
        except httpx.HTTPError as exc:
            raise LyricsError("The lyrics source could not be reached") from exc
        if resp.status_code != 200:
            raise LyricsError(f"The lyrics source answered with status {resp.status_code}")
        best = _pick(resp.json() or [], duration_s)
        if best:
            lines = parse_lrc(best["syncedLyrics"])
            if lines:
                return {
                    "trackName": best.get("trackName", track),
                    "artistName": best.get("artistName", artist),
                    "lines": [line.to_dict() for line in lines],
                }
    return None
