"""Каталоги без мережі: запасний шлях і чищення анотацій."""
import httpx
import pytest

from app.modules.research.infrastructure.catalogs import CatalogDown, OpenCatalog, public

WORK = {"DOI": "10.1/x", "title": ["Intentions and purchases: a meta-analysis"], "issued": {"date-parts": [[2021, 3]]}, "container-title": ["Journal"], "is-referenced-by-count": 5,
        "abstract": "<jats:title>Abstract</jats:title><jats:p>People say &amp; do different things.</jats:p>", "updated-by": [{"type": "retraction"}], "funder": [{"name": "Fund"}]}


def catalog(openalex: int, crossref: int = 200, asked: list | None = None) -> OpenCatalog:
    def answer(request: httpx.Request) -> httpx.Response:
        if asked is not None:
            asked.append(request.url)
        if request.url.host == "api.openalex.org":
            return httpx.Response(openalex, json={"results": [{"doi": "https://doi.org/10.1/a", "display_name": "A", "abstract_inverted_index": {"deeds": [1], "Words": [0]}}]})
        return httpx.Response(crossref, json={"message": {"items": [WORK, {"DOI": "10.1/empty", "title": ["без анотації"]}]}})

    return OpenCatalog(httpx.Client(transport=httpx.MockTransport(answer)))


def test_openalex_goes_first():
    assert [w["abstract"] for w in catalog(200).search("words", None, 5)] == ["Words deeds"]


def test_crossref_takes_over():
    asked = []
    found = catalog(429, asked=asked).search("intentions, purchases", 2019, 5)
    assert len(found) == 1 and found[0]["abstract"] == "People say & do different things." and found[0]["review"] and found[0]["retracted"] and found[0]["year"] == 2021
    assert "from-pub-date:2019" in asked[1].params["filter"] and asked[1].params["query.bibliographic"]


def test_both_silent_is_not_an_empty_result():
    with pytest.raises(CatalogDown):
        catalog(503, 503).search("x", None, 5)


def test_inner_addresses_are_closed():
    assert not public("http://127.0.0.1/") and not public("file:///etc/passwd") and not public("http://10.0.0.5/x")
