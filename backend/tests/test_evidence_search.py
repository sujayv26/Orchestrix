"""Exercise keyword normalization and offsets without a database."""

from app.evidence.search import excerpt_for, keywords


def test_keywords_normalize_punctuation_and_cap_terms() -> None:
    assert keywords("  OAuth/OAUTH\r\nAPI_TOKEN-42, Café ") == [
        "oauth",
        "api",
        "token",
        "42",
        "café",
    ]
    assert keywords("! @ --") == []
    assert len(keywords(" ".join(f"word{index}" for index in range(30)))) == 16


def test_excerpt_is_a_bounded_slice_of_original_unicode() -> None:
    text = "🙂" * 200 + "\r\n Authentication is blocked.\n" + "a" * 900
    span = excerpt_for(text, {"authentication"})
    assert span is not None
    start, end, content = span
    assert end - start == 480 and start == text.index("Authentication") - 90
    assert content == text[start:end] and "\r\n Authentication" in content
    assert excerpt_for(text, {"auth"}) is None
