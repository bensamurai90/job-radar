"""Job-board scrapers. Each returns a list of job dicts and may raise on failure.
Boards change markup and block bots often, so every scraper is best-effort."""
import os
import re
import time
import random
import threading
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
    p = os.environ.get("SCRAPER_PROXY")  # optional: http://user:pass@host:port
    if p:
        s.proxies = {"http": p, "https": p}
    return s


def get(s, url, tries=3, **kw):
    """GET with backoff on rate limits (429) and temporary server errors."""
    for i in range(tries):
        r = s.get(url, **kw)
        if r.status_code not in (429, 502, 503):
            return r
        time.sleep(2 * (i + 1) + random.random())
    return r


def parse_exp(text):
    m = EXP_RE.search(text or "")
    if not m:
        return None, None
    lo = int(m.group(1))
    hi = int(m.group(2)) if m.group(2) else lo
    return lo, max(hi, lo)


def parse_exp_desc(text):
    """Years of experience from a long description: only matches near the word 'experience'."""
    for m in EXP_RE.finditer(text or ""):
        before = text[max(0, m.start() - 25): m.start()].lower()
        after = text[m.end(): m.end() + 40].lower()
        if "experience" in after or "experience" in before:
            return m.group(0), parse_exp(m.group(0))
    return None, (None, None)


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
def linkedin(role, loc, limit, min_exp=0, max_exp=30, **kw):
    s = session()
    base = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
    params = {"keywords": role, "location": loc, "f_TPR": "r2592000"}
    if max_exp <= 2:
        params["f_E"] = "1,2"      # internship + entry level
    elif max_exp <= 5:
        params["f_E"] = "2,3"      # entry + associate
    cards = []
    for start in range(0, max(limit, 10), 10):
        r = get(s, base, params={**params, "start": start}, timeout=20)
        if r.status_code != 200:
            if not cards:
                raise RuntimeError(f"HTTP {r.status_code}: LinkedIn is rate-limiting this server. Retry in a minute or set SCRAPER_PROXY")
            break
        found = BeautifulSoup(r.text, "html.parser").select("li")
        if not found:
            break
        cards += found
        if len(cards) >= limit:
            break
        time.sleep(1)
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
    # Read years of experience from the first few descriptions (slow and rate-limited, so capped)
    for j in jobs[:6]:
        if not j.get("_id"):
            continue
        try:
            d = get(s, f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{j['_id']}", tries=1, timeout=15)
            if d.status_code == 429:
                break
            body = BeautifulSoup(d.text, "html.parser").select_one(".show-more-less-html__markup")
            txt, (lo, hi) = parse_exp_desc(body.get_text(" ")) if body else (None, (None, None))
            if txt:
                j["experience"], j["exp_min"], j["exp_max"] = txt, lo, hi
        except Exception:
            pass
        time.sleep(0.8)
    return jobs


# ---------- Naukri (internal JSON API) ----------
def naukri(role, loc, limit, min_exp=0, max_exp=30, **kw):
    s = session()
    try:
        s.get("https://www.naukri.com/", timeout=10)  # pick up session cookies first
    except Exception:
        pass
    s.headers.update({"appid": "109", "systemid": "109", "clientid": "d3skt0p",
                      "gid": "LOCATION,INDUSTRY,EDUCATION,FAREA_ROLE", "Accept": "application/json",
                      "Content-Type": "application/json", "Referer": "https://www.naukri.com/"})
    slug = re.sub(r"[^a-z0-9]+", "-", role.lower()).strip("-")
    r = s.get("https://www.naukri.com/jobapi/v3/search", params={
        "noOfResults": min(limit, 50), "urlType": "search_by_keyword", "searchType": "adv",
        "keyword": role, "location": loc, "experience": (min_exp + max_exp) // 2, "pageNo": 1, "seoKey": f"{slug}-jobs", "src": "jobsearchDesk"}, timeout=20)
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
def foundit(role, loc, limit, min_exp=0, max_exp=30, **kw):
    s = session()
    s.headers.update({"Accept": "application/json", "Referer": "https://www.foundit.in/"})
    p = {"start": 0, "limit": min(limit, 25), "query": f'"{role}"', "locations": loc, "sort": 1}
    r = s.get("https://www.foundit.in/middleware/jobsearch", params={**p, "experienceRanges": f"{min_exp}~{max_exp}"}, timeout=20)
    if r.status_code != 200 or not find_jobs(r.json()):
        r = s.get("https://www.foundit.in/middleware/jobsearch", params=p, timeout=20)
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
def indeed(role, loc, limit, **kw):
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
LOCKS = {"linkedin": threading.Semaphore(1), "naukri": threading.Semaphore(2)}  # go gently with strict sites


def search(sources, roles, location, min_exp, max_exp, limit, exp_mode="within", include_unstated=True):
    tasks = [(s, r) for s in sources for r in roles]
    status = {s: {"count": 0, "error": None} for s in sources}

    def run(t):
        s, r = t
        lock = LOCKS.get(s)
        if lock:
            lock.acquire()
        try:
            return s, SOURCES[s](r, location, limit, min_exp=min_exp, max_exp=max_exp), None
        except Exception as e:
            return s, [], str(e)[:160]
        finally:
            if lock:
                lock.release()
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
                if lo is None:
                    if not include_unstated:
                        continue
                elif exp_mode == "overlap":
                    if hi < min_exp or lo > max_exp:
                        continue
                elif lo < min_exp or hi > max_exp:  # "within": whole required range must sit inside yours
                    continue
                seen.add(key)
                j.pop("_id", None)
                status[s]["count"] += 1
                jobs.append(j)
    return jobs, status
