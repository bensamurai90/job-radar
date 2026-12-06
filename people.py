"""Finds publicly indexed LinkedIn profiles via a web search engine.
Does NOT log in to LinkedIn. Emails are never guessed: they are 'Unavailable' unless
the public snippet itself contains one."""
import re
import urllib.parse as up
import requests
from bs4 import BeautifulSoup

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"}


def _ddg(query, n):
    r = requests.post("https://html.duckduckgo.com/html/", data={"q": query}, headers=HDR, timeout=20)
    soup = BeautifulSoup(r.text, "html.parser")
    out, seen = [], set()
    for res in soup.select(".result"):
        a = res.select_one("a.result__a")
        if not a:
            continue
        href = a.get("href", "")
        if "uddg=" in href:
            href = up.unquote(href.split("uddg=")[1].split("&")[0])
        if "linkedin.com/in/" not in href:
            continue
        href = href.split("?")[0]
        if href in seen:
            continue
        seen.add(href)
        title = a.get_text(" ")
        snip = res.select_one(".result__snippet")
        snip = snip.get_text(" ") if snip else ""
        parts = [p.strip() for p in re.split(r" [-–|] ", title)]
        em = EMAIL_RE.search(snip)
        out.append({"name": parts[0] if parts else "Unavailable",
                    "headline": parts[1] if len(parts) > 1 else "Unavailable",
                    "linkedin": href, "email": em.group(0) if em else "Unavailable"})
        if len(out) >= n:
            break
    return out


def find(company):
    rq = f'site:linkedin.com/in "{company}" (recruiter OR "talent acquisition" OR "technical recruiter")'
    mq = f'site:linkedin.com/in "{company}" ("senior product manager" OR "group product manager" OR "head of product" OR "director of product")'
    q = up.quote(company)
    return {
        "recruiters": _ddg(rq, 5),
        "managers": _ddg(mq, 5),
        "search_links": {
            "recruiters": f"https://www.linkedin.com/search/results/people/?keywords={q}%20recruiter",
            "managers": f"https://www.linkedin.com/search/results/people/?keywords={q}%20senior%20product%20manager",
        },
    }
