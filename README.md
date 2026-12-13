# Job Radar

Flask app that searches Associate Product Manager, Product Associate, Product Analyst and Product Manager openings on LinkedIn and Foundit, with filters for role, location and years of experience. Results are sorted newest first. For each company it finds 5 recruiters and 5 product leads (public LinkedIn profile URLs) and exports everything to Excel. An AI ATS analyser scores your resume against any job in the results.

## Run locally
```
pip install -r requirements.txt
cp .env.example .env   # then put your OpenRouter key in .env
python app.py          # http://127.0.0.1:5000
```

## Deploy on Render
1. Push this folder to a GitHub repo. `.env` is git-ignored: never commit your key.
2. Render dashboard: New > Blueprint, pick the repo. `render.yaml` sets everything up and asks for `OPENROUTER_API_KEY`.
   (Or New > Web Service with build `pip install -r requirements.txt` and start `gunicorn app:app --workers 1 --threads 8 --timeout 180`, then add the env vars below.)
3. The free plan sleeps after inactivity, so the first request can take about a minute.

## How results are counted
"Number of results" (10/20/30/40) is the **total** number of jobs shown, across all selected roles and boards, after the experience filter and de-duplication. Slots are shared fairly between roles: each round takes the next-newest job from every role in turn, and a role that runs out of matches leaves its slots to the others. The final list is sorted newest to oldest; jobs with no readable posting date go last. You may see fewer than the number picked when not enough jobs match.

## ATS analyser
Pick a job from the results (or click **ATS check** on a job card), check the fetched job description (paste it if it couldn't be fetched), upload a PDF, DOCX or TXT resume and click **Analyse**. The result is only the ATS score (X/100) and 3-5 pointers on what to change in the resume for that job.

Score = 40% keyword coverage + 20% skills + 20% experience + 10% education + 10% formatting.
- The model (OpenRouter, `OPENROUTER_MODEL`) rates skills, experience, education and formatting, and lists JD keywords.
- The server re-checks every keyword against your resume text and computes keyword coverage and the weighted total itself.
- Guardrails: the prompt treats the resume and JD as data (instructions inside them are ignored), the server returns only the score and pointers, and pointers are capped at 5, stripped of off-topic advice (cover letters, interviews, salary), and never tell you to claim skills your resume doesn't show.
- Scanned (image-only) PDFs can't be read. Use a text-based PDF or DOCX.
- The resume is sent to OpenRouter for scoring and is not stored by this app.

## Limits
- LinkedIn jobs use public guest endpoints (no login) and work most reliably.
- Foundit may block cloud IPs. The UI shows per-board status. A residential proxy (`SCRAPER_PROXY`) helps.
- Contacts come from publicly indexed LinkedIn profiles via a search engine. LinkedIn does not publish office emails, so email shows "Unavailable" unless one appears in the public snippet. Emails are never guessed.
- Scraping may violate the boards' terms of service. Use for personal job hunting at low volume.

## Environment variables (Render > Environment, or `.env` locally)
- `OPENROUTER_API_KEY` (required for ATS): key from openrouter.ai/settings/keys.
- `OPENROUTER_MODEL`: defaults to `nvidia/nemotron-3.5-super-vl`.
- `SERPAPI_KEY`: key from serpapi.com (checked first for contact lookup).
- `SERPER_API_KEY`: free key from serper.dev. Enables reliable recruiter and manager profile lookup.
- `SCRAPER_PROXY`: `http://user:pass@host:port` of a residential proxy.
