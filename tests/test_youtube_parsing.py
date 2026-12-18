import pytest

from app.services.youtube import extract_video_id, split_title


@pytest.mark.parametrize(
    "text, expected",
    [
        ("https://www.youtube.com/watch?v=kJQP7kiw5Fk", "kJQP7kiw5Fk"),
        ("https://youtu.be/kJQP7kiw5Fk?si=abc", "kJQP7kiw5Fk"),
        ("youtube.com/watch?v=kJQP7kiw5Fk&t=30", "kJQP7kiw5Fk"),
        ("https://m.youtube.com/watch?v=kJQP7kiw5Fk", "kJQP7kiw5Fk"),
        ("https://music.youtube.com/watch?v=kJQP7kiw5Fk", "kJQP7kiw5Fk"),
        ("https://www.youtube.com/shorts/kJQP7kiw5Fk", "kJQP7kiw5Fk"),
        ("https://www.youtube.com/embed/kJQP7kiw5Fk", "kJQP7kiw5Fk"),
        # Not YouTube links: treated as search text (TID11 step 2).
        ("example.com/page", None),
        ("Despacito", None),
        ("https://www.youtube.com/watch?v=short", None),
        ("", None),
    ],
)
def test_extract_video_id(text, expected):
    assert extract_video_id(text) == expected


@pytest.mark.parametrize(
    "title, channel, track, artist",
    [
        ("Luis Fonsi - Despacito ft. Daddy Yankee", "LuisFonsiVEVO", "Despacito", "Luis Fonsi"),
        ("Marc Anthony - Vivir Mi Vida (Official Video)", "MarcAnthonyVEVO", "Vivir Mi Vida", "Marc Anthony"),
        ("La Bicicleta [Lyric Video]", "Carlos Vives - Topic", "La Bicicleta", "Carlos Vives"),
        ("Shape of You (Official Music Video)", "Ed Sheeran", "Shape of You", "Ed Sheeran"),
        ("Song &amp; Dance", "Band", "Song & Dance", "Band"),
    ],
)
def test_split_title(title, channel, track, artist):
    assert split_title(title, channel) == (track, artist)
