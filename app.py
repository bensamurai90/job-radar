import io
import os
from dotenv import load_dotenv

load_dotenv()  # reads OPENROUTER_API_KEY etc. from a local .env file if present (Render uses its Environment tab)

from flask import Flask, jsonify, render_template, request, send_file
from openpyxl import Workbook
from openpyxl.styles import Font
import scrapers
import people
import ats
import roles as role_rules

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB resume uploads
RESULT_OPTIONS = (10, 20, 30, 40)
DEFAULT_ROLES = ["Associate Product Manager", "Product Associate", "Product Analyst", "Product Manager"]


@app.get("/")
def index():
    return render_template("index.html", roles=DEFAULT_ROLES, role_rules=role_rules.client_rules(),
                           role_suggestions=role_rules.SUGGESTED_ROLES)


@app.get("/healthz")
def health():
    return "ok"


@app.post("/api/search")
def api_search():
    b = request.get_json(force=True)
    sources = [s for s in b.get("sources", []) if s in scrapers.SOURCES]
    roles = []
    for r in [r for r in b.get("roles", []) if isinstance(r, str) and r.strip()][:6]:
        clean, why = role_rules.validate_role(r)
        if why:
            return jsonify(error=f"“{r.strip()[:60]}”: {why}"), 400
        roles.append(clean)
    if not sources or not roles:
        return jsonify(error="Pick at least one job board and one role."), 400
    lo, hi = int(b.get("min_exp") or 0), int(b.get("max_exp") or 30)
    if lo > hi:
        lo, hi = hi, lo
    limit = int(b.get("limit") or 20)
    limit = limit if limit in RESULT_OPTIONS else 20
    jobs, status = scrapers.search(
        sources, roles, b.get("location") or "India", lo, hi, limit,
        b.get("exp_mode", "within"), bool(b.get("include_unstated", True)))
    return jsonify(jobs=jobs, status=status)


@app.get("/api/people")
def api_people():
    company = request.args.get("company", "").strip()
    if not company:
        return jsonify(error="company required"), 400
    try:
        return jsonify(people.find(company))
    except Exception as e:
        return jsonify(error=str(e)[:160]), 502


@app.get("/api/jd")
def api_jd():
    url = request.args.get("url", "").strip()
    if not url.startswith("http"):
        return jsonify(error="job url required"), 400
    try:
        return jsonify(description=ats.job_description(url))
    except ats.ATSError as e:
        return jsonify(error=str(e)), 502
    except Exception:
        return jsonify(error="Couldn't fetch this job description. Paste it into the box instead."), 502


@app.post("/api/ats")
def api_ats():
    f = request.files.get("resume")
    if not f or not f.filename:
        return jsonify(error="Upload your resume first."), 400
    try:
        resume = ats.resume_text(f.filename, f.read())
        return jsonify(ats.analyse(resume, request.form.get("jd", ""),
                                   request.form.get("title", ""), request.form.get("company", "")))
    except ats.ATSError as e:
        return jsonify(error=str(e)), 422
    except Exception as e:
        app.logger.exception("ATS analysis failed")
        return jsonify(error="ATS analysis failed unexpectedly. Try again."), 500


@app.errorhandler(413)
def too_large(_):
    return jsonify(error="That file is over 5 MB. Upload a smaller resume."), 413


@app.post("/api/export")
def api_export():
    rows = request.get_json(force=True).get("jobs", [])
    wb = Workbook()
    ws = wb.active
    ws.title = "Jobs"
    ws.append(["Title", "Company", "Location", "Experience", "Posted", "Source", "Searched role", "Job URL"])
    ws2 = wb.create_sheet("Contacts")
    ws2.append(["Company", "Type", "Name", "Headline", "LinkedIn URL", "Office email"])
    for j in rows:
        ws.append([j["title"], j["company"], j["location"], j["experience"], j["posted"], j["source"],
                   j.get("role", ""), j["url"]])
        for kind in ("recruiters", "managers"):
            for p in (j.get("contacts") or {}).get(kind, []):
                ws2.append([j["company"], kind[:-1].title(), p["name"], p["headline"], p["linkedin"], p["email"]])
    for sheet in (ws, ws2):
        for c in sheet[1]:
            c.font = Font(bold=True)
        sheet.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="pm_jobs.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
