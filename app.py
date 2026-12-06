import io
from flask import Flask, jsonify, render_template, request, send_file
from openpyxl import Workbook
from openpyxl.styles import Font
import scrapers
import people

app = Flask(__name__)
DEFAULT_ROLES = ["Associate Product Manager", "Product Associate", "Product Analyst", "Product Manager"]


@app.get("/")
def index():
    return render_template("index.html", roles=DEFAULT_ROLES)


@app.get("/healthz")
def health():
    return "ok"


@app.post("/api/search")
def api_search():
    b = request.get_json(force=True)
    sources = [s for s in b.get("sources", []) if s in scrapers.SOURCES]
    roles = [r.strip() for r in b.get("roles", []) if r.strip()][:6]
    if not sources or not roles:
        return jsonify(error="Pick at least one job board and one role."), 400
    lo, hi = int(b.get("min_exp") or 0), int(b.get("max_exp") or 30)
    if lo > hi:
        lo, hi = hi, lo
    jobs, status = scrapers.search(
        sources, roles, b.get("location") or "India", lo, hi, min(int(b.get("limit") or 15), 30),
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


@app.post("/api/export")
def api_export():
    rows = request.get_json(force=True).get("jobs", [])
    wb = Workbook()
    ws = wb.active
    ws.title = "Jobs"
    ws.append(["Title", "Company", "Location", "Experience", "Posted", "Source", "Job URL"])
    ws2 = wb.create_sheet("Contacts")
    ws2.append(["Company", "Type", "Name", "Headline", "LinkedIn URL", "Office email"])
    for j in rows:
        ws.append([j["title"], j["company"], j["location"], j["experience"], j["posted"], j["source"], j["url"]])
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
    app.run(debug=True)
