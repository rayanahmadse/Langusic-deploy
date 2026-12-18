from app.services.lyrics import parse_lrc


def test_parse_basic_lines_in_order():
    lrc = "[00:12.50] second line\n[00:01.00] first line\n[01:02.345] third line"
    lines = parse_lrc(lrc)
    assert [(l.start_ms, l.text) for l in lines] == [
        (1000, "first line"),
        (12500, "second line"),
        (62345, "third line"),
    ]


def test_repeated_timestamps_become_separate_lines():
    lines = parse_lrc("[00:05.00][00:30.00] chorus")
    assert [(l.start_ms, l.text) for l in lines] == [(5000, "chorus"), (30000, "chorus")]


def test_ignores_metadata_and_keeps_timed_blank_lines():
    lrc = "[ar: Someone]\n[ti: Song]\nno timestamp here\n[00:10.00]\n[00:11.00] words"
    lines = parse_lrc(lrc)
    assert [(l.start_ms, l.text) for l in lines] == [(10000, ""), (11000, "words")]


def test_empty_input():
    assert parse_lrc("") == []
