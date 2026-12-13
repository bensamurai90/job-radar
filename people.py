"""Finds publicly indexed LinkedIn profiles through a search engine. Never logs in to LinkedIn.
Set SERPAPI_KEY (serpapi.com) or SERPER_API_KEY (serper.dev) on Render for reliable results; without it the free
DuckDuckGo fallback is used, which cloud servers are often blocked from.
Emails are never guessed: 'Unavailable' unless the public snippet itself shows one."""
import logging
import os
import re
import urllib.parse as up
import requests
from bs4 import BeautifulSoup

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
log = logging.getLogger("people")
HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"}


class SearchError(Exception):
    pass


def _check(r, provider):
    """Raise with the provider's own error message. Never include r.url: SerpApi puts the API key in the URL."""
    try:
        body = r.json()
    except ValueError:
        body = {}
    msg = body.get("error") or body.get("message") if isinstance(body, dict) else None
    if r.status_code != 200 or msg:
        raise SearchError(f"{provider} HTTP {r.status_code}: {str(msg or 'no details')[:160]}")


def _serper(query):
    r = requests.post("https://google.serper.dev/search", timeout=20,
                      headers={"X-API-KEY": os.environ["SERPER_API_KEY"], "Content-Type": "application/json"},
                      json={"q": query, "num": 20, "gl": "in"})
    _check(r, "Serper")
    return [(x.get("title", ""), x.get("link", ""), x.get("snippet", "")) for x in r.json().get("organic", [])]


def _serpapi(query):
    r = requests.get("https://serpapi.com/search.json", timeout=25,
                     params={"engine": "google", "q": query, "num": 20, "gl": "in", "api_key": os.environ["SERPAPI_KEY"]})
    _check(r, "SerpApi")
    return [(x.get("title", ""), x.get("link", ""), x.get("snippet", "")) for x in r.json().get("organic_results", [])]


def _ddg(query):
    r = requests.post("https://html.duckduckgo.com/html/", data={"q": query}, headers=HDR, timeout=(5, 10))
    rows = []
    for res in BeautifulSoup(r.text, "html.parser").select(".result"):
        a = res.select_one("a.result__a")
        if not a:
            continue
        href = a.get("href", "")
        if "uddg=" in href:
            href = up.unquote(href.split("uddg=")[1].split("&")[0])
        sn = res.select_one(".result__snippet")
        rows.append((a.get_text(" "), href, sn.get_text(" ") if sn else ""))
    return rows


def _people(rows, n):
    out, seen = [], set()
    for title, href, snip in rows:
        href = href.split("?")[0]
        if "linkedin.com/in/" not in href or href in seen:
            continue
        seen.add(href)
        parts = [p.strip() for p in re.split(r" [-–|] ", title) if p.strip() and p.strip() != "LinkedIn"]
        em = EMAIL_RE.search(snip)
        out.append({"name": parts[0] if parts else "Unavailable",
                    "headline": parts[1] if len(parts) > 1 else "Unavailable",
                    "linkedin": href, "email": em.group(0) if em else "Unavailable"})
        if len(out) >= n:
            break
    return out


def _search(query, n):
    if os.environ.get("SERPAPI_KEY"):
        rows = _serpapi(query)
    elif os.environ.get("SERPER_API_KEY"):
        rows = _serper(query)
    else:
        rows = _ddg(query)
    return _people(rows, n)


def find(company):
    q = up.quote(company)
    res = {"recruiters": [], "managers": [], "note": None, "search_links": {
        "recruiters": f"https://www.linkedin.com/search/results/people/?keywords={q}%20recruiter",
        "managers": f"https://www.linkedin.com/search/results/people/?keywords={q}%20senior%20product%20manager"}}
    try:
        res["recruiters"] = _search(f'site:linkedin.com/in "{company}" (recruiter OR "talent acquisition")', 5)
        res["managers"] = _search(f'site:linkedin.com/in "{company}" ("senior product manager" OR "group product manager" OR "head of product" OR "director of product")', 5)
    except SearchError as e:
        log.warning("People search for %r failed: %s", company, e)
        res["note"] = f"Profile search failed ({e}). Use the LinkedIn links below in the meantime."
    except Exception as e:
        log.warning("People search for %r failed: %s", company, type(e).__name__)
        res["note"] = ("Profile search is unavailable from this server right now. "
                       "Use the LinkedIn links below in the meantime.")
    return res
