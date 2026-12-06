"""Job-board scrapers. Each returns a list of job dicts and may raise on failure.
Boards change markup and block bots often, so every scraper is best-effort."""
import re
import random
import requests
from bs4 import BeautifulSoup
from concurrent.futures import ThreadPoolExecutor

UAS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]
EXP_RE = re.compile(r"(\d{1,2})\s*(?:\+|-|–|to)?\s*(\d{1,2})?\s*\+?\s*(?:years|yrs|year)", re.I)


def session():
    s = requests.Session()
    s.headers.update({"User-Agent": random.choice(UAS), "Accept-Language": "en-IN,en;q=0.9"})
    return s


def parse_exp(text):
    m = EXP_RE.search(text or "")
    if not m:
        return None, None
    lo = int(m.group(1))
    hi = int(m.group(2)) if m.group(2) else lo
    return lo, max(hi, lo)


def job(title, company, location, exp_text, posted, url, source):
    lo, hi = parse_exp(exp_text)
    return {
        "title": (title or "").strip(), "company": (company or "").strip(),
        "location": (location or "").strip(),
        "experience": (exp_text or "").strip() or "Not stated",
        "exp_min": lo, "exp_max": hi, "posted": posted or "", "url": url, "source": source,
    }


def find_jobs(obj, out=None):
    """Walk any JSON and collect dicts that look like job postings."""
    out = [] if out is None else out
    if isinstance(obj, dict):
        if obj.get("title") and obj.get("companyName"):
            out.append(obj)
        for v in obj.values():
            find_jobs(v, out)
    elif isinstance(obj, list):
        for v in obj:
            find_jobs(v, out)
    return out


# ---------- LinkedIn (public guest endpoints, no login) ----------
def linkedin(role, loc, limit):
    s = session()
    base = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
    cards = []
    for start in range(0, max(limit, 10), 10):
        r = s.get(base, params={"keywords": role, "location": loc, "start": start, "f_TPR": "r2592000"}, timeout=20)
        if r.status_code != 200:
            if not cards:
                raise RuntimeError(f"HTTP {r.status_code}")
            break
        soup = BeautifulSoup(r.text, "html.parser")
        found = soup.select("li")
        if not found:
            break
        cards += found
        if len(cards) >= limit:
            break
    jobs = []
    for c in cards[:limit]:
        a = c.select_one("a.base-card__full-link")
        t = c.select_one(".base-search-card__title")
        if not (a and t):
            continue
        co = c.select_one(".base-search-card__subtitle")
        lc = c.select_one(".job-search-card__location")
        tm = c.select_one("time")
        j = job(t.text, co.text if co else "", lc.text if lc else "", "", tm.get("datetime") if tm else "",
                a["href"].split("?")[0], "LinkedIn")
        m = re.search(r"(\d{6,})$", j["url"])
        j["_id"] = m.group(1) if m else None
        jobs.append(j)

    def enrich(j):  # read experience from the job description
        if not j.get("_id"):
            return
        try:
            d = session().get(f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{j['_id']}", timeout=15)
            body = BeautifulSoup(d.text, "html.parser").select_one(".show-more-less-html__markup")
            txt = body.get_text(" ") if body else ""
            m = EXP_RE.search(txt)
            if m:
                j["experience"] = m.group(0)
                j["exp_min"], j["exp_max"] = parse_exp(m.group(0))
        except Exception:
            pass
    with ThreadPoolExecutor(5) as ex:
        list(ex.map(enrich, jobs))
    return jobs


# ---------- Naukri (internal JSON API) ----------
def naukri(role, loc, limit):
    s = session()
    s.headers.update({"appid": "109", "systemid": "109", "Accept": "application/json",
                      "Referer": "https://www.naukri.com/"})
    slug = re.sub(r"[^a-z0-9]+", "-", role.lower()).strip("-")
    r = s.get("https://www.naukri.com/jobapi/v3/search", params={
        "noOfResults": min(limit, 50), "urlType": "search_by_keyword", "searchType": "adv",
        "keyword": role, "location": loc, "pageNo": 1, "seoKey": f"{slug}-jobs", "src": "jobsearchDesk"}, timeout=20)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code} (Naukri blocks many cloud IPs)")
    out = []
    for d in r.json().get("jobDetails", [])[:limit]:
        ph = {p.get("type"): p.get("label") for p in d.get("placeholders", [])}
        url = d.get("jdURL", "")
        url = url if url.startswith("http") else "https://www.naukri.com" + url
        out.append(job(d.get("title"), d.get("companyName"), ph.get("location"), ph.get("experience"),
                       d.get("footerPlaceholderLabel"), url, "Naukri"))
    return out


