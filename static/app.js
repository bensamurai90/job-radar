const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
let currentJobs = [];
const toast = (msg) => { const el = $('#toast'); el.textContent = msg; el.classList.add('show'); setTimeout(() => el.classList.remove('show'), 3200); };

// ---------- Roles ----------
$('#addRole').addEventListener('click', addRole);
$('#customRole').addEventListener('keydown', e => { if (e.key === 'Enter') { e.preventDefault(); addRole(); } });
// Mirrors roles.py: a custom role must look like a job title (the server re-checks every search).
function validateRole(raw) {
  const R = window.ROLE_RULES; const role = (raw || '').replace(/\s+/g, ' ').trim();
  if (!R) return { role };
  if (role.length < 2) return { error: 'Job title is too short.' };
  if (role.length > R.maxLen) return { error: `Keep job titles under ${R.maxLen} characters.` };
  if (!new RegExp(R.allowed).test(role)) return { error: 'Use letters, numbers and normal job-title punctuation only.' };
  if (role.split(' ').length > R.maxWords) return { error: `Keep job titles to ${R.maxWords} words or fewer.` };
  const words = role.toLowerCase().match(/[a-z0-9]+/g) || [];
  const sing = w => (w.length > 3 && w.endsWith('s') && !w.endsWith('ss')) ? w.slice(0, -1) : w;
  const has = (set, w) => set.includes(w) || set.includes(sing(w));
  if (words.some(w => has(R.blocked, w))) return { error: "That isn't a job title we can search for." };
  if (!words.some(w => has(R.roleWords, w))) return { error: "That doesn't look like a job title. Include a role word such as Manager, Analyst, Engineer, Designer, Associate or Intern." };
  return { role };
}
function addRole() {
  const input = $('#customRole');
  if (!input.value.trim()) return;
  const verdict = validateRole(input.value);
  if (verdict.error) { toast(verdict.error); input.focus(); return; }
  const value = verdict.role;
  if ($$('#roleOptions input').some(x => x.value.toLowerCase() === value.toLowerCase())) { toast('That role is already in your search.'); return; }
  const label = document.createElement('label'); label.className = 'check-card';
  const check = document.createElement('input'); check.type = 'checkbox'; check.value = value; check.checked = true;
  const tick = document.createElement('span'); tick.className = 'fake-check'; tick.textContent = '✓';
  const text = document.createElement('span'); text.textContent = value;
  label.append(check, tick, text); $('#roleOptions').append(label); input.value = '';
}
function selected(selector) { return $$(selector).filter(x => x.checked).map(x => x.value); }
function esc(s = '') { return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c])); }
function niceDate(s) {
  if (!s) return 'Date not listed';
  const d = /^\d{4}-\d{2}-\d{2}$/.test(s) ? new Date(s + 'T00:00:00') : new Date(s);
  return isNaN(d) ? s : d.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' });
}

