"""S1-12: lyrics coverage test, 10 well-known songs per target language.

Each song goes through the same path the app uses: a YouTube-style title is cleaned
(split_title), then LRCLIB is searched for synced lyrics. Only metadata is recorded
(found or not, line count, timing); lyric text is never printed or saved.

Run from the backend folder:
    .venv\\Scripts\\python -m scripts.lyrics_coverage
Writes docs/testing/S1-12-lyrics-coverage.md and .csv at the repository root.
"""
from __future__ import annotations

import asyncio
import csv
import time
from datetime import date
from pathlib import Path

import httpx

from app.config import get_settings
from app.services.lyrics import LyricsError, find_synced_lyrics
from app.services.youtube import split_title

SONGS: dict[str, list[tuple[str, str]]] = {
    "Spanish": [
        ("Luis Fonsi", "Despacito"), ("Marc Anthony", "Vivir Mi Vida"), ("Carlos Vives", "La Bicicleta"),
        ("Enrique Iglesias", "Bailando"), ("Don Omar", "Danza Kuduro"), ("J Balvin", "Mi Gente"),
        ("Karol G", "Tusa"), ("Maluma", "Hawái"), ("Juanes", "La Camisa Negra"), ("Bad Bunny", "Me Porto Bonito"),
    ],
    "French": [
        ("Stromae", "Papaoutai"), ("Stromae", "Alors on danse"), ("Indila", "Dernière danse"),
        ("Indila", "Tourner dans le vide"), ("Zaz", "Je veux"), ("Édith Piaf", "La Vie en rose"),
        ("Édith Piaf", "Non, je ne regrette rien"), ("Aya Nakamura", "Djadja"), ("Stromae", "Formidable"),
        ("Jacques Brel", "Ne me quitte pas"),
    ],
    "German": [
        ("Nena", "99 Luftballons"), ("Helene Fischer", "Atemlos durch die Nacht"), ("Rammstein", "Du hast"),
        ("Rammstein", "Sonne"), ("Andreas Bourani", "Auf uns"), ("Die Toten Hosen", "Tage wie diese"),
        ("Peter Fox", "Haus am See"), ("Silbermond", "Symphonie"), ("Mark Forster", "Chöre"),
        ("Wincent Weiss", "Musik sein"),
    ],
    "Italian": [
        ("Domenico Modugno", "Nel blu dipinto di blu"), ("Andrea Bocelli", "Con te partirò"),
        ("Måneskin", "Zitti e buoni"), ("Mahmood", "Soldi"), ("Toto Cutugno", "L'italiano"),
        ("Al Bano & Romina Power", "Felicità"), ("Mahmood & Blanco", "Brividi"), ("Lucio Dalla", "Caruso"),
        ("Mina", "Il cielo in una stanza"), ("Renato Carosone", "Tu vuò fà l'americano"),
    ],
    "Portuguese": [
        ("Michel Teló", "Ai Se Eu Te Pego"), ("João Gilberto", "Chega de Saudade"), ("Jorge Ben Jor", "Mas Que Nada"),
        ("Anitta", "Show das Poderosas"), ("Chitãozinho & Xororó", "Evidências"), ("Toquinho", "Aquarela"),
        ("Ana Vilela", "Trem-Bala"), ("Vanessa da Mata", "Ai, Ai, Ai"), ("Salvador Sobral", "Amar pelos dois"),
        ("Tom Jobim", "Garota de Ipanema"),
    ],
    "Korean": [
        ("PSY", "Gangnam Style"), ("BTS", "Spring Day"), ("BTS", "Fake Love"), ("IVE", "Love Dive"),
        ("NewJeans", "Hype Boy"), ("IU", "Celebrity"), ("IU", "Lilac"), ("aespa", "Next Level"),
        ("TWICE", "Feel Special"), ("NewJeans", "Super Shy"),
    ],
    "Japanese": [
        ("Kenshi Yonezu", "Lemon"), ("YOASOBI", "Idol"), ("YOASOBI", "Yoru ni Kakeru"),
        ("Official HIGE DANdism", "Pretender"), ("LiSA", "Gurenge"), ("Fujii Kaze", "Shinunoga E-Wa"),
        ("Kyu Sakamoto", "Ue o Muite Arukō"), ("Mariya Takeuchi", "Plastic Love"), ("Eve", "Kaikai Kitan"),
        ("Official HIGE DANdism", "Mixed Nuts"),
    ],
    "English": [
        ("Ed Sheeran", "Shape of You"), ("Adele", "Someone Like You"), ("The Weeknd", "Blinding Lights"),
        ("Ed Sheeran", "Perfect"), ("The Beatles", "Let It Be"), ("Queen", "Bohemian Rhapsody"),
        ("Adele", "Rolling in the Deep"), ("Coldplay", "Viva la Vida"), ("Billie Eilish", "Bad Guy"),
        ("OneRepublic", "Counting Stars"),
    ],
}


