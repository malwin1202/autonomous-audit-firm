// SPDX-License-Identifier: BUSL-1.1
// Copyright (c) 2027 Malwin T'ng Ming Wei
(function () {
  'use strict';

  const state = {
    home: null, step: 1, draft: null, files: [], validation: null, lightweight: false,
    created: null, form: {}, busy: false, search: '', filter: 'all',
  };

  const $ = (sel, root) => (root || document).querySelector(sel);
  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmtBytes = (n) => { n = Number(n || 0); return n >= 1048576 ? (n / 1048576).toFixed(1) + ' MB' : n >= 1024 ? Math.round(n / 1024) + ' KB' : n + ' B'; };
  const b64 = (s) => btoa(unescape(encodeURIComponent(s)));

  async function api(method, path, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) { opts.headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    const res = await fetch(path, opts);
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || ('Request failed (' + res.status + ')'));
    return data;
  }

  function toast(msg, kind) {
    const el = document.createElement('div');
    el.className = 'toast' + (kind ? ' toast-' + kind : '');
    el.textContent = msg;
    $('#toasts').appendChild(el);
    setTimeout(() => el.remove(), 4800);
  }

  function openDrawer(eyebrow, title, html) {
    $('#drawer-eyebrow').textContent = eyebrow || '';
    $('#drawer-title').textContent = title || '';
    $('#drawer-body').innerHTML = html || '';
    $('#drawer').classList.remove('hidden');
    $('#backdrop').classList.remove('hidden');
    $('#drawer').setAttribute('aria-hidden', 'false');
  }

  function closeDrawer() {
    $('#drawer').classList.add('hidden');
    $('#backdrop').classList.add('hidden');
    $('#drawer').setAttribute('aria-hidden', 'true');
  }

  function showPrivacy() {
    openDrawer('Privacy & data', 'Local · Confidential', `
      <p><strong>Local only.</strong> Files are sent from your browser only to this computer at <code>127.0.0.1:8765</code> and stored under <code>data/uploads/</code>. No cloud, no CDN, no external AI service, no telemetry; optional local OCR (Tesseract) and a local loopback LLM run on this computer only when enabled.</p>
      <p><strong>Never signs.</strong> The system records workpapers and evidence only. It never signs an audit report or issues a statutory opinion; the human partner (L4) gate remains.</p>
      <p><strong>Uploaded real-data engagements</strong> are registered and validated at intake, and deterministic shadow-audit analytics are computed locally from the uploaded files: trial balance, general ledger, management accounts, prior-period comparative and a derived cash flow statement, structured supporting datasets, TB-GL tie-out, materiality, journal-entry analytics, MUS sampling, exception candidates, data-driven analytical workpapers, risks, data requests and review checks. They are not an audit opinion, not a statutory audit file and not signed; the synthetic audit pipeline (Northstar Precision Industries Ltd) is not run on uploaded client data. Do not treat any output as a statutory audit report or a compliance certificate.</p>
      <h4>Honest limitations</h4>
      <ul>
        <li>Files are stored unencrypted on disk — use your OS account, disk encryption (BitLocker) and folder permissions.</li>
        <li>Single-user local workspace: no login, roles or access control. If this folder sits in OneDrive/Dropbox it will sync to the cloud.</li>
        <li>Optional local OCR: scanned PDFs / images are read with the bundled local Tesseract runtime only when local OCR is enabled; otherwise they are registered as evidence only (machine-recognised text must be reviewed).</li>
        <li>Macros (<code>.xlsm/.docm/.pptm</code>) and executables are rejected; legacy <code>.xls/.doc/.ppt</code> are unsupported — save as modern formats first.</li>
        <li>Nothing here is SOC 2 / ISO 27001 / GDPR certification.</li>
      </ul>
      <p><strong>Boundary note:</strong> ${esc((state.home && state.home.boundary_note) || '')}</p>`);
  }

  // ------------------------------------------------------------------ Home
  async function loadHome() {
    state.home = await api('GET', '/api/home');
    renderHome();
  }

  function renderHome() {
    const h = state.home || { demo_engagements: [], real_engagements: [], drafts: [] };
    const demo = h.demo_engagements || [];
    const real = h.real_engagements || [];
    const banner = $('#demo-banner');
    if (demo.length) {
      const d = demo[0];
      banner.innerHTML = `<div class="demo-banner">
        <div><span class="tag tag-demo">DEMO</span> <strong>${esc(d.client_name)}</strong> · FY${esc(String(d.year_end || '').slice(0, 4))} · synthetic data · ${d.workpapers} working papers · ${d.stages_completed}/${d.stages_total} stages</div>
        <a class="btn btn-primary btn-sm" href="${esc(d.open_url)}">Open demo engagement →</a>
      </div>`;
    } else banner.innerHTML = '';

    const combined = [
      ...demo.map((e) => ({ ...e, kind: 'synthetic' })),
      ...real.map((e) => ({ ...e, kind: 'real' })),
    ];
    const q = (state.search || '').trim().toLowerCase();
    const filtered = combined.filter((e) => {
      if (state.filter === 'active' && e.kind !== 'synthetic') return false;
      if (state.filter === 'registered' && e.kind !== 'real') return false;
      if (!q) return true;
      return (e.client_name + ' ' + e.year_end + ' ' + e.id + ' ' + (e.industry || '')).toLowerCase().includes(q);
    });
    const byClient = new Map();
    filtered.forEach((e) => {
      const key = (e.kind === 'synthetic' ? 'S::' : 'R::') + e.client_name;
      if (!byClient.has(key)) byClient.set(key, []);
      byClient.get(key).push(e);
    });
    $('#clients-count').textContent = `Clients (${byClient.size}) · ${filtered.length} engagement${filtered.length === 1 ? '' : 's'}`;
    const grid = $('#client-grid');
    if (!filtered.length && !(h.drafts || []).length) {
      grid.innerHTML = `<div class="card" style="grid-column:1/-1"><h3>No clients yet</h3><p class="muted">Start with the 4-step new engagement wizard, or load the synthetic demo engagement.</p><div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn btn-primary" id="empty-new" type="button">+ New engagement</button><button class="btn" id="empty-demo" type="button">Load demo engagement</button></div></div>`;
      const b1 = $('#empty-new'); if (b1) b1.onclick = startWizard;
      const b2 = $('#empty-demo'); if (b2) b2.onclick = loadDemo;
    } else {
      grid.innerHTML = [...byClient.values()].map((list) => {
        const e0 = list[0];
        const isReal = e0.kind === 'real';
        const rows = list.map((e) => {
          const status = e.kind === 'synthetic'
            ? `<span class="status-pill ${e.status === 'awaiting_partner_decision' ? 'status-ok' : ''}">${esc(String(e.status || '').replace(/_/g, ' '))}</span>`
            : `<span class="status-pill status-ok">${e.analytics_ready ? 'Analytics ready' : 'Registered'}</span>`;
          const meta = e.kind === 'synthetic'
            ? `${e.stages_completed}/${e.stages_total} stages · ${e.workpapers} WPs · ${e.artifacts} files`
            : `${e.upload_count} files · ${e.datasets_mapped} datasets mapped · ${fmtBytes(e.total_bytes)}` +
              (e.analytics_ready && e.analytics_summary ? ` · ${e.analytics_summary.candidates_total || 0} candidates` : ' · analytics not run');
          const action = e.kind === 'synthetic'
            ? `<a class="btn btn-primary btn-sm" href="${esc(e.open_url)}">Open →</a>`
            : `<a class="btn btn-primary btn-sm" href="/real?id=${e.id}">Open →</a>`;
          return `<div class="eng-row">
            <div class="eng-main">
              <div class="eng-title">${e.kind === 'synthetic' ? 'Demo engagement' : 'Uploaded engagement'} · FY${esc(String(e.year_end || '').slice(0, 4))} ${status}</div>
              <div class="eng-sub">${meta} · Updated ${esc(String(e.updated_at || '').slice(0, 10))}</div>
            </div>
            <div class="eng-actions">${action}</div>
          </div>`;
        }).join('');
        return `<div class="card client-card">
          <h3>${esc(e0.client_name)} <span class="tag ${isReal ? 'tag-real' : 'tag-demo'}">${isReal ? 'REAL' : 'DEMO'}</span></h3>
          <div class="client-meta">${esc(e0.industry || (isReal ? 'Uploaded client data' : 'Precision manufacturing'))} · ${esc(e0.framework || 'IFRS Accounting Standards')} · ${esc(e0.currency || 'USD')}</div>
          ${rows}
        </div>`;
      }).join('');
    }

    const drafts = h.drafts || [];
    const ds = $('#drafts-section');
    if (drafts.length) {
      ds.innerHTML = `<div class="card" style="margin-top:16px"><div class="card-kicker">DRAFTS</div>
        ${drafts.map((d) => `<div class="eng-row"><div class="eng-main"><div class="eng-title">${esc(d.client_name || 'Untitled client')} · FY${esc(String(d.year_end || '').slice(0, 4))}</div><div class="eng-sub">${d.files} file(s) · updated ${esc(String(d.updated_at || '').slice(0, 16).replace('T', ' '))}</div></div><div class="eng-actions"><button class="btn btn-sm btn-primary" type="button" data-resume="${d.id}">Continue draft</button><button class="btn btn-sm btn-danger" type="button" data-drop="${d.id}">Discard</button></div></div>`).join('')}
      </div>`;
      ds.querySelectorAll('[data-resume]').forEach((b) => { b.onclick = () => resumeDraft(Number(b.getAttribute('data-resume'))); });
      ds.querySelectorAll('[data-drop]').forEach((b) => { b.onclick = async () => { try { await api('DELETE', '/api/entry/drafts/' + b.getAttribute('data-drop')); toast('Draft discarded.'); await loadHome(); } catch (e) { toast(e.message, 'error'); } }; });
    } else ds.innerHTML = '';
  }

  async function loadDemo() {
    try {
      const r = await api('POST', '/api/engagements/seed', {});
      window.location.href = '/workspace?id=' + r.engagement_id;
    } catch (e) { toast(e.message, 'error'); }
  }

  async function openRealEngagement(id) {
    try {
      const [r, a] = await Promise.all([
        api('GET', '/api/entry/engagements/' + id),
        api('GET', '/api/entry/engagements/' + id + '/analytics'),
      ]);
      const e = r.engagement;
      const an = (a && a.analytics) || {};
      const sm = an.summary || {};
      const money = (v) => (v == null || v === '' ? '—' : Number(v).toLocaleString(undefined, { maximumFractionDigits: 2 }));
      const files = (e.uploads || []).map((u) => `<tr>
        <td>${esc(u.filename)}</td><td>${esc(u.ext || '')}</td><td>${fmtBytes(u.size_bytes)}</td>
        <td>${esc((u.meta && u.meta.dataset) || '')}</td>
        <td><code>${esc(String(u.sha256 || '').slice(0, 12))}…</code></td><td>${esc(u.status)}</td><td>${esc(u.status_detail || '')}</td></tr>`).join('');
      const badge = (label, value, cls) => `<span class="status-pill ${cls || ''}">${esc(label)}: ${esc(String(value))}</span>`;
      const mat = an.materiality || {};
      const tb = an.tb || {};
      const gl = an.gl || {};
      const tie = an.tie_out || {};
      const je = an.je_analytics || {};
      const sa = an.sampling || {};
      const cands = an.candidates || [];
      const kf = an.key_figures || {};
      const th = (cells) => cells.map((c) => `<th>${esc(c)}</th>`).join('');
      const tr = (cells) => cells.map((c) => `<td class="wrap">${esc(String(c == null ? '' : c))}</td>`).join('');
      const matTable = (mat.candidates || []).length ? `<table><thead><tr>${th(['Benchmark', 'Amount', 'Rate', 'Overall', 'Selected'])}</tr></thead><tbody>${mat.candidates.map((c) => `<tr>${tr([c.label, money(c.benchmark_amount), (c.rate_pct != null ? c.rate_pct + '%' : ''), money(c.overall), c.selected ? 'Yes' : 'No'])}</tr>`).join('')}</tbody></table>` : '';
      const kfRows = Object.keys(kf).filter((k) => k !== 'classes_present' && kf[k] != null).map((k) => `<tr>${tr([k.replace(/_/g, ' '), money(kf[k])])}</tr>`).join('');
      const tieTable = (tie.differences || []).length ? `<table><thead><tr>${th(['Account', 'TB', 'GL', 'Difference'])}</tr></thead><tbody>${tie.differences.slice(0, 12).map((d) => `<tr>${tr([(d.code ? d.code + ' ' : '') + (d.name || ''), money(d.tb_net), money(d.gl_net), money(d.difference)])}</tr>`).join('')}</tbody></table>` : '';
      const rulesTable = (je.rules || []).filter((x) => x.hits > 0).length ? `<table><thead><tr>${th(['Rule', 'Title', 'Severity', 'Hits', 'Amount'])}</tr></thead><tbody>${je.rules.filter((x) => x.hits > 0).map((x) => `<tr>${tr([x.id, x.title, x.severity, x.hits, money(x.amount)])}</tr>`).join('')}</tbody></table>` : '';
      const jeTable = (je.top_items || []).length ? `<table><thead><tr>${th(['Journal', 'Date', 'Description', 'Amount', 'Band', 'Rules'])}</tr></thead><tbody>${je.top_items.slice(0, 15).map((j) => `<tr>${tr([j.id, j.date || '', j.description || '', money(j.amount), j.band, (j.rules || []).join('; ')])}</tr>`).join('')}</tbody></table>` : '';
      const saTable = (sa.selected || []).length ? `<table><thead><tr>${th(['Journal', 'Date', 'Description', 'Amount', 'Stratum'])}</tr></thead><tbody>${sa.selected.slice(0, 25).map((s) => `<tr>${tr([s.id, s.date || '', s.description || '', money(s.amount), s.stratum || ''])}</tr>`).join('')}</tbody></table>` : '';
      const candTable = cands.length ? `<table><thead><tr>${th(['Ref', 'Severity', 'Title', 'Amount', 'Rule(s)', 'Source'])}</tr></thead><tbody>${cands.slice(0, 40).map((c) => `<tr>${tr([c.ref, c.severity, c.title, money(c.amount), c.rule, c.source_file])}</tr>`).join('')}</tbody></table>` : '<p class="muted">No exception candidates identified by the automated rules. This is not audit assurance.</p>';
      const warnList = (an.warnings || []).length ? `<ul>${an.warnings.map((w) => `<li>${esc(w)}</li>`).join('')}</ul>` : '';
      const assumeList = (an.assumptions || []).length ? `<ul>${an.assumptions.map((w) => `<li>${esc(w)}</li>`).join('')}</ul>` : '';
      openDrawer('Uploaded engagement', `${e.client_name} · FY${String(e.year_end || '').slice(0, 4)}`, `
        <div class="msg-ok">Files are stored locally under <code>data/uploads/</code>. Shadow-audit analytics are computed deterministically on this computer from the uploaded files; no cloud, external AI or OCR.</div>
        <div class="kv" style="margin-top:12px">
          <div class="k">Status</div><div>${esc(e.status)} · registered ${esc(String(e.created_at || '').slice(0, 10))}</div>
          <div class="k">Framework / currency</div><div>${esc(e.framework)} · ${esc(e.currency)}</div>
          <div class="k">Engagement partner</div><div>${esc(e.partner_name)} (human — L4 gate; not a signature)</div>
          <div class="k">Files</div><div>${e.upload_count} registered · ${fmtBytes(e.total_bytes)}</div>
          <div class="k">Analytics</div><div>${esc(an.phase || 'Shadow-audit analytics')}${an.generated_at ? ' · computed ' + esc(String(an.generated_at).slice(0, 19).replace('T', ' ')) : ''}${an.cached ? ' · cached' : ''}</div>
        </div>
        <div class="callout" style="margin-top:12px;font-size:12px"><strong>Boundary.</strong> ${esc(an.boundary_note || '')}</div>
        <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <a class="btn btn-primary" href="/api/entry/engagements/${id}/analytics.xlsx">Download Real_Data_Analytics.xlsx</a>
          <span class="muted" style="font-size:12px">${an.cached ? 'Cached result for the uploaded files' : 'Computed now from the uploaded files'}</span>
        </div>
        <h4>Analytics summary</h4>
        <div class="chip-row" style="display:flex;gap:6px;flex-wrap:wrap">
          ${badge('Documents', sm.documents || 0)}
          ${badge('TB balanced', sm.tb_found ? (sm.tb_balanced ? 'yes' : 'no') : 'n/a', sm.tb_balanced ? 'status-ok' : '')}
          ${badge('TB accounts', sm.tb_accounts || 0)}
          ${badge('GL journals', sm.gl_journals || 0)}
          ${badge('TB-GL differences', sm.tie_out_available ? (sm.tie_out_differences || 0) : 'n/a')}
          ${badge('Materiality', sm.materiality_available ? money(sm.materiality_overall) : 'n/a')}
          ${badge('JE flagged', sm.je_flagged || 0)}
          ${badge('Sample selected', sm.sample_selected || 0)}
          ${badge('Candidates', sm.candidates_total || 0)}
        </div>
        ${warnList}
        <h4>Key figures (from trial balance; heuristic classification)</h4>
        ${kfRows ? `<table><thead><tr><th>Metric</th><th>Amount</th></tr></thead><tbody>${kfRows}</tbody></table>` : '<p class="muted">Trial balance not available — key figures not computed.</p>'}
        <h4>Materiality (indicative; judgement required)</h4>
        <div class="kv">
          <div class="k">Selected benchmark</div><div>${esc(mat.available ? `${mat.benchmark_label} · ${money(mat.benchmark_amount)} · ${(mat.rate_pct != null ? mat.rate_pct + '%' : '')}` : (mat.reason || 'not available'))}</div>
          <div class="k">Overall / performance / clearly trivial</div><div>${mat.available ? `${money(mat.overall)} / ${money(mat.performance)} / ${money(mat.trivial)}` : '—'}</div>
        </div>
        ${matTable}
        <h4>Trial balance and general ledger</h4>
        <div class="kv">
          <div class="k">Trial balance</div><div>${tb.found === false ? 'not recognised' : `${esc(tb.file || '')} · ${tb.rows || 0} accounts · Dr ${money(tb.total_debit)} / Cr ${money(tb.total_credit)} · balanced: ${tb.balanced ? 'yes' : 'no'}`}</div>
          <div class="k">General ledger</div><div>${gl.found === false ? 'not recognised' : `${esc(gl.file || '')} · ${gl.lines || 0} lines / ${gl.journal_count || 0} journals · unbalanced ${(gl.unbalanced || []).length} · manual ${gl.manual_journals || 0}`}</div>
          <div class="k">TB-GL tie-out</div><div>${tie.available ? `${tie.matched || 0} accounts matched · ${tie.difference_count || 0} differences (net ${money(tie.difference_total)})` : (tie.reason || 'not available')}</div>
        </div>
        ${tieTable}
        <h4>Journal-entry analytics (${esc(je.available ? (je.scope || '') : 'not available')})</h4>
        <div class="kv">
          <div class="k">Population</div><div>${je.population_journals || 0} journals · ${money(je.population_value)}</div>
          <div class="k">Flagged</div><div>${je.flagged || 0} journals · High ${je.high || 0} / Medium ${je.medium || 0} / Low ${je.low || 0}</div>
        </div>
        ${rulesTable}
        ${jeTable}
        <h4>Monetary-unit sampling (${esc(sa.available ? (sa.scope || '') : 'not available')})</h4>
        <div class="kv">
          <div class="k">Method / seed</div><div>${esc(sa.method || '—')} · seed ${esc(String(sa.seed == null ? '—' : sa.seed))}</div>
          <div class="k">Population / interval</div><div>${sa.population_journals || 0} journals · ${money(sa.population_value)} · interval ${money(sa.interval)}</div>
          <div class="k">Selected / coverage</div><div>${sa.selected_count || 0} items (${money(sa.selected_value)}) · ${sa.coverage_pct != null ? sa.coverage_pct + '%' : '—'} · certainty ${sa.certainty_count || 0} + sampled ${sa.sampled_count || 0}</div>
        </div>
        ${saTable}
        <h4>Exception candidates — for auditor follow-up (not concluded misstatements)</h4>
        ${candTable}
        ${cands.length > 40 ? `<p class="muted">Showing first 40 of ${cands.length} candidates; the workbook contains all candidates.</p>` : ''}
        <h4>Assumptions and limitations</h4>
        ${assumeList}
        <h4>Uploaded file register</h4>
        <table><thead><tr><th>File</th><th>Ext</th><th>Size</th><th>Dataset</th><th>SHA-256</th><th>Status</th><th>Detail</th></tr></thead><tbody>${files}</tbody></table>
        <p class="muted" style="margin-top:12px">These analytics are a shadow-audit decision aid: draft financial statements (with a comparative period and derived cash flow statement when a prior period is uploaded), management-accounts agreement, supporting-dataset checks, materiality indications, journal-entry flags, a MUS sample, exception candidates, data-driven analytical workpapers, risks, data requests and review checks. They are not an audit opinion, not a statutory audit file and not signed by the system; partner sign-off remains a human step.</p>`);
    } catch (e) { toast(e.message, 'error'); }
  }

  // ------------------------------------------------------------------ Wizard
  function resetWizard() {
    state.step = 1; state.draft = null; state.files = []; state.validation = null; state.lightweight = false; state.created = null; state.busy = false;
    state.form = { client_name: '', registration_no: '', industry: '', year_end: '2025-12-31', framework: 'IFRS Accounting Standards', currency: 'USD', partner_name: "Malwin T'ng Ming Wei", data_mode: 'real' };
  }

  function startWizard() {
    resetWizard();
    $('#home-view').classList.add('hidden');
    $('#wizard-view').classList.remove('hidden');
    renderWizard();
  }

  function backHome() {
    $('#wizard-view').classList.add('hidden');
    $('#home-view').classList.remove('hidden');
    loadHome();
  }

  async function resumeDraft(id) {
    try {
      const r = await api('GET', '/api/entry/drafts/' + id);
      const d = r.draft;
      resetWizard();
      state.draft = d;
      state.files = d.uploads || [];
      state.form = Object.assign(state.form, d.client || {});
      state.step = (state.files.length ? 3 : 2);
      $('#home-view').classList.add('hidden');
      $('#wizard-view').classList.remove('hidden');
      if (state.step === 3) await doValidate(false);
      renderWizard();
    } catch (e) { toast(e.message, 'error'); }
  }

  function updateSteps() {
    $('#step-label').textContent = `Step ${state.step} of 4`;
    document.querySelectorAll('#steps li').forEach((li) => {
      const n = Number(li.getAttribute('data-step'));
      li.classList.toggle('active', n === state.step);
      li.classList.toggle('done', n < state.step);
    });
    $('#steps').classList.toggle('hidden', !!state.created);
  }

  function renderWizard() {
    updateSteps();
    const body = $('#wizard-body');
    $('#wizard-sub').textContent = state.draft
      ? `${state.form.client_name || 'Client'} · FY${String(state.form.year_end || '').slice(0, 4)} · ${state.form.framework || 'IFRS Accounting Standards'}`
      : 'Local confidential — files stay on this computer.';
    if (state.created) { body.innerHTML = renderSuccess(); bindSuccess(); return; }
    if (state.step === 1) { body.innerHTML = renderStep1(); bindStep1(); }
    else if (state.step === 2) { body.innerHTML = renderStep2(); bindStep2(); }
    else if (state.step === 3) { body.innerHTML = renderStep3(); bindStep3(); }
    else { body.innerHTML = renderStep4(); bindStep4(); }
  }

  function renderStep1() {
    const f = state.form;
    const opts = (list, val) => list.map((x) => `<option value="${esc(x)}" ${x === val ? 'selected' : ''}>${esc(x)}</option>`).join('');
    return `<div class="card">
      <div class="card-kicker">STEP 1 · CLIENT &amp; ACCEPTANCE</div>
      <h3>Client and engagement details</h3>
      <div class="form-grid" style="margin-top:12px">
        <div class="field"><label for="f-name">Client name *</label><input id="f-name" type="text" value="${esc(f.client_name)}" placeholder="e.g. Acme Manufacturing Ltd" autocomplete="off"></div>
        <div class="field"><label for="f-reg">Registration / tax ID (optional)</label><input id="f-reg" type="text" value="${esc(f.registration_no)}" autocomplete="off"></div>
        <div class="field"><label for="f-industry">Industry (optional)</label><input id="f-industry" type="text" value="${esc(f.industry)}" placeholder="Manufacturing" autocomplete="off"></div>
        <div class="field"><label for="f-year">Year end *</label><input id="f-year" type="date" value="${esc(f.year_end)}"></div>
        <div class="field"><label for="f-framework">Framework</label><select id="f-framework">${opts(['IFRS Accounting Standards', 'IFRS for SMEs (coming soon)'], f.framework)}</select><span class="hint">v1 validates under IFRS Accounting Standards.</span></div>
        <div class="field"><label for="f-currency">Reporting currency</label><select id="f-currency">${opts(['USD', 'EUR', 'GBP', 'CNY'], f.currency)}</select><span class="hint">Recorded for display only; no FX conversion.</span></div>
        <div class="field"><label for="f-partner">Engagement partner (human) *</label><input id="f-partner" type="text" value="${esc(f.partner_name)}"><span class="hint">L4 gate name only — the system never signs.</span></div>
        <div class="field"><label for="f-type">Engagement type</label><input id="f-type" type="text" value="Annual audit (demonstration)" disabled></div>
      </div>
      <div class="section-box">
        <h4>Acceptance &amp; independence — all required</h4>
        <label class="check"><input type="checkbox" id="c-right"> I have the right to process this client's data on this computer.</label>
        <label class="check"><input type="checkbox" id="c-demo"> I understand this system is a demonstration workspace: it never signs and its output is not a statutory audit report.</label>
        <label class="check"><input type="checkbox" id="c-accept"> I have considered client acceptance, independence and conflicts (documented in the file, not verified by the system).</label>
      </div>
      <div class="section-box">
        <h4>Data boundary</h4>
        <label class="check"><input type="radio" name="data-mode" value="real" checked> <strong>Local confidential — real client data allowed.</strong> Files are stored on this computer under <code>data/uploads/</code>; no cloud, no external AI, no telemetry.</label>
        <div class="hint" style="font-size:11px;color:var(--muted);margin-top:4px">Files are processed on 127.0.0.1 only. The system never signs a report. Use "Load demo engagement" for the synthetic Northstar dataset.</div>
      </div>
      <div class="wizard-foot">
        <div class="hint">Nothing is sent to the internet. Drafts are saved locally so you can resume later.</div>
        <div style="display:flex;gap:8px"><button class="btn" id="w1-cancel" type="button">Cancel</button><button class="btn btn-primary" id="w1-next" type="button">Continue →</button></div>
      </div>
    </div>`;
  }

  function collectStep1() {
    const f = state.form;
    f.client_name = $('#f-name').value.trim();
    f.registration_no = $('#f-reg').value.trim();
    f.industry = $('#f-industry').value.trim();
    f.year_end = $('#f-year').value || '2025-12-31';
    f.framework = $('#f-framework').value;
    f.currency = $('#f-currency').value;
    f.partner_name = $('#f-partner').value.trim();
    return f;
  }

  function bindStep1() {
    $('#w1-cancel').onclick = backHome;
    $('#w1-next').onclick = async () => {
      const f = collectStep1();
      if (!f.client_name || f.client_name.length < 2) { toast('Client name is required (at least 2 characters).', 'error'); $('#f-name').focus(); return; }
      if (!f.partner_name) { toast('Engagement partner (human) is required.', 'error'); $('#f-partner').focus(); return; }
      if (!$('#c-right').checked || !$('#c-demo').checked || !$('#c-accept').checked) { toast('Please complete all three acceptance and independence confirmations.', 'error'); return; }
      try {
        const res = await api('POST', '/api/entry/drafts', {
          client: f,
          acceptance: { right_to_process: true, demo_workspace_ack: true, independence_considered: true },
          data_mode: 'real',
        });
        state.draft = res.draft; state.files = res.draft.uploads || [];
        state.step = 2; renderWizard();
      } catch (e) { toast(e.message, 'error'); }
    };
  }

  function statusClass(status) {
    if (status === 'Ready' || status === 'Unpacked' || status === 'Text extracted') return 'pill-ok';
    if (status === 'Evidence only' || status === 'Unsupported') return 'pill-warn';
    if (status === 'Rejected') return 'pill-bad';
    return 'pill-info';
  }

  function fileSummary(u) {
    const m = u.meta || {};
    if (u.role === 'structured') {
      return `${m.dataset_label || m.dataset || 'Dataset'} · ${m.row_count || 0} rows × ${m.columns || 0} cols${m.sheets && m.sheets.length ? ' · sheets: ' + m.sheets.join(', ') : ''}`;
    }
    if (u.role === 'container') return u.status_detail || 'ZIP package unpacked';
    return (u.status_detail || '') + (m.pages ? ` · ${m.pages} page(s)` : '') + (m.slides ? ` · ${m.slides} slide(s)` : '');
  }

  function renderFileList() {
    if (!state.files.length) return '<div class="muted" style="margin-top:12px">No files uploaded yet.</div>';
    return `<div class="file-list">${state.files.map((u) => `
      <div class="file-row">
        <div class="file-main">
          <div class="file-name"><span class="ext-badge">${esc((u.ext || '').replace('.', '').toUpperCase() || 'FILE')}</span>${esc(u.filename)}</div>
          <div class="file-meta">${fmtBytes(u.size_bytes)} · SHA-256 <code>${esc(String(u.sha256 || '').slice(0, 16))}…</code> · <span class="pill ${statusClass(u.status)}">${esc(u.status)}</span> ${esc(fileSummary(u))}</div>
          <div class="file-meta">${esc(u.sha256 || '')}</div>
        </div>
        <div class="file-actions">
          ${u.role === 'evidence' && u.status === 'Text extracted' ? `<button class="btn btn-sm" type="button" data-preview="${u.id}">Preview</button>` : ''}
          ${u.status !== 'Rejected' ? `<button class="btn btn-sm btn-danger" type="button" data-remove-upload="${u.id}">Remove</button>` : `<button class="btn btn-sm btn-danger" type="button" data-remove-upload="${u.id}">Remove</button>`}
        </div>
      </div>`).join('')}</div>`;
  }

  function renderStep2() {
    const valid = state.files.filter((u) => u.status !== 'Rejected');
    const problems = state.files.filter((u) => u.status === 'Rejected').length;
    const unsupported = state.files.filter((u) => u.status === 'Unsupported').length;
    const total = state.files.reduce((s, u) => s + (u.status === 'Rejected' || u.status === 'Unsupported' ? 0 : Number(u.size_bytes || 0)), 0);
    return `<div class="card">
      <div class="card-kicker">STEP 2 · UPLOAD CLIENT DATA</div>
      <h3>Upload management accounts, TB/GL, supporting documents and packages</h3>
      <p class="muted">CSV · XLSX · ZIP · PDF · DOCX · PPTX · TXT — max 50 MB per file. Structured data (CSV/XLSX) drives the numbers; PDF/DOCX/PPTX are registered as evidence documents and local text extraction is attempted. Macros are never executed.</p>
      <div class="dropzone" id="dropzone" tabindex="0" role="button" aria-label="Upload files">
        <div class="big">⇧ Drop files here, or click to browse</div>
        <div class="small">You can select multiple files. ZIP packages are safely unpacked into individual files. <code>.xls/.doc/.ppt</code> are unsupported — save as modern formats first.</div>
        <input id="file-input" type="file" multiple class="hidden">
      </div>
      <div style="margin-top:10px;font-size:12px;color:var(--text-2)">${state.files.length ? `${valid.length} file(s) · ${fmtBytes(total)} · ${problems} rejected · ${unsupported} unsupported` : 'No files uploaded yet.'}</div>
      <div id="file-list">${renderFileList()}</div>
      <div class="wizard-foot">
        <div class="hint">Duplicate content (same SHA-256) in this draft is skipped automatically. Files stay inside <code>data/uploads/drafts/${state.draft ? state.draft.id : ''}/</code>.</div>
        <div style="display:flex;gap:8px"><button class="btn" id="w2-back" type="button">← Back</button><button class="btn btn-primary" id="w2-next" type="button" ${state.files.length && !problems ? '' : 'disabled'}>Continue →</button></div>
      </div>
    </div>`;
  }

  async function uploadFile(file) {
    if (!state.draft) return;
    const res = await fetch(`/api/entry/drafts/${state.draft.id}/files`, {
      method: 'POST', headers: { 'X-Filename-B64': b64(file.name) }, body: file,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || ('Upload failed (' + res.status + ')'));
    return data.uploads || [];
  }

  function bindFileActions() {
    $('#file-list').querySelectorAll('[data-remove-upload]').forEach((b) => {
      b.onclick = async () => {
        const id = Number(b.getAttribute('data-remove-upload'));
        try {
          const r = await api('DELETE', `/api/entry/drafts/${state.draft.id}/files/${id}`);
          state.files = r.draft.uploads || [];
          state.validation = null;
          renderWizard();
        } catch (e) { toast(e.message, 'error'); }
      };
    });
    $('#file-list').querySelectorAll('[data-preview]').forEach((b) => {
      b.onclick = async () => {
        const u = state.files.find((x) => x.id === Number(b.getAttribute('data-preview')));
        if (!u) return;
        const text = (u.text_excerpt || '').slice(0, 12000);
        openDrawer('Evidence preview', u.filename, `<p class="muted">Text extracted locally for reading only (first 12,000 characters shown, escaped as plain text).</p><pre style="white-space:pre-wrap;word-break:break-word;background:var(--surface-2);border:1px solid var(--border);border-radius:8px;padding:10px;font-family:var(--mono);font-size:11px;line-height:1.55">${esc(text || 'No text extracted for this file.')}</pre>`);
      };
    });
  }

  function bindStep2() {
    const dz = $('#dropzone');
    const inp = $('#file-input');
    const handleFiles = async (fileList) => {
      const arr = Array.from(fileList || []);
      if (!arr.length) return;
      state.busy = true;
      try {
        for (const file of arr) {
          try {
            const recs = await uploadFile(file);
            recs.forEach((rec) => {
              if (rec.skipped_duplicate) { toast(`${rec.filename}: duplicate content already uploaded — skipped.`); return; }
              const idx = state.files.findIndex((x) => x.id === rec.id);
              if (idx >= 0) state.files[idx] = rec; else state.files.push(rec);
              if (rec.status === 'Rejected') toast(`${rec.filename}: ${rec.status_detail}`, 'error');
            });
          } catch (e) { toast(file.name + ': ' + e.message, 'error'); }
          state.validation = null;
          $('#file-list').innerHTML = renderFileList();
          bindFileActions();
          const stats = $('#w2-next');
          const problems = state.files.filter((u) => u.status === 'Rejected').length;
          if (stats) stats.disabled = !(state.files.length && !problems);
        }
      } finally { state.busy = false; }
      renderWizard();
    };
    dz.onclick = () => inp.click();
    dz.onkeydown = (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); inp.click(); } };
    inp.onchange = () => { handleFiles(inp.files); inp.value = ''; };
    dz.ondragover = (e) => { e.preventDefault(); dz.classList.add('dragover'); };
    dz.ondragleave = () => dz.classList.remove('dragover');
    dz.ondrop = (e) => { e.preventDefault(); dz.classList.remove('dragover'); handleFiles(e.dataTransfer.files); };
    bindFileActions();
    $('#w2-back').onclick = () => { state.step = 1; renderWizard(); };
    $('#w2-next').onclick = () => {
      if (state.files.some((u) => u.status === 'Rejected')) { toast('Remove rejected files before continuing.', 'error'); return; }
      state.step = 3; state.validation = null; renderWizard(); doValidate(state.lightweight).then(() => renderWizard());
    };
  }

  async function doValidate(lightweight) {
    if (!state.draft) return;
    try {
      state.lightweight = !!lightweight;
      const r = await api('POST', `/api/entry/drafts/${state.draft.id}/validate`, { lightweight: state.lightweight });
      state.validation = r.validation; state.draft = r.draft;
      state.files = r.draft.uploads || state.files;
    } catch (e) { toast(e.message, 'error'); state.validation = null; }
  }

  function renderStep3() {
    const v = state.validation;
    const structured = (state.files || []).filter((u) => u.role === 'structured' && u.status === 'Ready');
    const hasTb = structured.some((u) => (u.meta || {}).dataset === 'trial_balance' || ((u.meta || {}).tb));
    const cards = structured.map((u) => {
      const m = u.meta || {};
      const tb = m.tb;
      const tbText = tb ? (tb.balanced ? `✔ TB balanced${tb.mode === 'debit_credit' ? ` (Dr ${Number(tb.total_debit).toLocaleString()} = Cr ${Number(tb.total_credit).toLocaleString()})` : ` (signed balance ${Number(tb.total_balance).toLocaleString()})`}` : `✕ TB not balanced (difference ${Number(tb.difference).toLocaleString()})`) : 'No debit/credit balance check available';
      return `<div class="dataset-card">
        <div class="ds-title">${esc(m.dataset_label || m.dataset || 'Dataset')} — ${esc(u.filename)}</div>
        <div class="ds-meta">${esc((m.headers || []).slice(0, 8).join(' · '))}${(m.headers || []).length > 8 ? ' …' : ''}<br>${m.row_count} rows × ${m.columns} columns${m.sheets ? ' · sheets: ' + esc(m.sheets.join(', ')) : ''}<br>${esc(tbText)}</div>
      </div>`;
    }).join('');
    const evidence = (state.files || []).filter((u) => u.role === 'evidence' || u.role === 'container');
    const vBlock = v ? `
      ${v.ok ? `<div class="msg-ok"><strong>${v.blocking.length} blocking · ${v.warnings.length} warning(s)</strong> — ready to review and start.</div>` : `<div class="msg-block"><strong>${v.blocking.length} blocking issue(s)</strong><ul class="msg-list">${v.blocking.map((b) => `<li>${esc(b)}</li>`).join('')}</ul></div>`}
      ${v.warnings.length ? `<div class="msg-warn"><strong>${v.warnings.length} warning(s)</strong><ul class="msg-list">${v.warnings.map((w) => `<li>${esc(w)}</li>`).join('')}</ul></div>` : ''}` : '<p class="muted" style="margin-top:12px">Running validation…</p>';
    return `<div class="card">
      <div class="card-kicker">STEP 3 · MAP &amp; VALIDATE</div>
      <h3>Datasets detected and validation</h3>
      <p class="muted">Headers are auto-detected from uploaded structured files. Trial balance balance is blocking; missing GL and evidence-only files are warnings.</p>
      <div class="dataset-grid">${cards || '<div class="dataset-card"><div class="ds-title">No structured datasets</div><div class="ds-meta">No CSV or XLSX file with a header row was uploaded. You can continue only in Lightweight mode (evidence only).</div></div>'}</div>
      ${evidence.length ? `<div class="section-box"><h4>Evidence documents (${evidence.length})</h4><div class="ds-meta">${evidence.map((u) => `${esc(u.filename)} <span class="pill ${statusClass(u.status)}">${esc(u.status)}</span>`).join(' · ')}</div></div>` : ''}
      <div class="section-box">
        <label class="check"><input type="checkbox" id="lightweight" ${state.lightweight ? 'checked' : ''} ${structured.length ? 'disabled' : ''}> <strong>Lightweight mode — evidence only.</strong> Allow creating the engagement without structured trial balance data (numeric audit procedures will not be available).</label>
      </div>
      <div id="validation-result">${vBlock}</div>
      <div class="wizard-foot">
        <div class="hint">Validation is deterministic and runs locally. Blocking issues must be cleared before the engagement can be created.</div>
        <div style="display:flex;gap:8px"><button class="btn" id="w3-back" type="button">← Back</button><button class="btn" id="w3-validate" type="button">Re-run validation</button><button class="btn btn-primary" id="w3-next" type="button" ${v && v.ok ? '' : 'disabled'}>Continue →</button></div>
      </div>
    </div>`;
  }

  function bindStep3() {
    $('#w3-back').onclick = () => { state.step = 2; renderWizard(); };
    $('#w3-validate').onclick = async () => { await doValidate(state.lightweight); renderWizard(); };
    const lw = $('#lightweight');
    if (lw) lw.onchange = async () => { await doValidate(lw.checked); renderWizard(); };
    $('#w3-next').onclick = () => {
      if (!state.validation || !state.validation.ok) { toast('Resolve blocking validation issues first.', 'error'); return; }
      state.step = 4; renderWizard();
    };
  }

  function renderStep4() {
    const f = state.form, v = state.validation || {};
    const files = state.files.filter((u) => u.status !== 'Rejected' && u.status !== 'Unsupported');
    const list = files.map((u) => `${esc(u.filename)} [${esc((u.ext || '').replace('.', '').toUpperCase())}]`).join(' · ');
    const tb = (v.datasets || []).find((d) => d.tb);
    return `<div class="card">
      <div class="card-kicker">STEP 4 · REVIEW &amp; START</div>
      <h3>Review the intake file before creating the engagement</h3>
      <div class="kv" style="margin-top:12px">
        <div class="k">Client</div><div>${esc(f.client_name)}</div>
        <div class="k">Period</div><div>Year end ${esc(f.year_end)} · ${esc(f.currency)} · ${esc(f.framework)} · ${esc(f.industry || '—')}</div>
        <div class="k">Partner</div><div>${esc(f.partner_name)} (human — L4 gate; not a signature)</div>
        <div class="k">Mode</div><div>Local confidential — real client data allowed${v.lightweight ? ' · Lightweight (evidence only)' : ''}</div>
      </div>
      <div class="section-box">
        <h4>Files (${files.length})</h4>
        <div class="summary-files">${list}</div>
        <div class="muted" style="font-size:11.5px;margin-top:6px">${fmtBytes(files.reduce((s, u) => s + Number(u.size_bytes || 0), 0))} · SHA-256 recorded for every file · stored under <code>data/uploads/</code></div>
      </div>
      <div class="section-box">
        <h4>Validation</h4>
        <div class="summary-files">
          <span class="pill pill-ok">✓ 0 blocking</span> &nbsp; <span class="pill ${v.warnings && v.warnings.length ? 'pill-warn' : 'pill-ok'}">${(v.warnings || []).length} warning(s) acknowledged</span>
          ${tb ? `<br>Trial balance mapped · balanced (${tb.tb.mode === 'debit_credit' ? `Σ Dr = Σ Cr = ${Number(tb.tb.total_debit).toLocaleString()}` : `Σ balance = ${Number(tb.tb.total_balance).toLocaleString()}`})` : '<br>Evidence-only (lightweight) — no trial balance mapped'}
          <br>${(v.datasets || []).length} structured dataset(s) mapped · ${(state.files || []).filter((u) => u.role === 'evidence').length} evidence document(s)
        </div>
      </div>
      <div class="section-box">
        <h4>Before you start (all required)</h4>
        <label class="check"><input type="checkbox" id="k1"> I understand the system never signs and this file is not a statutory audit report or a compliance certificate.</label>
        <label class="check"><input type="checkbox" id="k2"> I confirm I may store this client's data locally on this computer.</label>
        <label class="check"><input type="checkbox" id="k3"> I understand files are stored unencrypted in <code>data/</code> by default.</label>
      </div>
      <div class="wizard-foot">
        <div class="hint">Creating the engagement registers the intake file. It does not run the synthetic audit pipeline and does not generate an audit opinion.</div>
        <div style="display:flex;gap:8px"><button class="btn" id="w4-back" type="button">← Back</button><button class="btn btn-primary" id="w4-create" type="button" disabled>Create &amp; open engagement →</button></div>
      </div>
    </div>`;
  }

  function bindStep4() {
    const btn = $('#w4-create');
    const check = () => { btn.disabled = !($('#k1').checked && $('#k2').checked && $('#k3').checked); };
    ['k1', 'k2', 'k3'].forEach((id) => { $('#' + id).onchange = check; });
    $('#w4-back').onclick = () => { state.step = 3; renderWizard(); };
    btn.onclick = async () => {
      if (btn.disabled) return;
      btn.disabled = true; btn.textContent = 'Creating…';
      try {
        const r = await api('POST', `/api/entry/drafts/${state.draft.id}/commit`, { confirm: true, lightweight: state.lightweight });
        state.created = r.engagement;
        toast(`Engagement created. ${r.engagement.upload_count} files registered.`, 'success');
        await loadHome();
        renderWizard();
      } catch (e) { toast(e.message, 'error'); btn.disabled = false; btn.textContent = 'Create & open engagement →'; }
    };
  }

  function renderSuccess() {
    const e = state.created;
    return `<div class="card">
      <div class="card-kicker">ENGAGEMENT CREATED</div>
      <h3>${esc(e.client_name)} · FY${esc(String(e.year_end || '').slice(0, 4))} — registered</h3>
      <div class="msg-ok" style="margin-top:12px">Engagement created. ${esc(e.upload_count)} files registered locally. Open the engagement to compute shadow-audit analytics from the uploaded files.</div>
      <div class="kv" style="margin-top:14px">
        <div class="k">Status</div><div>${esc(e.status)} · staged for partner-led intake follow-up</div>
        <div class="k">Data mode</div><div>Local confidential — real client data</div>
        <div class="k">Partner</div><div>${esc(e.partner_name)} (human — L4 gate)</div>
        <div class="k">Files</div><div>${esc(e.upload_count)} registered · ${fmtBytes(e.total_bytes)} · SHA-256 recorded</div>
        <div class="k">Location</div><div><code>data/uploads/</code></div>
      </div>
      <div class="callout" style="margin-top:14px;font-size:12px;color:var(--text-2);background:var(--surface-2);border:1px solid var(--border);border-radius:10px;padding:10px 12px">Uploaded real-data engagements keep an intake register and validation record, and compute deterministic shadow-audit analytics from the uploaded files (all worksheets of a workbook; trial balance, general ledger, management accounts, prior-period comparative and derived cash flow statement, bank / AR ageing / inventory / PPE / payroll / related-party datasets, TB-GL tie-out, materiality, journal-entry analytics, MUS sampling, exception candidates, data-driven analytical workpapers, risks, data requests, review checks) with downloadable Excel workbook and findings memo. These are not an audit opinion, not a statutory audit file and not signed; evidence documents (PDF/DOCX/PPTX/TXT) are registered and text-extracted only, with no OCR.</div>
      <div class="wizard-foot">
        <div class="hint">Nothing leaves this computer.</div>
        <div style="display:flex;gap:8px"><button class="btn" id="succ-home" type="button">← Back to Clients &amp; Engagements</button><button class="btn btn-primary" id="succ-open" type="button">Open shadow-audit analytics →</button></div>
      </div>
    </div>`;
  }

  function bindSuccess() {
    $('#succ-home').onclick = backHome;
    $('#succ-open').onclick = () => { window.location.href = '/real?id=' + state.created.id; };
  }

  // ------------------------------------------------------------------ init
  function init() {
    $('#btn-privacy').onclick = showPrivacy;
    $('#btn-load-demo').onclick = loadDemo;
    $('#btn-new').onclick = startWizard;
    $('#btn-new-2').onclick = startWizard;
    $('#btn-wizard-back-home').onclick = backHome;
    $('#drawer-close').onclick = closeDrawer;
    $('#backdrop').onclick = closeDrawer;
    $('#home-search').oninput = (e) => { state.search = e.target.value; renderHome(); };
    $('#home-filter').onchange = (e) => { state.filter = e.target.value; renderHome(); };
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeDrawer(); });
    loadHome().catch((e) => toast(e.message, 'error'));
  }
  document.addEventListener('DOMContentLoaded', init);
})();