// ---------- Search ----------
$('#searchBtn').addEventListener('click', runSearch);
async function runSearch() {
  const roles = selected('#roleOptions input'), sources = selected('.source-card input');
  if (!roles.length || !sources.length) { toast('Choose at least one role and one job board.'); return; }
  const min = Number($('#minExp').value || 0), max = Number($('#maxExp').value || 0);
  if (min > max) { toast('Minimum experience cannot exceed maximum.'); return; }
  const limit = Number($('#limit').value);
  const payload = { roles, sources, location: $('#location').value.trim() || 'India', min_exp: min, max_exp: max, limit, exp_mode: $('#expMode').value, include_unstated: $('#includeUnstated').checked };
  $('#loadingState').hidden = false; $('#emptyState').hidden = true; $('#jobList').innerHTML = ''; $('#statusStrip').hidden = true;
  $('#searchBtn').disabled = true; $('#searchBtn').innerHTML = '<span class="button-icon">◌</span> Searching…';
  $('#resultsSubtitle').textContent = 'Searching selected job boards…';
  try {
    const res = await fetch('/api/search', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Search failed');
    currentJobs = data.jobs || [];
    renderStatus(data.status || {}); renderJobs(currentJobs); fillAtsJobs();
    $('#resultCount').textContent = currentJobs.length;
    $('#resultsSubtitle').textContent = currentJobs.length
      ? `${currentJobs.length} of up to ${limit} jobs in ${payload.location}, newest first${currentJobs.length < limit ? ' (fewer matched your filters)' : ''}.`
      : 'No matching jobs found. Try broadening your filters.';
    $('#exportBtn').disabled = !currentJobs.length;
    $('#results').scrollIntoView({ behavior: 'smooth', block: 'start' });
  } catch (e) {
    toast(e.message || 'Something went wrong.');
    $('#resultsSubtitle').textContent = 'Search could not be completed.'; $('#emptyState').hidden = false;
  } finally {
    $('#loadingState').hidden = true; $('#searchBtn').disabled = false;
    $('#searchBtn').innerHTML = '<span class="button-icon">⌕</span> Find opportunities <span class="button-arrow">→</span>';
  }
}
function renderStatus(status) {
  const strip = $('#statusStrip');
  strip.innerHTML = Object.entries(status).map(([name, s]) => `<span class="status-chip ${s.error && !s.count ? 'error' : ''}"><b>${esc(name[0].toUpperCase() + name.slice(1))}</b> · ${s.error && !s.count ? 'Unavailable' : `${s.count} shown`}${s.error ? ' — ' + esc(s.error) : ''}</span>`).join('');
  strip.hidden = !Object.keys(status).length;
}
function renderJobs(jobs) {
  const list = $('#jobList'); list.innerHTML = ''; $('#emptyState').hidden = jobs.length > 0;
  jobs.forEach((j, i) => {
    const card = document.createElement('article'); card.className = 'job-card'; card.dataset.index = i;
    card.innerHTML = `<div><a class="job-title" href="${esc(j.url)}" target="_blank" rel="noopener">${esc(j.title || 'Untitled role')}</a><div class="job-company">${esc(j.company || 'Company not listed')}</div><div class="job-meta"><span class="meta-tag">⌖ ${esc(j.location || 'Location not listed')}</span><span class="meta-tag">◷ ${esc(j.experience || 'Not stated')}</span><span class="meta-tag">${esc(niceDate(j.posted))}</span><span class="meta-tag source-tag">${esc(j.source || 'Job board')}</span>${j.role ? `<span class="meta-tag">⌕ ${esc(j.role)}</span>` : ''}</div></div><div class="job-actions"><button class="ats-btn" data-index="${i}">◎ ATS check</button><button class="people-btn" data-company="${esc(j.company || '')}">♧ Find people</button><a class="view-job" href="${esc(j.url)}" target="_blank" rel="noopener">View job ↗</a></div>`;
    list.append(card);
  });
}

// ---------- People ----------
$('#jobList').addEventListener('click', async e => {
  const atsBtn = e.target.closest('.ats-btn');
  if (atsBtn) { selectAtsJob(atsBtn.dataset.index); $('#ats').scrollIntoView({ behavior: 'smooth', block: 'start' }); return; }
  const btn = e.target.closest('.people-btn'); if (!btn) return;
  const card = btn.closest('.job-card'); let panel = $('.people-panel', card);
  if (panel) { panel.remove(); return; }
  btn.disabled = true; btn.textContent = 'Searching…';
  try {
    const r = await fetch('/api/people?company=' + encodeURIComponent(btn.dataset.company));
    const data = await r.json(); if (!r.ok) throw new Error(data.error || 'Could not find contacts');
    panel = document.createElement('div'); panel.className = 'people-panel';
    const render = (title, arr) => `<div><h4>${title}</h4>${(arr || []).length ? arr.map(p => `<div class="person"><a href="${esc(p.linkedin)}" target="_blank" rel="noopener">${esc(p.name)}</a><small>${esc(p.headline)} · ${esc(p.email)}</small></div>`).join('') : '<div class="person">No public profiles found.</div>'}</div>`;
    panel.innerHTML = `<div class="people-columns">${render('RECRUITERS', data.recruiters)}${render('PRODUCT LEADERS', data.managers)}</div>${data.note ? `<p class="field-hint">${esc(data.note)}</p>` : ''}${data.search_links ? `<p class="field-hint people-links">Search LinkedIn yourself: <a href="${esc(data.search_links.recruiters)}" target="_blank" rel="noopener">recruiters ↗</a> · <a href="${esc(data.search_links.managers)}" target="_blank" rel="noopener">product leaders ↗</a></p>` : ''}`;
    card.append(panel);
  } catch (err) { toast(err.message); }
  finally { btn.disabled = false; btn.textContent = '♧ Find people'; }
});

// ---------- Export ----------
$('#exportBtn').addEventListener('click', async () => {
  if (!currentJobs.length) return;
  const btn = $('#exportBtn'); btn.disabled = true;
  try {
    const r = await fetch('/api/export', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ jobs: currentJobs }) });
    if (!r.ok) throw new Error('Export failed');
    const blob = await r.blob(), url = URL.createObjectURL(blob), a = document.createElement('a');
    a.href = url; a.download = 'job_radar_results.xlsx'; a.click(); URL.revokeObjectURL(url); toast('Your Excel export is ready.');
  } catch (e) { toast(e.message); } finally { btn.disabled = false; }
});