async def check(client: httpx.AsyncClient, base: str, artist: str, title: str) -> dict:
    # Simulate what YouTube gives the app: "Artist - Title (Official Video)" from a VEVO-style channel.
    yt_title, channel = f"{artist} - {title} (Official Video)", f"{artist.replace(' ', '')}VEVO"
    track, guessed_artist = split_title(yt_title, channel)
    started = time.perf_counter()
    try:
        found = await find_synced_lyrics(client, base, track, guessed_artist)
        error = ""
    except LyricsError as exc:
        found, error = None, str(exc)
    ms = round((time.perf_counter() - started) * 1000)
    return {
        "artist": artist,
        "title": title,
        "supported": bool(found),
        "lines": len(found["lines"]) if found else 0,
        "matched": f'{found["artistName"]} – {found["trackName"]}' if found else "",
        "ms": ms,
        "error": error,
    }


async def main() -> None:
    base = get_settings().lrclib_base_url
    rows: list[dict] = []
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        for language, songs in SONGS.items():
            for artist, title in songs:
                r = await check(client, base, artist, title)
                r["language"] = language
                rows.append(r)
                print(f"{language:<10} {'OK ' if r['supported'] else 'NO '} {r['lines']:>3} lines {r['ms']:>5} ms  {artist} – {title}")
                await asyncio.sleep(0.3)  # be polite to the free LRCLIB service

    root = Path(__file__).resolve().parents[2]
    out = root / "docs" / "testing"
    out.mkdir(parents=True, exist_ok=True)
    fields = ["language", "artist", "title", "supported", "lines", "matched", "ms", "error"]
    with open(out / "S1-12-lyrics-coverage.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    lines = [
        "# S1-12 Lyrics coverage test",
        "",
        f"Run on {date.today().isoformat()} against LRCLIB, through the same title cleaning and lookup the app uses. "
        "Each song was given as a YouTube-style title (\"Artist - Title (Official Video)\"). "
        "Only metadata was recorded; no lyric text was stored.",
        "",
        "## Summary",
        "",
        "| Language | Songs | Synced lyrics found | Coverage | Median lookup time |",
        "|---|---|---|---|---|",
    ]
    total = found_total = 0
    for language in SONGS:
        group = [r for r in rows if r["language"] == language]
        ok = sum(r["supported"] for r in group)
        times = sorted(r["ms"] for r in group)
        median = times[len(times) // 2]
        total += len(group)
        found_total += ok
        lines.append(f"| {language} | {len(group)} | {ok} | {ok * 100 // len(group)}% | {median} ms |")
    lines.append(f"| **All** | **{total}** | **{found_total}** | **{found_total * 100 // total}%** | |")
    lines += ["", "## Every song", "", "| Language | Song | Result | Lines | Matched as | Time |", "|---|---|---|---|---|---|"]
    for r in rows:
        result = "Supported" if r["supported"] else ("Error: " + r["error"] if r["error"] else "Not supported")
        lines.append(f"| {r['language']} | {r['artist']} – {r['title']} | {result} | {r['lines'] or ''} | {r['matched']} | {r['ms']} ms |")
    (out / "S1-12-lyrics-coverage.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nTotal: {found_total}/{total} songs have synced lyrics. Results saved in docs/testing/.")


if __name__ == "__main__":
    asyncio.run(main())