# ---------- Foundit (JSON API) ----------
def foundit(role, loc, limit):
    s = session()
    s.headers.update({"Accept": "application/json", "Referer": "https://www.foundit.in/"})
    r = s.get("https://www.foundit.in/middleware/jobsearch", params={
        "start": 0, "limit": min(limit, 25), "query": f'"{role}"', "locations": loc, "sort": 1}, timeout=20)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}")
    out = []
    for d in find_jobs(r.json())[:limit]:
        exp = d.get("exp") or d.get("experience") or ""
        if isinstance(exp, dict):
            exp = f"{exp.get('minimum', '')}-{exp.get('maximum', '')} years"
        locs = d.get("locations") or d.get("location") or ""
        if isinstance(locs, list):
            locs = ", ".join(x if isinstance(x, str) else x.get("city", "") for x in locs)
        url = d.get("seoJdUrl") or d.get("jobUrl") or ""
        url = url if url.startswith("http") else "https://www.foundit.in" + url
        out.append(job(d.get("title"), d.get("companyName"), locs, str(exp), d.get("postedAt") or "", url, "Foundit"))
    return out


# ---------- Indeed (HTML; often blocked by Cloudflare) ----------
def indeed(role, loc, limit):
    r = session().get("https://in.indeed.com/jobs", params={"q": role, "l": loc, "fromage": 30}, timeout=20)
    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code} (Indeed blocks bots; try a proxy)")
    soup = BeautifulSoup(r.text, "html.parser")
    out = []
    for c in soup.select("div.job_seen_beacon")[:limit]:
        t = c.select_one("h2 span[title], h2 a span")
        a = c.select_one("a[data-jk]")
        co = c.select_one("[data-testid=company-name]")
        lc = c.select_one("[data-testid=text-layout]")
        if not (t and a):
            continue
        snippet = c.get_text(" ")
        m = EXP_RE.search(snippet)
        out.append(job(t.get_text(), co.text if co else "", lc.text if lc else "", m.group(0) if m else "",
                       "", "https://in.indeed.com/viewjob?jk=" + a["data-jk"], "Indeed"))
    return out


SOURCES = {"linkedin": linkedin, "naukri": naukri, "foundit": foundit, "indeed": indeed}


def search(sources, roles, location, min_exp, max_exp, limit):
    tasks = [(s, r) for s in sources for r in roles]
    status = {s: {"count": 0, "error": None} for s in sources}

    def run(t):
        s, r = t
        try:
            return s, SOURCES[s](r, location, limit), None
        except Exception as e:
            return s, [], str(e)[:140]
    jobs, seen = [], set()
    with ThreadPoolExecutor(6) as ex:
        for s, res, err in ex.map(run, tasks):
            if err:
                status[s]["error"] = err
            for j in res:
                key = (j["title"].lower(), j["company"].lower(), j["location"].lower())
                if key in seen or not j["title"]:
                    continue
                lo, hi = j["exp_min"], j["exp_max"]
                if lo is not None and (hi < min_exp or lo > max_exp):
                    continue  # experience stated and outside your range
                seen.add(key)
                j.pop("_id", None)
                status[s]["count"] += 1
                jobs.append(j)
    return jobs, status