// ---------- ATS analyser ----------
let jdRequest = 0;
const OTHER_JOB = { title: 'Custom job', company: '', source: 'Other', url: '' };
const DEFAULT_JD_HINT = 'Pick a job: LinkedIn descriptions are fetched automatically. For Foundit jobs, or "Other", paste the description yourself.';
function fillAtsJobs() {
  const sel = $('#atsJob');
  sel.innerHTML = (currentJobs.length ? '<option value="">Select a job posting…</option>' : '<option value="">Run a search to pick a job, or choose Other</option>')
    + currentJobs.map((j, i) => `<option value="${i}">${esc(j.title)} — ${esc(j.company || 'Company not listed')} (${esc(j.source)}, ${esc(niceDate(j.posted))}${isFoundit(j) ? ' · paste JD' : ''})</option>`).join('')
    + '<option value="other">Other — paste any job description</option>';
  $('#atsJd').value = ''; $('#atsJd').placeholder = 'Pick a job posting, or choose Other and paste any job description.';
  $('#atsResult').hidden = true; $('#atsJdHint').textContent = DEFAULT_JD_HINT;
}
const isFoundit = j => (j.source || '').toLowerCase() === 'foundit';
function selectedAtsJob() { const v = $('#atsJob').value; return v === 'other' ? OTHER_JOB : currentJobs[Number(v)]; }
const openLink = j => j.url ? ` <a href="${esc(j.url)}" target="_blank" rel="noopener">Open this job on ${esc(j.source)} ↗</a>` : '';
function selectAtsJob(index) { $('#atsJob').value = String(index); loadJd(); }
$('#atsJob').addEventListener('change', loadJd);
async function loadJd() {
  const v = $('#atsJob').value, j = selectedAtsJob(), hint = $('#atsJdHint'), box = $('#atsJd');
  const token = ++jdRequest;
  $('#atsResult').hidden = true; box.value = '';
  if (v === '' || !j) { box.placeholder = 'Pick a job posting, or choose Other and paste any job description.'; hint.textContent = DEFAULT_JD_HINT; return; }
  if (v === 'other') {
    box.placeholder = 'Paste the full job description of any job here (from a company site, email, another job board…).';
    hint.textContent = 'Other: paste the complete job description, including responsibilities and requirements.';
    box.focus(); return;
  }
  if (isFoundit(j)) {
    // Foundit's job pages sit behind Akamai bot protection, which blocks our server (HTTP 403), so don't try.
    box.placeholder = 'Paste the full job description from Foundit here.';
    hint.innerHTML = '<b class="hint-warn">Foundit job: you’ll need to paste the job description.</b> Foundit blocks automatic fetching. Open the job, copy the full description and paste it above.' + openLink(j);
    return;
  }
  box.placeholder = 'Fetching the job description…'; hint.textContent = 'Fetching the job description…';
  try {
    const r = await fetch('/api/jd?url=' + encodeURIComponent(j.url)); const data = await r.json();
    if (token !== jdRequest) return;
    if (!r.ok) throw new Error(data.error);
    box.value = data.description; hint.textContent = `Fetched from ${j.source}. Check it's complete before analysing.`;
  } catch (e) {
    if (token !== jdRequest) return;
    hint.innerHTML = esc(e.message || 'Couldn’t fetch the description. Paste it here.') + openLink(j);
  } finally {
    if (token === jdRequest) box.placeholder = 'Paste the full job description here.';
  }
}
$('#atsResume').addEventListener('change', () => {
  const f = $('#atsResume').files[0];
  $('#fileName').textContent = f ? f.name : 'Choose your resume';
  $('#fileDrop').classList.toggle('has-file', !!f);
});
$('#atsBtn').addEventListener('click', async () => {
  const j = selectedAtsJob(), jd = $('#atsJd').value.trim(), file = $('#atsResume').files[0];
  if ($('#atsJob').value === '' || !j) { toast('Pick a job posting, or choose Other.'); return; }
  if (jd.length < 150) { toast('Add the full job description first.'); return; }
  if (!file) { toast('Upload your resume first.'); return; }
  if (file.size > 5 * 1024 * 1024) { toast('That file is over 5 MB.'); return; }
  const fd = new FormData(); fd.append('resume', file); fd.append('jd', jd); fd.append('title', j.title || ''); fd.append('company', j.company || '');
  const btn = $('#atsBtn'); btn.disabled = true; btn.innerHTML = '<span class="button-icon">◌</span> Analysing… (can take 1–2 minutes)';
  try {
    const r = await fetch('/api/ats', { method: 'POST', body: fd });
    const data = await r.json().catch(() => ({ error: 'The server returned an unexpected response.' }));
    if (!r.ok) throw new Error(data.error || 'Analysis failed');
    renderAts(data, j);
  } catch (e) { toast(e.message); }
  finally { btn.disabled = false; btn.innerHTML = '<span class="button-icon">◎</span> Analyse resume <span class="button-arrow">→</span>'; }
});
function renderAts(d, j) {
  const band = d.score >= 75 ? 'good' : d.score >= 55 ? 'fair' : 'low';
  const tips = (d.suggestions || []).map(x => `<li>${esc(x)}</li>`).join('');
  const el = $('#atsResult');
  el.innerHTML = `
    <div class="ats-top">
      <div class="score-ring ${band}" style="--p:${d.score}"><div><b>${d.score}</b><small>/ 100</small></div></div>
      <div class="ats-summary"><div class="section-kicker">ATS SCORE</div><h3>${d.score}/100 · ${esc(j.title)}${j.company ? ' · ' + esc(j.company) : ''}</h3>
        <p class="field-hint">40% keyword coverage (counted from your resume text) + 60% AI estimate of skills, experience, education and formatting.</p></div>
    </div>
    <div class="ats-card ats-wide"><h4>WHAT TO CHANGE IN YOUR RESUME FOR THIS JOB</h4>${tips ? `<ul>${tips}</ul>` : '<p class="muted">No changes suggested.</p>'}</div>`;
  el.hidden = false; el.scrollIntoView({ behavior: 'smooth', block: 'start' });
}
fillAtsJobs();
