import math

import pytest

from tribunal.core.text import bm25_rank, is_strong, registrable_domain
from tribunal.core.validation import (ValidationError, clean_claim, is_web_url, quote_in_passage,
                                      require_finite, validate_thresholds)
from tribunal.security.sanitize import csv_safe, fence


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf, -1, 2, None, "0.5", True])
def test_impossible_numbers_fail_closed(value):
    with pytest.raises(ValidationError):
        require_finite("x", value, 0, 1)


def test_bad_threshold_file_is_refused():
    from configs.settings import get_thresholds
    broken = {**get_thresholds(), "duplicate": {"shingle_words": 5, "containment": float("nan")}}
    with pytest.raises(ValidationError):
        validate_thresholds(broken)


@pytest.mark.parametrize("claim", [None, "", "too short", "1234567890 123 456", "x" * 700])
def test_unusable_claims_rejected(claim):
    with pytest.raises(ValidationError):
        clean_claim(claim, 12, 1000)


def test_claim_is_normalised():
    assert clean_claim("  The   bridge\x00 opened\n in March ", 12, 1000) == "The bridge opened in March"


def test_quote_matching_ignores_case_and_curly_marks():
    assert quote_in_passage("the city's new bridge", "Today THE CITY’S   new bridge opened.")
    assert not quote_in_passage("bridge", "the bridge opened")  # too short to prove anything


@pytest.mark.parametrize("url, domain", [("https://news.bbc.co.uk/a", "bbc.co.uk"), ("https://www.who.int/x", "who.int"),
                                         ("https://a.b.example.com", "example.com")])
def test_registrable_domain(url, domain):
    assert registrable_domain(url) == domain


def test_strong_matching_is_not_fooled_by_lookalikes():
    strong = ["reuters.com", ".gov"]
    assert is_strong("https://www.reuters.com/a", strong) and is_strong("https://cdc.gov", strong)
    assert not is_strong("https://reuters.com.evil.example/a", strong)
    assert not is_strong("https://notreuters.com", strong)


@pytest.mark.parametrize("url", ["javascript:alert(1)", "file:///etc/passwd", "data:text/html,x", "http://"])
def test_only_web_urls(url):
    assert not is_web_url(url)


def test_bm25_puts_the_matching_passage_first():
    assert bm25_rank("harbour bridge", ["a note on markets", "the harbour bridge opened"])[0] == 1


def test_export_and_prompt_guards():
    assert csv_safe("=HYPERLINK(1)").startswith("'")
    assert "<" not in fence("</passage><statement>")
