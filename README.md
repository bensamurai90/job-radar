# Job Radar

Flask app that searches Associate Product Manager, Product Associate, Product Analyst and Product Manager openings on LinkedIn, Naukri, Foundit and Indeed, with filters for role, location and years of experience. For each company it finds 5 recruiters and 5 product leads (public LinkedIn profile URLs) and exports everything to Excel.

## Run locally
```
pip install -r requirements.txt
python app.py        # http://127.0.0.1:5000
```

## Deploy on Render
1. Push this folder to a GitHub repo.
2. Render dashboard: New > Blueprint, pick the repo. `render.yaml` sets everything up.
   (Or New > Web Service with build `pip install -r requirements.txt` and start `gunicorn app:app --workers 1 --threads 8 --timeout 180`.)
3. The free plan sleeps after inactivity, so the first request can take about a minute.

## Limits
- LinkedIn jobs use public guest endpoints (no login) and work most reliably.
- Naukri, Foundit and Indeed often block cloud IPs. The UI shows per-board status. A residential proxy or paid scraping API fixes this.
- Contacts come from publicly indexed LinkedIn profiles via DuckDuckGo. LinkedIn does not publish office emails, so email shows "Unavailable" unless one appears in the public snippet. Emails are never guessed.
- Scraping may violate the boards' terms of service. Use for personal job hunting at low volume.

## Optional environment variables (Render > Environment)
- `SERPAPI_KEY`: key from serpapi.com (checked first).
- `SERPER_API_KEY`: free key from serper.dev. Enables reliable recruiter and manager profile lookup.
- `SCRAPER_PROXY`: `http://user:pass@host:port` of a residential proxy. Helps Naukri and Indeed, which block cloud IPs.
