"""Відкриті каталоги наукових праць. Шукає OpenAlex, а коли він не відповідає, то Crossref. Crossref же підтверджує, що праця існує і її не відкликано."""
import html
import ipaddress
import re
import socket
from typing import Protocol
from urllib.parse import quote, urlparse

import httpx

from app.shared.config import get_settings

AGENT = {"User-Agent": "research-client/1.0"}  # без назви проєкту й контактів
DOI = re.compile(r"10\.\d{4,9}/\S+")


class CatalogDown(Exception):
    """Каталог не відповів. Це не те саме, що «нічого не знайдено»."""


class Catalog(Protocol):
    def search(self, query: str, since: int | None, limit: int) -> list[dict]: ...
    def confirm(self, doi: str) -> dict | None: ...
    def page(self, url: str) -> str | None: ...


def _abstract(index: dict | None) -> str:
    """OpenAlex віддає анотацію як «слово → місця», складаємо назад."""
    if not index:
        return ""
    places = sorted((i, w) for w, xs in index.items() for i in xs)
    return " ".join(w for _, w in places)


def _plain(markup: str) -> str:
    """Анотація з Crossref приходить із тегами JATS і словом «Abstract» на початку."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", markup or ""))
    return re.sub(r"^\s*abstract\b[:.]?\s*", "", re.sub(r"\s+", " ", text), flags=re.I).strip()


def _retracted(m: dict) -> bool:
    return any("retract" in (u.get("type") or "") for u in m.get("update-to", []) + m.get("updated-by", []))


class OpenCatalog:
    def __init__(self, http: httpx.Client | None = None) -> None:
        self.http = http or httpx.Client(timeout=15, headers=AGENT, follow_redirects=True)

    def _get(self, url: str, **params) -> httpx.Response:
        try:
            r = self.http.get(url, params=params or None)
        except httpx.HTTPError as exc:
            raise CatalogDown(str(exc)) from exc
        if r.status_code >= 500 or r.status_code == 429:
            raise CatalogDown(f"HTTP {r.status_code}")
        return r

    def search(self, query, since, limit):
        try:
            return self._openalex(query, since, limit)
        except CatalogDown:
            return self._crossref(query, since, limit)  # впаде і цей — скажемо, що каталог не відповідає

    def _crossref(self, query, since, limit):
        only = "type:journal-article,has-abstract:true" + (f",from-pub-date:{since}" if since else "")
        r = self._get("https://api.crossref.org/works", **{"query.bibliographic": query, "filter": only, "rows": limit})
        if r.status_code != 200:
            raise CatalogDown(f"HTTP {r.status_code}")
        out = []
        for w in r.json().get("message", {}).get("items", []):
            title, text = _plain(" ".join(w.get("title") or [])), _plain(w.get("abstract", ""))
            if not w.get("DOI") or not text:
                continue
            year = (((w.get("issued") or {}).get("date-parts") or [[None]])[0] or [None])[0]
            out.append({"doi": w["DOI"], "title": title, "year": year, "venue": _plain(" ".join(w.get("container-title") or [])), "abstract": text[:3000], "retracted": _retracted(w),
                        "review": bool(re.search(r"meta-analy|systematic review|literature review", title, re.I)), "cited": w.get("is-referenced-by-count") or 0,
                        "funders": [f["name"] for f in w.get("funder") or [] if f.get("name")][:3]})
        return out

    def _openalex(self, query, since, limit):
        # коми й двокрапки в OpenAlex мають службове значення
        params = {"search": re.sub(r"[^\w\s-]", " ", query), "per-page": limit}
        if key := get_settings().openalex_api_key:
            params["api_key"] = key
        if since:
            params["filter"] = f"from_publication_date:{since}-01-01"
        r = self._get("https://api.openalex.org/works", **params)
        if r.status_code != 200:
            raise CatalogDown(f"HTTP {r.status_code}")
        out = []
        for w in r.json().get("results", []):
            doi = (w.get("doi") or "").removeprefix("https://doi.org/")
            text = _abstract(w.get("abstract_inverted_index"))
            if doi and text:
                place = ((w.get("primary_location") or {}).get("source") or {}).get("display_name") or ""
                out.append({"doi": doi, "title": w.get("display_name") or "", "year": w.get("publication_year"), "venue": place, "abstract": text[:3000],
                            "retracted": bool(w.get("is_retracted")), "review": w.get("type") == "review", "cited": w.get("cited_by_count") or 0,
                            "funders": [f.get("display_name") or f.get("funder_display_name") for f in (w.get("funders") or w.get("grants") or [])][:3]})
        return out

    def confirm(self, doi):
        r = self._get(f"https://api.crossref.org/works/{quote(doi, safe='/')}")
        if r.status_code != 200:
            return None
        m = r.json().get("message", {})
        return {"title": " ".join(m.get("title") or []), "retracted": _retracted(m)}

    def page(self, url):
        """Текст сторінки. Адресу дала модель, тому внутрішню мережу не відкриваємо."""
        if not public(url):
            return None
        try:
            r = self.http.get(url, follow_redirects=False)
        except httpx.HTTPError:
            return None
        if r.status_code != 200 or "html" not in r.headers.get("content-type", ""):
            return None
        text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", r.text[:2_000_000])
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))


def public(url: str) -> bool:
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        return False
    try:
        return all(ipaddress.ip_address(info[4][0]).is_global for info in socket.getaddrinfo(u.hostname, None))
    except (OSError, ValueError):
        return False


class OfflineCatalog:
    """Дві справжні праці з переказаною змістом анотацією: щоб екрани й тести працювали без мережі."""

    WORKS = [
        {"doi": "10.1016/j.ijforecast.2007.05.015", "title": "When do purchase intentions predict sales?", "year": 2007, "venue": "International Journal of Forecasting",
         "abstract": "Purchase intentions predict sales better for existing products than for new ones. The link is also stronger for durable goods and for specific brands.",
         "retracted": False, "review": True, "cited": 0, "funders": [], "words": ("intention", "purchase", "buy", "sales"), "stance": "contradicts", "measured": "deeds"},
        {"doi": "10.1007/s11747-019-00666-6", "title": "Accurately measuring willingness to pay for consumer goods: a meta-analysis of the hypothetical bias", "year": 2020,
         "venue": "Journal of the Academy of Marketing Science",
         "abstract": "On average, people overstate the price they are willing to pay for consumer goods by 21 percent when nothing is at stake.",
         "retracted": False, "review": True, "cited": 0, "funders": [], "words": ("price", "pay", "willingness"), "stance": "contradicts", "measured": "deeds"},
    ]

    def search(self, query, since, limit):
        low = query.lower()
        found = [w for w in self.WORKS if any(x in low for x in w["words"]) and (not since or w["year"] >= since)]
        return [{k: v for k, v in w.items() if k not in ("words", "stance", "measured")} for w in found][:limit]

    def confirm(self, doi):
        w = next((w for w in self.WORKS if w["doi"] == doi), None)
        return {"title": w["title"], "retracted": w["retracted"]} if w else None

    def page(self, url):
        return None
