// SPDX-License-Identifier: BUSL-1.1
// Copyright (c) 2027 Malwin T'ng Ming Wei
/* Partner Command Center — frontend controller (no framework, no build step). */
(() => {
  'use strict';

  // workpaper naming helper: every workpaper is shown by its file name
  // ("NPIL - <workpaper name> 2026"); the WP-xx code is never displayed.
  function wpName(ref) {
    const list = (state.overview && state.overview.workpapers) || [];
    const w = list.find((x) => x.workpaper_ref === ref);
    return w && w.display_name ? w.display_name : '';
  }

  const state = {
    engagements: [],
    currentId: null,
    overview: null,
    activeTab: 'overview',
    fsTab: 'sfp',
    pbcFilter: 'all',
    controlFilter: 'all',
    coverageFilter: 'all',
    jeShowAll: false,
    cache: { statements: null, pack: null, log: null, pbc: null, controls: null, je: null, coverage: null, methodology: null, programme: null, planningChecklists: null, completionChecklists: null, supporting: null, workpapers: {} },
    clFilter: 'all',
    clPack: 'all',
    progFilters: { phase: 'all', type: 'all', outcome: 'all', assertion: 'all', q: '' },
    tabLoading: false,
    tabError: null,
    tabRequestId: 0,
    runningAll: false,
    runningStage: null,
    resetting: false,
    deciding: false,
    seeding: false,
  };

  const NAV_GROUPS = [
    { label: 'Engagement', items: [
      { key: 'overview', label: 'Engagement Overview' },
      { key: 'methodology', label: 'ISA Methodology', countKey: 'isa_addressed' },
      { key: 'planning-checklists', label: 'Planning', countKey: 'planning_checklist_items' },
      { key: 'planning', label: 'Strategy, Risk & Materiality' },
    ] },
    { label: 'Fieldwork', items: [
      { key: 'programme', label: 'Audit Programme', countKey: 'programme_procedures' },
      { key: 'execution', label: 'Fieldwork Programme' },
      { key: 'pbc', label: 'Client Requests (PBC)', countKey: 'pbc_total' },
      { key: 'controls', label: 'Tests of Controls', countKey: 'controls_total' },
      { key: 'je', label: 'Journal Entry Testing', countKey: 'manual_journals' },
      { key: 'coverage', label: 'Risk Coverage', countKey: 'scorecard_total' },
      { key: 'workpapers', label: 'Working Papers', countKey: 'workpapers' },
      { key: 'exceptions', label: 'Misstatements & Findings', countKey: 'exceptions' },
      { key: 'statements', label: 'Financial Statements' },
    ] },
    { label: 'Completion', items: [
      { key: 'completion-checklists', label: 'Completion', countKey: 'completion_checklist_items' },
      { key: 'pack', label: 'Partner Review' },
      { key: 'deliverables', label: 'Reports & Exports', countKey: 'artifacts' },
    ] },
    { label: 'Assurance', items: [
      { key: 'supporting-workpapers', label: 'Supporting Workpapers', countKey: 'supporting_workpapers_total' },
      { key: 'trail', label: 'Audit Trail & Log', countKey: 'log_entries' },
    ] },
  ];

  const TABS = NAV_GROUPS.flatMap((group) => group.items);

  const NAV_ICONS = {
    overview: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>',
    'planning-checklists': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 8h8M8 12h6M8 16h4"/><path d="m15.5 16.2 1.4 1.4 2.4-2.6"/></svg>',
    'completion-checklists': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3h8M9 3v3h6V3"/><rect x="5" y="5" width="14" height="16" rx="2"/><path d="m8.5 13 2.2 2.2 4.8-4.8"/><path d="M8.5 19h7"/></svg>',
    methodology: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5z"/><path d="M4 5.5v16M8 7h8M8 11h8M8 15h5"/></svg>',
    planning: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="3.5"/><path d="M12 1.8v2.4M12 19.8v2.4M1.8 12h2.4M19.8 12h2.4"/></svg>',
    programme: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 4h8M9 3h6a1 1 0 0 1 1 1v1H8V4a1 1 0 0 1 1-1z"/><rect x="5" y="5" width="14" height="16" rx="2"/><path d="M9 10h6M9 14h6M9 18h3"/></svg>',
    execution: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6h11M9 12h11M9 18h11"/><path d="m3.5 6 1.3 1.3L7 5.2M3.5 12l1.3 1.3L7 11.2M3.5 18l1.3 1.3L7 17.2"/></svg>',
    pbc: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M8 6h11M8 12h11M8 18h7"/><path d="M3.5 6h1.2M3.5 12h1.2M3.5 18h1.2"/><circle cx="18" cy="18" r="3"/><path d="m16.8 18 0.9 0.9 1.6-1.8"/></svg>',
    controls: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3 5 6v5c0 4.2 2.9 7.4 7 9 4.1-1.6 7-4.8 7-9V6z"/><path d="m8.8 12 2.2 2.2 4.2-4.4"/></svg>',
    je: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9h4M7 13h4M7 17h6M15 8v8M13.3 14.2 15 16l1.7-1.8"/></svg>',
    coverage: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19V5M4 19h16"/><path d="m7 15 3.2-3.6 3 2.4L17.8 7.5"/><circle cx="18" cy="7" r="2"/></svg>',
    workpapers: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/></svg>',
    exceptions: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4 3.5 19h17z"/><path d="M12 10v4M12 17h.01"/></svg>',
    statements: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M5 20V10M12 20V4M19 20v-8"/><path d="M3 20h18"/></svg>',
    pack: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M3 12h18"/></svg>',
    deliverables: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M7 10l5 5 5-5M4 20h16"/></svg>',
    'supporting-workpapers': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M7 3h10a2 2 0 0 1 2 2v16H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z"/><path d="M9 3v5h6V3M9 12h6M9 16h4"/></svg>',
    trail: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l8 3v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6z"/><path d="m8.5 12 2.5 2.5 4.5-5"/></svg>',
  };

  const FS_TABS = [
    { key: 'sfp', label: 'Statement of Financial Position' },
    { key: 'pl', label: 'Profit or Loss' },
    { key: 'cash', label: 'Cash Flows' },
    { key: 'equity', label: 'Changes in Equity' },
    { key: 'notes', label: 'Notes' },
    { key: 'checks', label: 'Articulation Checks' },
  ];

  const STAGE_ACTORS = {
    intake: 'Acceptance & Intake Agent',
    planning: 'Planning & Strategy Agent',
    risk: 'Risk Assessment Agent',
    fieldwork_cash: 'Cash & Bank Agent',
    fieldwork_revenue: 'Revenue & Receivables Agent',
    fieldwork_purchases: 'Purchases & Payables Agent',
    fieldwork_ppe: 'PPE & Depreciation Agent',
    fieldwork_payroll_rp: 'Payroll & Related Parties Agent',
    statements: 'Financial Reporting Agent',
    review: 'Independent Review Agent',
    partner_pack: 'Reporting Agent',
  };

  const STATUS_META = {
    seeded: { label: 'Seeded — not started', cls: 'st-neutral' },
    in_progress: { label: 'In progress', cls: 'st-info' },
    in_review: { label: 'In review', cls: 'st-info' },
    awaiting_partner_decision: { label: 'Awaiting partner decision', cls: 'st-warn' },
    partner_approved: { label: 'Partner approved (synthetic)', cls: 'st-good' },
    partner_returned: { label: 'Returned to team', cls: 'st-warn' },
    partner_rejected: { label: 'Rejected by partner', cls: 'st-bad' },
    stage_failed: { label: 'Stage failed', cls: 'st-bad' },
  };

  const KEY_FIGURE_LABELS = {
    revenue: 'Revenue',
    gross_profit: 'Gross profit',
    operating_profit: 'Operating profit',
    profit_before_tax: 'Profit before tax',
    profit_for_year: 'Profit for the year',
    total_assets: 'Total assets',
    total_equity: 'Total equity',
    total_liabilities: 'Total liabilities',
    cash: 'Cash and equivalents',
    net_cash_operating: 'Net cash from operating',
    net_change_cash: 'Net change in cash',
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

  // ------------------------------------------------------------------ helpers
  function esc(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function money(value) {
    const n = Number(value || 0);
    const sign = n < 0 ? '-' : '';
    const digits = Math.abs(n) % 1 === 0 ? 0 : 2;
    return `${sign}$${Math.abs(n).toLocaleString('en-US', {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    })}`;
  }

  function qty(value, unit) {
    const u = unit || 'USD';
    if (u === 'USD') return money(value);
    const n = Number(value || 0);
    const digits = Math.abs(n) % 1 === 0 ? 0 : 2;
    const formatted = Math.abs(n).toLocaleString('en-US', {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
    const label = u === 'employees' ? (Math.abs(n) === 1 ? 'employee' : 'employees') : u;
    return `${n < 0 ? '-' : ''}${formatted} ${label}`;
  }

  function pct(value) {
    const n = Number(value || 0);
    return `${Math.round(n * 100)}%`;
  }

  function bytes(size) {
    const n = Number(size || 0);
    if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(1)} MB`;
    if (n >= 1024) return `${Math.round(n / 1024)} KB`;
    return `${n} B`;
  }

  function fmtTs(ts) {
    if (!ts) return '—';
    const d = new Date(ts);
    if (Number.isNaN(d.getTime())) return String(ts);
    return `${d.toLocaleString('en-US', {
      timeZone: 'UTC', month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false,
    })} UTC`;
  }

  function truncate(value, max = 140) {
    const s = String(value == null ? '' : value);
    return s.length > max ? `${s.slice(0, max - 1)}…` : s;
  }

  function hashShort(value, len = 12) {
    const s = String(value || '');
    if (!s) return '—';
    return s.length > len ? `${s.slice(0, len)}…` : s;
  }

  function fileExt(filename) {
    const m = String(filename || '').toLowerCase().match(/\.([a-z0-9]+)$/);
    return m ? m[1] : 'file';
  }

  function fileClass(filename) {
    const ext = fileExt(filename);
    return ['pdf', 'docx', 'xlsx', 'csv', 'json'].includes(ext) ? `file-${ext}` : 'file-json';
  }

  function statusMeta(status) {
    return STATUS_META[status] || {
      label: String(status || 'unknown').replace(/_/g, ' '),
      cls: 'st-neutral',
    };
  }

  function isDone(stage) {
    return stage && (stage.status === 'completed' || stage.status === 'completed_with_exceptions');
  }

  function severityPill(sev) {
    const s = String(sev || '');
    const cls = s === 'High' ? 'pill-high' : s === 'Medium' ? 'pill-medium' : 'pill-low';
    return `<span class="pill ${cls}">${esc(s || '—')}</span>`;
  }

  function matClassPill(matClass) {
    const s = String(matClass || '');
    let cls = 'pill-info';
    if (s.startsWith('Material')) cls = 'pill-high';
    else if (s.startsWith('Above performance')) cls = 'pill-medium';
    else if (s.startsWith('Below performance')) cls = 'pill-low';
    else if (s.startsWith('Clearly trivial')) cls = 'pill-info';
    return `<span class="pill ${cls}">${esc(s || 'Unclassified')}</span>`;
  }

  function wpStatusPill(status) {
    const s = String(status || '');
    let cls = 'pill-info';
    if (s === 'Passed') cls = 'pill-good';
    else if (s.toLowerCase().includes('exception')) cls = 'pill-open';
    else if (s.toLowerCase().includes('review')) cls = 'pill-info';
    return `<span class="pill ${cls}">${esc(s || '—')}</span>`;
  }

  function reviewerStatusPill(status) {
    const s = String(status || '');
    return `<span class="pill ${s === 'Passed' ? 'pill-passed' : 'pill-open'}">${esc(s || '—')}</span>`;
  }

  function chip(text, cls = '') {
    return `<span class="chip ${cls}">${esc(text)}</span>`;
  }

  function emptyNote(text) {
    return `<div class="empty-note">${text}</div>`;
  }

  function decisionMeta(decision) {
    if (!decision) return null;
    const d = String(decision.decision || '').toLowerCase();
    const map = {
      approved: { cls: 'approved', title: 'Partner decision recorded: APPROVED', blurb: 'The synthetic draft is cleared at the human gate. No report is signed or issued by the system.' },
      returned: { cls: 'returned', title: 'Partner decision recorded: RETURNED TO TEAM', blurb: 'The engagement is sent back for follow-up. Update workpapers or evidence, then re-run the relevant stages.' },
      rejected: { cls: 'rejected', title: 'Partner decision recorded: REJECTED', blurb: 'The draft is rejected at the human gate. A new engagement or a substantially revised file is required.' },
    };
    return { ...(map[d] || { cls: '', title: `Partner decision: ${d.toUpperCase()}`, blurb: '' }), raw: decision };
  }

  // ------------------------------------------------------------------ api
  async function api(method, path, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    }
    let res;
    try {
      res = await fetch(path, opts);
    } catch (err) {
      throw new Error(`Network error: ${err.message || 'unable to reach the local server'}`);
    }
    const text = await res.text();
    let data = {};
    if (text) {
      try { data = JSON.parse(text); } catch (_) { data = { error: text }; }
    }
    if (!res.ok) {
      throw new Error((data && data.error) || `Request failed (HTTP ${res.status})`);
    }
    return data;
  }

  // ------------------------------------------------------------------ toasts
  function toast(message, type = 'info', ms = 4200) {
    message = agentify(message);
    const wrap = $('#toast-wrap');
    if (!wrap) return;
    const el = document.createElement('div');
    el.className = `toast toast-${type}`;
    el.textContent = message;
    wrap.appendChild(el);
    window.setTimeout(() => {
      el.style.transition = 'opacity .25s ease, transform .25s ease';
      el.style.opacity = '0';
      el.style.transform = 'translateY(6px)';
      window.setTimeout(() => el.remove(), 280);
    }, ms);
  }

  // ------------------------------------------------------------------ cache
  function invalidateCache() {
    state.cache = { statements: null, pack: null, log: null, pbc: null, controls: null, je: null, coverage: null, methodology: null, programme: null, planningChecklists: null, completionChecklists: null, supporting: null, workpapers: {} };
    state.clFilter = 'all';
    state.clPack = 'all';
    state.pbcFilter = 'all';
    state.controlFilter = 'all';
    state.coverageFilter = 'all';
    state.jeShowAll = false;
    state.progFilters = { phase: 'all', type: 'all', outcome: 'all', assertion: 'all', q: '' };
    state.tabRequestId += 1;
    state.tabLoading = false;
  }

  function resetTabErrors() {
    state.tabError = null;
  }

  // ------------------------------------------------------------------ loading
  async function boot() {
    bindGlobalEvents();
    try {
      await loadEngagements();
    } catch (err) {
      toast(`Could not load engagements: ${err.message}`, 'error', 7000);
      state.engagements = [];
      state.overview = null;
      renderEmpty();
      updateTopbarControls();
    }
  }

  async function loadEngagements(preferId = null) {
    const data = await api('GET', '/api/engagements');
    state.engagements = data.engagements || [];
    if (!state.engagements.length) {
      state.currentId = null;
      state.overview = null;
      renderEmpty();
      updateTopbarControls();
      return;
    }
    const exists = (id) => id != null && state.engagements.some((e) => Number(e.id) === Number(id));
    let target = null;
    if (exists(preferId)) target = Number(preferId);
    else if (exists(state.currentId)) target = Number(state.currentId);
    else target = Number(state.engagements[0].id);
    await loadOverview(target);
  }

  function renderEngagementSelect() {
    const sel = $('#engagement-select');
    if (!sel) return;
    if (!state.engagements.length) {
      sel.innerHTML = '<option value="">No engagements</option>';
      return;
    }
    const liveProgress = state.overview && state.overview.engagement ? Number(state.overview.engagement.progress || 0) : null;
    sel.innerHTML = state.engagements.map((e) => {
      const isCurrent = Number(e.id) === Number(state.currentId);
      const selected = isCurrent ? ' selected' : '';
      const progress = isCurrent && liveProgress != null ? liveProgress : Number(e.progress || 0);
      const fy = String(e.year_end || '').slice(0, 4);
      const label = `${truncate(e.client_name, 24)} · ${fy ? `FY${fy}` : 'FY'} · ${progress}%`;
      return `<option value="${e.id}"${selected}>${esc(label)}</option>`;
    }).join('');
  }

  async function loadOverview(id) {
    if (id == null) return;
    try {
      const ov = await api('GET', `/api/engagements/${id}/overview`);
      state.currentId = Number(id);
      state.overview = ov;
      invalidateCache();
      resetTabErrors();
      renderAll();
    } catch (err) {
      toast(`Could not load engagement: ${err.message}`, 'error', 6500);
      if (!state.overview) {
        state.overview = null;
        renderEmpty();
        updateTopbarControls();
      }
    }
  }

  // ------------------------------------------------------------------ master render
  function renderAll() {
    if (!state.overview) {
      renderEmpty();
      updateTopbarControls();
      return;
    }
    const layout = $('#layout');
    if (layout) layout.classList.remove('no-engagement');
    const empty = $('#empty-state');
    const content = $('#workspace-content');
    if (empty) empty.classList.add('hidden');
    if (content) content.classList.remove('hidden');

    const validTab = TABS.some((t) => t.key === state.activeTab);
    if (!validTab) state.activeTab = 'overview';

    renderEngagementSelect();
    renderNav();
    renderBanner();
    renderKpis();
    renderTabContent();
    updateTopbarControls();
  }

  function renderEmpty() {
    const layout = $('#layout');
    if (layout) layout.classList.add('no-engagement');
    const content = $('#workspace-content');
    if (content) content.classList.add('hidden');
    const empty = $('#empty-state');
    if (!empty) return;
    const topSec = $('#topbar-section');
    if (topSec) topSec.textContent = 'Overview';
    renderNav();
    empty.classList.remove('hidden');
    empty.innerHTML = `
      <div class="empty-card">
        <div class="eyebrow">Autonomous Audit Firm</div>
        <h2>An ISA-first working file.<br>Partner-controlled judgement.</h2>
        <p class="lead">A complete, deterministic demonstration engagement for a synthetic client: eleven audit stages move the file from acceptance and planning through fieldwork, independent review and completion, with every working paper cross-referenced to the ISAs and a human partner as the only decision gate.</p>
        <div class="feature-grid">
          <div class="feature-tile"><b>Seven ISA phases, 43 working papers · 179 procedures</b><span>Workpaper files named by client and year (NPIL - Understanding the business entity and its environment 2026) — acceptance, strategy and risk, fieldwork (IPE/data reliability), reporting (report completion and TCWG), quality review and, at the bottom, completion (subsequent management accounts, internal audit and expert review).</span></div>
          <div class="feature-tile"><b>ISA map and execution</b><span>39 ISA and ISQM standards: mapping and execution are reported separately — performed on synthetic data, simulated, considered, partial, not performed or not applicable.</span></div>
          <div class="feature-tile"><b>Evidence-first working papers</b><span>Every misstatement links to a source file, row locator, exact excerpt and document SHA-256 hash.</span></div>
          <div class="feature-tile"><b>IFRS compliance checklist · ${esc(wpName('WP-22'))}</b><span>Draft IFRS statements (SFP, profit or loss, cash flows, equity roll-forward, notes) with statement-by-statement compliance conclusions and linked exceptions — honestly not yet in full compliance.</span></div>
          <div class="feature-tile"><b>Independent review and sign-off register</b><span>Recomputed materiality, verified evidence hashes, aggregated misstatements, open review points and sign-off left pending for the partner.</span></div>
          <div class="feature-tile"><b>Audit deliverables</b><span>Partner Review Pack, draft report, strategy and completion memoranda in DOCX/PDF, plus ISA, IFRS, plan, workpaper and scorecard workbooks.</span></div>
        </div>
        <div class="empty-actions">
          <button class="btn btn-primary" type="button" onclick="App.seedEngagement()">${state.seeding ? '<span class="spin">◌</span> Seeding…' : 'Seed synthetic engagement'}</button>
          <span class="empty-foot">Deterministic client: Northstar Precision Industries Ltd · FY 2025</span>
        </div>
        <div class="empty-foot">No real client data is accepted. Start the local server with <code>python -m app.server</code> and open this page in a browser.</div>
      </div>`;
  }

  // ------------------------------------------------------------------ topbar controls
  function updateTopbarControls() {
    const ov = state.overview;
    const busy = state.runningAll || Boolean(state.runningStage) || state.resetting || state.seeding;
    const stages = ov && Array.isArray(ov.stages) ? ov.stages : [];
    const pending = stages.filter((s) => !isDone(s)).length;
    const runBtn = $('#btn-run');
    const runIcon = $('#btn-run-icon');
    const runLabel = $('#btn-run-label');
    const resetBtn = $('#btn-reset');
    const sel = $('#engagement-select');

    if (runBtn && runIcon && runLabel) {
      runBtn.disabled = !ov || busy || pending === 0;
      if (state.runningAll) {
        runIcon.innerHTML = '<span class="spin">◌</span>';
        runLabel.textContent = 'Running audit stages…';
      } else if (state.runningStage) {
        runIcon.innerHTML = '<span class="spin">◌</span>';
        runLabel.textContent = 'Running stage…';
      } else {
        runIcon.textContent = '▶';
        if (!ov) runLabel.textContent = 'Run audit stages';
        else if (pending === 0) runLabel.textContent = 'All stages complete';
        else if (pending === stages.length) runLabel.textContent = 'Run audit stages';
        else runLabel.textContent = `Run ${pending} pending stage${pending === 1 ? '' : 's'}`;
      }
    }
    if (resetBtn) {
      resetBtn.disabled = !ov || busy;
      resetBtn.textContent = state.resetting ? 'Resetting…' : 'Reset';
    }
    if (sel) sel.disabled = busy || !state.engagements.length;
  }

  // ------------------------------------------------------------------ banner
  function renderBanner() {
    const el = $('#engagement-banner');
    if (!el) return;
    const ov = state.overview;
    const en = ov.engagement || {};
    const stats = ov.stats || {};
    const meta = statusMeta(en.status);
    const progress = Math.max(0, Math.min(100, Number(en.progress || 0)));
    const subtle = en.status === 'awaiting_partner_decision'
      ? 'Human partner gate is open — the system never signs.'
      : en.status === 'partner_approved'
        ? 'Synthetic partner approval recorded — no report issued.'
        : en.status === 'seeded'
          ? 'No audit procedures have run yet.'
          : `Current stage: ${en.current_stage || '—'}`;

    el.innerHTML = `
      <div class="engagement-banner">
        <div>
          <div class="banner-kicker"><span class="dot"></span>Engagement · FY${esc(String(en.year_end || '').slice(0, 4))} · Draft file</div>
          <div class="banner-title">${esc(en.client_name || 'Synthetic client')}</div>
          <div class="meta-row">
            <span class="meta-item">Year end ${esc(en.year_end || '—')}</span>
            <span class="meta-item">${esc(en.framework || '—')}</span>
            <span class="meta-item">IFRS · ISA procedures</span>
            <span class="meta-item">${stats.documents || 0} source documents</span>
            <span class="meta-item">${stats.workpapers || 0} workpapers</span>
            <span class="meta-item">Updated ${esc(fmtTs(en.updated_at))}</span>
          </div>
        </div>
        <div class="banner-right">
          <span class="status-pill ${meta.cls}">${esc(meta.label)}</span>
          <div class="progress-line">
            <div class="progress-track"><div class="progress-fill" style="width:${progress}%"></div></div>
            <span class="progress-label">${progress}%</span>
          </div>
          <div class="banner-subtle">${esc(subtle)}</div>
        </div>
      </div>`;
  }

  // ------------------------------------------------------------------ KPI cards
  function renderKpis() {
    const el = $('#kpi-grid');
    if (!el) return;
    const ov = state.overview;
    const en = ov.engagement || {};
    const stats = ov.stats || {};
    const mat = en.materiality || {};
    const agg = ov.aggregate || {};
    const ev = ov.evidence_verification;
    const planted = ov.planted_evaluation || {};

    const matSub = mat.overall
      ? `Performance ${money(mat.performance)} · Clearly trivial ${money(mat.trivial)}`
      : 'Materiality is set in the Planning stage.';

    const excSub = `${stats.high || 0} high · ${stats.medium || 0} medium · ${stats.low || 0} low · ${stats.workpapers || 0} workpapers`;

    const aggSub = agg.profit_overstatement
      ? `Net assets over ${money(agg.assets_net_overstatement)} · liabilities understated ${money(agg.liabilities_net_understatement)}${agg.identity_holds ? ' · identity holds' : ' · identity differs'}`
      : 'No misstatements aggregated yet.';

    let evValue;
    let evSub;
    if (ev && ev.total) {
      evValue = `${ev.verified}/${ev.total}`;
      evSub = `Evidence links verified · audit log chain ${stats.log_valid ? 'valid' : 'BROKEN'} (${stats.log_entries || 0} entries)`;
    } else {
      evValue = `${stats.evidence || 0} hashed`;
      evSub = `Audit log chain ${stats.log_valid ? 'valid' : 'not yet verified'} · ${stats.log_entries || 0} entries`;
    }

    const plantedValue = planted.expected_total
      ? `${planted.detected_expected}/${planted.expected_total}`
      : `${stats.planted_detected || 0}/${stats.planted_expected || 0}`;
    const plantedSub = planted.expected_total
      ? `${planted.all_detected ? 'All expected errors detected' : `${(planted.missed || []).length} missed`} · false positives ${(planted.false_positives || []).length} · recall ${pct(planted.recall || 0)}`
      : 'Complete fieldwork to evaluate planted errors.';

    const cards = [
      { label: 'Overall materiality', value: money(mat.overall || 0), sub: matSub, cls: 'kpi-gold' },
      { label: 'Exceptions detected', value: String(stats.exceptions || 0), sub: excSub, cls: 'kpi-rose' },
      { label: 'Aggregate profit overstatement', value: money(agg.profit_overstatement || 0), sub: aggSub, cls: 'kpi-amber' },
      { label: 'Evidence & audit trail', value: evValue, sub: evSub, cls: 'kpi-green' },
      { label: 'Planted error recall', value: plantedValue, sub: plantedSub, cls: 'kpi-blue' },
    ];

    el.innerHTML = cards.map((c) => `
      <div class="kpi-card ${c.cls}">
        <div class="kpi-label">${esc(c.label)}</div>
        <div class="kpi-value">${esc(c.value)}</div>
        <div class="kpi-sub">${esc(c.sub)}</div>
      </div>`).join('');
  }

  // ------------------------------------------------------------------ stages
  function renderStagesHtml() {
    const ov = state.overview;
    const stages = ((ov && ov.stages) || []).slice().sort((a, b) => Number(a.stage_no) - Number(b.stage_no));
    const busy = state.runningAll || Boolean(state.runningStage) || state.resetting;

    return stages.map((s, i) => {
      const done = isDone(s);
      const prevDone = i === 0 || isDone(stages[i - 1]);
      const localRunning = state.runningStage === s.stage_key || s.status === 'running';
      const failed = !localRunning && s.status === 'failed';
      const canRun = !done && !localRunning && prevDone && !busy;
      const cls = localRunning ? 'stage-running'
        : done && Number(s.exceptions_found || 0) > 0 ? 'stage-exceptions'
        : done ? 'stage-completed'
        : failed ? 'stage-failed'
        : 'stage-pending';
      const dot = localRunning ? '<span class="spin">◌</span>'
        : done ? '✓'
        : failed ? '!'
        : String(s.stage_no).padStart(2, '0');
      const badge = Number(s.exceptions_found || 0) > 0
        ? `<span class="stage-badge">${esc(s.exceptions_found)}</span>` : '';
      const metaLine = `${STAGE_ACTORS[s.stage_key] || 'Audit team'}${s.finished_at ? ` · ${fmtTs(s.finished_at)}` : localRunning ? ' · in progress' : ''}`;
      const title = canRun ? 'Run this stage' : done ? 'Stage complete' : localRunning ? 'Stage running' : 'Complete the previous stage first';
      return `
        <div class="stage-item ${cls}${canRun ? ' is-runnable' : ''}" ${canRun ? `data-stage-run="${esc(s.stage_key)}"` : ''} title="${esc(title)}">
          <div class="stage-rail">
            <div class="stage-dot">${dot}</div>
            <div class="stage-line"></div>
          </div>
          <div class="stage-body">
            <div class="stage-top">
              <span class="stage-no">${String(s.stage_no).padStart(2, '0')}</span>
              <span class="stage-label">${esc(s.label)}</span>
              ${badge}
            </div>
            <div class="stage-meta">${esc(metaLine)}</div>
            <div class="stage-summary">${esc(s.summary || (localRunning ? 'Procedures are being performed…' : 'Pending. Click to run once the previous stage is complete.'))}</div>
          </div>
        </div>`;
    }).join('');
  }

  function renderStages() {
    const ov = state.overview;
    if (!ov) return;
    const stages = ov.stages || [];
    const doneCount = stages.filter(isDone).length;
    const countEl = $('#stage-count');
    if (countEl) countEl.textContent = `${doneCount}/${stages.length}`;
    const el = $('#stage-list');
    if (el) el.innerHTML = renderStagesHtml();
  }

  // ------------------------------------------------------------------ navigation
  function renderNav() {
    const el = $('#nav');
    if (el) {
      const ov = state.overview;
      const stats = (ov && ov.stats) || {};
      el.innerHTML = NAV_GROUPS.map((group) => `
        <div class="nav-group">
          <div class="nav-label">${esc(group.label)}</div>
          ${group.items.map((item) => {
            const active = item.key === state.activeTab;
            const count = item.countKey && ov ? Number(stats[item.countKey] || 0) : null;
            const warn = item.key === 'exceptions' && count ? ' warn' : '';
            return `<button class="nav-item${active ? ' active' : ''}" type="button" data-tab="${esc(item.key)}" aria-current="${active ? 'page' : 'false'}">
              <span class="nav-icon" aria-hidden="true">${NAV_ICONS[item.key] || ''}</span>
              <span class="nav-text">${esc(item.label)}</span>
              ${count != null ? `<span class="nav-count${warn}">${count}</span>` : ''}
            </button>`;
          }).join('')}
        </div>`).join('');
    }

    const side = $('#side-engagement');
    if (side) {
      const ov = state.overview;
      if (!ov) {
        side.innerHTML = '<div class="side-eng-empty">No engagement loaded</div>';
      } else {
        const en = ov.engagement || {};
        const meta = statusMeta(en.status);
        side.innerHTML = `
          <div class="side-eng-label">Current engagement</div>
          <div class="side-eng-name">${esc(en.client_name || 'Synthetic client')}</div>
          <div class="side-eng-meta">Financial year end ${esc(en.year_end || '—')}</div>
          <div class="side-eng-status"><span class="status-dot ${meta.cls}"></span><span>${esc(meta.label)}</span></div>`;
      }
    }

  }

  function selectTab(tab) {
    if (!TABS.some((t) => t.key === tab)) return;
    if (!state.overview) return;
    if (state.runningAll) {
      toast('Audit fieldwork is running — the workspace will update as each stage finishes.', 'info');
      return;
    }
    if (tab === state.activeTab) {
      closeDrawer();
      return;
    }
    closeDrawer();
    state.activeTab = tab;
    state.tabError = null;
    state.tabLoading = false;
    state.tabRequestId += 1;
    renderAll();
  }

  function lazyKeyFor(tab) {
    if (tab === 'statements') return 'statements';
    if (tab === 'pack') return 'pack';
    if (tab === 'trail') return 'log';
    if (tab === 'pbc') return 'pbc';
    if (tab === 'controls') return 'controls';
    if (tab === 'je') return 'je';
    if (tab === 'coverage') return 'coverage';
    if (tab === 'methodology') return 'methodology';
    if (tab === 'programme') return 'programme';
    if (tab === 'planning-checklists') return 'planningChecklists';
    if (tab === 'completion-checklists') return 'completionChecklists';
    if (tab === 'supporting-workpapers') return 'supporting';
    return null;
  }

  const LAZY_LABELS = {
    statements: 'financial statements',
    pack: 'Partner Review Pack',
    log: 'audit trail',
    pbc: 'PBC desk',
    controls: 'tests of controls',
    je: 'manual journal analytics',
    coverage: 'risk coverage scorecard',
    methodology: 'ISA methodology',
    programme: 'audit programme',
    'planning-checklists': 'planning checklists',
    'completion-checklists': 'completion checklists',
    'supporting-workpapers': 'supporting workpapers',
  };

  // Turn cross-references in rendered text into clickable links:
  // WP-xx -> workpaper file name (opens the workpaper), EX-xx -> exception drawer,
  // PBC-xx -> PBC drawer, C-xx -> control drawer, RV-xx -> partner review note,
  // R-xx -> risk coverage drawer. Nothing is left as plain text.
  const REF_TOKEN = /\b(WP-\d\d(?:\.\d+)?|PBC-\d\d|EX-\d\d|RV-\d\d|C-\d\d|R-\d\d)\b/g;

  // standard journal entry convention: adjustments are logged as CJE (client entry, persuaded by the auditor),
  // AJE (auditor entry - rare, only when the client refuses) or RJE (reclassification, SOPL->SOPL or SOFP->SOFP,
  // no effect on retained earnings). EX-xx are the engine's internal finding IDs and are never displayed;
  // the related-party disclosure-only item is tracked as CJE-05 (client agrees to amend the disclosure).
  const JE_LABEL = { 'EX-01': 'CJE-01', 'EX-02': 'RJE-01', 'EX-03': 'RJE-02', 'EX-04': 'CJE-02', 'EX-05': 'CJE-03', 'EX-06': 'CJE-04', 'EX-07': 'CJE-05' };
  function jeLabel(ref) { return JE_LABEL[ref] || ref; }
  const JE_LABEL_REV = Object.fromEntries(Object.entries(JE_LABEL).map(([ex, je]) => [je, ex]));
  // AI agent names: role labels such as "Audit Senior — Revenue & Receivables" are shown as "<cycle> Agent".
  const AGENT_ROLES = [
    ['Audit Senior — Acceptance & Intake', 'Acceptance & Intake Agent'],
    ['Audit Senior — Cash & Bank', 'Cash & Bank Agent'],
    ['Audit Senior — Revenue & Receivables', 'Revenue & Receivables Agent'],
    ['Audit Senior — Purchases & Payables', 'Purchases & Payables Agent'],
    ['Audit Senior — PPE & Depreciation', 'PPE & Depreciation Agent'],
    ['Audit Senior — Payroll & Related Parties', 'Payroll & Related Parties Agent'],
    ['Audit Senior — Payroll', 'Payroll Agent'],
    ['Audit Senior — Journal Entry Testing', 'Journal Entry Testing Agent'],
    ['Audit Senior — Controls Testing', 'Controls Testing Agent'],
    ['Audit Senior — Sampling & Testing', 'Sampling & Testing Agent'],
    ['Audit Senior — Data Analytics', 'Data Analytics Agent'],
    ['Audit Manager — Planning', 'Planning & Strategy Agent'],
    ['Audit Manager — Risk Assessment', 'Risk Assessment Agent'],
    ['Audit Manager — Completion', 'Completion Agent'],
    ['Engagement Reporting Team', 'Reporting Agent'],
    ['Financial Reporting Specialist', 'Financial Reporting Agent'],
    ['Engagement Quality Reviewer', 'Quality Review Agent'],
    ['Independent Reviewer', 'Independent Review Agent'],
    ['PBC Desk Reviewer', 'PBC Desk Agent'],
    ['Quality & Risk Reviewer', 'Quality & Risk Agent'],
  ];
  function agentify(s) {
    let out = String(s == null ? '' : s);
    AGENT_ROLES.forEach(([a, b]) => { out = out.split(a).join(b); });
    out = out.replace(/Client Controller/g, 'Client Controller (human)');
    return out;
  }
  function jeText(s) { return String(s == null ? '' : s).replace(/\bEX-(\d\d)\b/g, (m, n) => JE_LABEL['EX-' + n] || m); }

  function makeRefNode(tok, wpById) {
    const el = document.createElement('button');
    el.type = 'button';
    el.className = 'ref-link';
    if (tok.startsWith('WP-')) {
      const w = wpById[tok.slice(0, 5)];
      if (w) {
        el.setAttribute('data-wp', w.id);
        el.textContent = w.display_name || tok;
        el.title = 'Open workpaper file';
        return el;
      }
    } else if (tok.startsWith('EX-')) { el.setAttribute('data-ex', tok); el.textContent = jeLabel(tok); el.title = 'Open journal entry ' + jeLabel(tok) + ' (internal ref ' + tok + ')'; return el; }
    else if (tok.startsWith('PBC-')) { el.setAttribute('data-pbc', tok); el.title = 'Open PBC request ' + tok; }
    else if (tok.startsWith('C-')) { el.setAttribute('data-control', tok); el.title = 'Open control ' + tok; }
    else if (tok.startsWith('RV-')) { el.setAttribute('data-rv', tok); el.title = 'Open reviewer note ' + tok + ' in Partner Review'; }
    else if (tok.startsWith('R-')) { el.setAttribute('data-risk', tok); el.title = 'Open risk ' + tok + ' in Risk Coverage'; }
    el.textContent = tok;
    return el;
  }

  function localizeWpRefs(root) {
    if (!root || !state.overview) return;
    const wpById = {};
    (state.overview.workpapers || []).forEach((w) => { wpById[w.workpaper_ref] = w; });
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    const nodes = [];
    while (walker.nextNode()) {
      const n = walker.currentNode;
      const p = n.parentElement;
      if (!p) continue;
      if (p.closest('a,button,code,script,style,textarea,select,option')) {
        if (n.nodeValue) { let v = agentify(n.nodeValue); if (/\bEX-\d\d\b/.test(v)) v = jeText(v); n.nodeValue = v; }
        continue;
      }
      if (n.nodeValue) { n.nodeValue = agentify(n.nodeValue); REF_TOKEN.lastIndex = 0; if (REF_TOKEN.test(n.nodeValue)) nodes.push(n); }
    }
    root.querySelectorAll('[title],[aria-label],[placeholder]').forEach((el) => {
      ['title', 'aria-label', 'placeholder'].forEach((attr) => {
        const v = el.getAttribute(attr);
        if (v) { const nv = agentify(v); if (nv !== v) el.setAttribute(attr, nv); }
      });
    });
    nodes.forEach((n) => {
      const text = n.nodeValue;
      const frag = document.createDocumentFragment();
      let last = 0;
      let m;
      REF_TOKEN.lastIndex = 0;
      while ((m = REF_TOKEN.exec(text))) {
        if (m.index > last) frag.appendChild(document.createTextNode(text.slice(last, m.index)));
        frag.appendChild(makeRefNode(m[0], wpById));
        last = m.index + m[0].length;
      }
      if (last < text.length) frag.appendChild(document.createTextNode(text.slice(last)));
      if (n.parentNode) n.parentNode.replaceChild(frag, n);
    });
  }

  function renderTabContent() {
    renderTabContentRaw();
    localizeWpRefs($('#tab-content'));
  }

  function renderTabContentRaw() {
    const el = $('#tab-content');
    if (!el || !state.overview) return;
    const tab = state.activeTab;
    const overviewHeader = $('#overview-header');
    if (overviewHeader) overviewHeader.classList.toggle('hidden', tab !== 'overview');
    const activeNav = TABS.find((t) => t.key === tab);
    const topSec = $('#topbar-section');
    if (topSec && activeNav) topSec.textContent = activeNav.label;

    if (tab === 'overview') {
      el.innerHTML = renderOverviewTab();
      return;
    }
    if (tab === 'planning') {
      el.innerHTML = renderPlanningTab();
      return;
    }
    if (tab === 'execution') {
      el.innerHTML = renderExecutionTab();
      return;
    }
    if (tab === 'deliverables') {
      el.innerHTML = renderDeliverablesTab();
      return;
    }

    const lazyKey = lazyKeyFor(tab);
    if (lazyKey) {
      if (state.tabError) {
        el.innerHTML = renderTabError();
        return;
      }
      if (state.cache[lazyKey] === null) {
        el.innerHTML = `<div class="loading-block"><span class="spinner">◌</span> Loading ${esc(LAZY_LABELS[tab] || 'section')}…</div>`;
        if (!state.tabLoading) {
          window.setTimeout(() => {
            if (state.activeTab === tab && state.cache[lazyKey] === null && !state.tabLoading && state.currentId != null) {
              loadTabData(tab);
            }
          }, 0);
        }
        return;
      }
    }

    if (tab === 'workpapers') el.innerHTML = renderWorkpapersTab();
    else if (tab === 'exceptions') el.innerHTML = renderExceptionsTab();
    else if (tab === 'statements') el.innerHTML = renderStatementsTab(state.cache.statements);
    else if (tab === 'pack') el.innerHTML = renderPackTab(state.cache.pack);
    else if (tab === 'trail') el.innerHTML = renderTrailTab(state.cache.log);
    else if (tab === 'pbc') el.innerHTML = renderPbcTab(state.cache.pbc);
    else if (tab === 'controls') el.innerHTML = renderControlsTab(state.cache.controls);
    else if (tab === 'je') el.innerHTML = renderJeTab(state.cache.je);
    else if (tab === 'coverage') el.innerHTML = renderCoverageTab(state.cache.coverage);
    else if (tab === 'methodology') el.innerHTML = renderMethodologyTab(state.cache.methodology);
    else if (tab === 'programme') el.innerHTML = renderProgrammeTab(state.cache.programme);
    else if (tab === 'planning-checklists') el.innerHTML = renderChecklistsTab(state.cache.planningChecklists, 'planning');
    else if (tab === 'completion-checklists') el.innerHTML = renderChecklistsTab(state.cache.completionChecklists, 'completion');
    else if (tab === 'supporting-workpapers') el.innerHTML = renderSupportingWorkpapersTab(state.cache.supporting);
  }

  function renderTabError() {
    const label = LAZY_LABELS[state.activeTab] || 'section';
    return `
      <div class="empty-note">
        <strong>Could not load the ${esc(label)}.</strong><br>
        ${esc(state.tabError || 'Unknown error')}<br>
        <button class="btn btn-ghost btn-sm" type="button" data-retry-tab="1" style="margin-top:11px">Retry</button>
      </div>`;
  }

  function retryActiveTab() {
    const key = lazyKeyFor(state.activeTab);
    if (!key) return;
    state.cache[key] = null;
    state.tabError = null;
    state.tabLoading = false;
    state.tabRequestId += 1;
    renderTabContent();
  }

  async function loadTabData(tab) {
    const key = lazyKeyFor(tab);
    const id = state.currentId;
    if (!key || id == null) return;
    const req = ++state.tabRequestId;
    state.tabLoading = true;
    state.tabError = null;
    renderTabContent();
    try {
      let data;
      if (tab === 'statements') data = await api('GET', `/api/engagements/${id}/statements`);
      else if (tab === 'pack') data = await api('GET', `/api/engagements/${id}/review-pack`);
      else if (tab === 'pbc') data = await api('GET', `/api/engagements/${id}/pbc`);
      else if (tab === 'controls') data = await api('GET', `/api/engagements/${id}/controls`);
      else if (tab === 'je') data = await api('GET', `/api/engagements/${id}/je-analysis`);
      else if (tab === 'coverage') data = await api('GET', `/api/engagements/${id}/scorecard`);
      else if (tab === 'methodology') data = await api('GET', `/api/engagements/${id}/methodology`);
      else if (tab === 'programme') data = await api('GET', `/api/engagements/${id}/programme`);
      else if (tab === 'planning-checklists') data = await api('GET', `/api/engagements/${id}/planning-checklists`);
      else if (tab === 'completion-checklists') data = await api('GET', `/api/engagements/${id}/completion-checklists`);
      else if (tab === 'supporting-workpapers') data = await api('GET', `/api/engagements/${id}/supporting-workpapers`);
      else data = await api('GET', `/api/engagements/${id}/audit-log`);
      if (req !== state.tabRequestId || state.currentId !== id) return;
      state.cache[key] = data;
    } catch (err) {
      if (req === state.tabRequestId && state.currentId === id) state.tabError = err.message || 'Unknown error';
    } finally {
      if (req === state.tabRequestId && state.currentId === id) {
        state.tabLoading = false;
        if (state.activeTab === tab) renderTabContent();
      }
    }
  }

  // ------------------------------------------------------------------ overview tab
  function renderOverviewTab() {
    const ov = state.overview;
    const stats = ov.stats || {};
    const en = ov.engagement || {};
    const pack = ov.review_pack;
    const agg = ov.aggregate || {};
    const mat = (ov.engagement || {}).materiality || {};
    const kf = ov.key_figures;
    const stages = (ov.stages || []).slice().sort((a, b) => Number(a.stage_no) - Number(b.stage_no));
    const done = stages.filter(isDone).length;
    const total = stages.length || 11;
    const progress = total ? Math.round((done / total) * 100) : 0;
    const nextStage = stages.find((s) => !isDone(s));
    const busy = state.runningAll || Boolean(state.runningStage) || state.resetting;

    // ---- draft conclusion
    let conclusionHtml;
    if (pack && pack.draft_opinion) {
      const op = pack.draft_opinion;
      const qualified = Boolean(op.qualified);
      const aggProfit = Number(agg.profit_overstatement || 0);
      const openChallenges = Number(pack.reviewer_open_challenges || 0);
      const chips = [
        chip(`Profit overstatement ${money(aggProfit)} vs materiality ${money(op.overall_materiality)}`, aggProfit > Number(op.overall_materiality || 0) ? 'chip-rose' : 'chip-green'),
        chip(`${stats.exceptions || 0} exceptions · ${stats.high || 0} high`, 'chip-gold'),
        chip(`${openChallenges} open reviewer challenge${openChallenges === 1 ? '' : 's'}`, openChallenges > 0 ? 'chip-gold' : 'chip-green'),
      ].join('');
      conclusionHtml = `
        <div class="subcard emphasis">
          <div class="card-head">
            <div>
              <div class="card-kicker">Draft conclusion</div>
              <div class="card-title">Independent Auditor's Report — draft only</div>
              <div class="card-sub">Generated ${esc(fmtTs(pack.generated_at))} · not signed, not issued</div>
            </div>
            <button class="card-link" type="button" data-tab="pack">Open Partner Review →</button>
          </div>
          <div class="opinion-type ${qualified ? 'qualified' : 'unmodified'}">${esc(op.type || 'Draft opinion')}</div>
          <p class="opinion-text">${esc(truncate(op.opinion_paragraph || '', 430))}</p>
          <div class="chip-row">${chips}</div>
          <div class="card-actions">
            <button class="btn btn-primary btn-sm" type="button" data-tab="pack">Review partner file</button>
            <button class="btn btn-ghost btn-sm" type="button" data-tab="deliverables">Download deliverables</button>
          </div>
        </div>`;
    } else {
      conclusionHtml = `
        <div class="subcard emphasis">
          <div class="card-head">
            <div>
              <div class="card-kicker">Draft conclusion</div>
              <div class="card-title">${done === 0 ? 'The engagement is ready to run' : 'The audit file is still in progress'}</div>
              <div class="card-sub">${done}/${total} stages complete</div>
            </div>
          </div>
          ${emptyNote(`<strong>${done === 0 ? 'No audit procedures have run yet.' : `${total - done} stage${total - done === 1 ? '' : 's'} remaining.`}</strong> Run the 11-stage audit workflow to produce workpapers, exceptions, financial statements, the independent review and the Partner Review Pack.`)}
          <div class="card-actions">
            <button class="btn btn-primary btn-sm" type="button" onclick="App.runAll()" ${busy ? 'disabled' : ''}>▶ Run audit stages</button>
            <button class="btn btn-ghost btn-sm" type="button" data-tab="execution">Open fieldwork programme →</button>
          </div>
        </div>`;
    }

    // ---- workflow progress
    const segments = stages.map((s) => {
      const cls = isDone(s) ? (Number(s.exceptions_found || 0) > 0 ? 'seg-warn' : 'seg-done') : 'seg-pending';
      return `<span class="wf-seg ${cls}" title="${esc(`${s.stage_no}. ${s.label}`)}"></span>`;
    }).join('');
    const workflowHtml = `
      <div class="subcard">
        <div class="card-head">
          <div>
            <div class="card-kicker">Fieldwork programme</div>
            <div class="card-title">${done}/${total} stages complete</div>
            <div class="card-sub">${nextStage ? `Next up: ${esc(nextStage.label)}` : 'All stages are complete — the file is awaiting partner review.'}</div>
          </div>
          <button class="card-link" type="button" data-tab="execution">Open programme →</button>
        </div>
        <div class="wf-bar">${segments}</div>
        <div class="wf-legend">
          <span><i class="wf-dot seg-done"></i>Completed</span>
          <span><i class="wf-dot seg-warn"></i>With exceptions</span>
          <span><i class="wf-dot seg-pending"></i>Pending</span>
          <span class="spacer"></span><strong>${progress}%</strong>
        </div>
      </div>`;

    // ---- at a glance
    const matRows = mat.overall
      ? [['Overall', mat.overall], ['Performance', mat.performance], ['Clearly trivial', mat.trivial]]
        .map(([label, val]) => `<div class="glance-row"><span>${esc(label)} materiality</span><span class="mono">${esc(money(val))}</span></div>`).join('')
      : '<div class="glance-empty">Materiality is set during the Planning stage.</div>';
    const kfOrder = ['revenue', 'profit_for_year', 'total_assets', 'cash'];
    const kfRows = kf && Object.keys(kf).length
      ? kfOrder.filter((k) => k in kf)
        .map((k) => `<div class="glance-row"><span>${esc(KEY_FIGURE_LABELS[k] || k)}</span><span class="mono">${esc(money(kf[k]))}</span></div>`).join('')
      : '<div class="glance-empty">Key figures appear once the Financial Statements stage has run.</div>';
    const glanceHtml = `
      <div class="subcard">
        <div class="card-head">
          <div><div class="card-kicker">At a glance</div><div class="card-title">Materiality &amp; financials</div></div>
          <button class="card-link" type="button" data-tab="planning">Strategy &amp; risk →</button>
        </div>
        <div class="glance-group">${matRows}</div>
        <div class="section-label">Key figures</div>
        <div class="glance-group">${kfRows}</div>
        <div class="glance-links">
          <button class="card-link" type="button" data-tab="statements">Financial statements →</button>
          <button class="card-link" type="button" data-tab="exceptions">Exceptions (${(ov.exceptions || []).length}) →</button>
        </div>
      </div>`;

    // ---- reviewer challenges
    const openNotes = (ov.reviewer_notes || []).filter((n) => n.status === 'Open');
    const reviewerHtml = openNotes.length ? `
      <div class="subcard">
        <div class="card-head">
          <div>
            <div class="card-kicker">Independent review</div>
            <div class="card-title">Open reviewer challenges</div>
            <div class="card-sub">${openNotes.length} open item${openNotes.length === 1 ? '' : 's'} for partner follow-up</div>
          </div>
          <button class="card-link" type="button" data-tab="pack">Open Partner Review →</button>
        </div>
        <div class="reviewer-mini-list">
          ${openNotes.map((n) => `
            <div class="reviewer-mini">
              <div class="reviewer-mini-top"><span class="reviewer-id">${esc(n.id)} · ${esc(wpName(n.workpaper_ref))}</span>${reviewerStatusPill(n.status)}</div>
              <div class="reviewer-text">${esc(truncate(n.challenge || '', 132))}</div>
            </div>`).join('')}
        </div>
      </div>` : `
      <div class="subcard">
        <div class="card-head">
          <div><div class="card-kicker">Independent review</div><div class="card-title">Reviewer challenges</div></div>
          <button class="card-link" type="button" data-tab="pack">Open Partner Review →</button>
        </div>
        ${emptyNote(ov.reviewer_notes && ov.reviewer_notes.length
          ? 'No open reviewer challenges — all items are resolved or passed.'
          : 'Reviewer challenges appear once the Independent Review stage has completed.')}
      </div>`;

    // ---- deliverables quick access
    const artifacts = ov.artifacts || [];
    const featured = artifacts.slice(0, 4);
    const deliverablesHtml = artifacts.length ? `
      <div class="subcard">
        <div class="card-head">
          <div>
            <div class="card-kicker">Deliverables</div>
            <div class="card-title">${artifacts.length} files ready to download</div>
            <div class="card-sub">DOCX · PDF · XLSX · CSV · JSON</div>
          </div>
          <button class="card-link" type="button" data-tab="deliverables">View all ${artifacts.length} deliverables →</button>
        </div>
        <div class="artifact-list compact">
          ${featured.map((a) => `
            <a class="artifact-item" href="${esc(a.download_url)}" download title="Download ${esc(a.filename)}">
              <span class="file-badge ${fileClass(a.filename)}">${esc(fileExt(a.filename).toUpperCase())}</span>
              <span class="file-meta"><span class="file-name">${esc(a.filename)}</span><span class="file-sub">${esc(bytes(a.size))}</span></span>
              <span class="dl-icon">↓</span>
            </a>`).join('')}
        </div>
      </div>` : `
      <div class="subcard">
        <div class="card-head"><div><div class="card-kicker">Deliverables</div><div class="card-title">Deliverables</div></div></div>
        ${emptyNote('No deliverables generated yet. They are produced when the Partner Review Pack stage completes.')}
      </div>`;

    // ---- assurance desks (PBC / controls / JE)
    const assuranceHtml = `
      <div class="assurance-grid">
        <div class="subcard assurance-card">
          <div class="card-head" style="margin-bottom:6px">
            <div><div class="card-kicker">PBC desk</div><div class="card-title">Client requests reconciled</div></div>
            <button class="card-link" type="button" data-tab="pbc">Open →</button>
          </div>
          <div class="assurance-main">${stats.pbc_approved || 0}<small>/${stats.pbc_total || 0} approved</small></div>
          <div class="card-sub">${stats.pbc_agreed || 0} agreed to TB / GL · ${stats.pbc_exception_linked_differences || 0} differences linked to exceptions · ${stats.pbc_scope_limitations || 0} scope limitation carried to RV-05 · ${stats.pbc_messages || 0} desk messages</div>
        </div>
        <div class="subcard assurance-card">
          <div class="card-head" style="margin-bottom:6px">
            <div><div class="card-kicker">Tests of controls</div><div class="card-title">Operating effectiveness</div></div>
            <button class="card-link" type="button" data-tab="controls">Open →</button>
          </div>
          <div class="assurance-main">${stats.controls_effective || 0}<small>/${stats.controls_total || 0} effective</small></div>
          <div class="card-sub">${stats.controls_ineffective || 0} ineffective controls linked to exceptions and further procedures</div>
        </div>
        <div class="subcard assurance-card">
          <div class="card-head" style="margin-bottom:6px">
            <div><div class="card-kicker">Manual journals</div><div class="card-title">JE analytics · 10 rules</div></div>
            <button class="card-link" type="button" data-tab="je">Open →</button>
          </div>
          <div class="assurance-main">${stats.je_flagged || 0}<small>/${stats.manual_journals || 0} flagged</small></div>
          <div class="card-sub">${stats.je_hits || 0} rule hits · ${stats.je_high_risk || 0} high risk · every hit linked to evidence &amp; SHA-256</div>
        </div>
      </div>`;

    // ---- risk coverage scorecard strip
    const closureRate = Math.round(Number(stats.scorecard_closure_rate || 0) * 100);
    const coverageHtml = `
      <div class="subcard coverage-strip">
        <div class="card-head">
          <div>
            <div class="card-kicker">Risk coverage scorecard · ${esc(wpName('WP-14'))}</div>
            <div class="card-title">${stats.scorecard_closed || 0}/${stats.scorecard_total || 0} risks closed loop · ${closureRate}% closure</div>
            <div class="card-sub">Risk → control → procedure → evidence → conclusion: ${stats.scorecard_covered || 0} covered without a control deficiency · ${stats.scorecard_deficiencies || 0} with ineffective controls and further procedures · ${stats.scorecard_gaps || 0} coverage gap(s) · ${stats.scorecard_evidence_distinct || 0} distinct evidence records.</div>
          </div>
          <button class="card-link" type="button" data-tab="coverage">Open coverage scorecard →</button>
        </div>
        <div class="coverage-metrics">
          <div class="coverage-metric"><div class="coverage-metric-label">Closed loop</div><div class="coverage-metric-value">${stats.scorecard_closed || 0}<small>/${stats.scorecard_total || 0}</small></div></div>
          <div class="coverage-metric"><div class="coverage-metric-label">Covered</div><div class="coverage-metric-value good">${stats.scorecard_covered || 0}</div></div>
          <div class="coverage-metric"><div class="coverage-metric-label">Deficiency / further procedures</div><div class="coverage-metric-value warn">${stats.scorecard_deficiencies || 0}</div></div>
          <div class="coverage-metric"><div class="coverage-metric-label">Coverage gaps</div><div class="coverage-metric-value ${Number(stats.scorecard_gaps || 0) ? 'bad' : 'good'}">${stats.scorecard_gaps || 0}</div></div>
          <div class="coverage-metric"><div class="coverage-metric-label">Distinct evidence</div><div class="coverage-metric-value">${stats.scorecard_evidence_distinct || 0}</div></div>
        </div>
      </div>`;

    // ---- ISA methodology strip
    const isa = ov.isa || {};
    const isaHtml = isa.total ? `
      <div class="subcard isa-strip">
        <div class="card-head">
          <div>
            <div class="card-kicker">ISA methodology · ${esc(en.framework || 'IFRS')} financial statements</div>
            <div class="card-title">${isa.addressed || 0}/${isa.applicable || 0} applicable ISA standards mapped (incl. simulated/partial/considered) · executed ${isa.performed || 0}/${isa.applicable || 0} (${Math.round((isa.executed_rate || 0) * 100)}%) · ${isa.unmapped || 0} unmapped · IFRS checklist ${isa.ifrs_compliant || 0} compliant / ${isa.ifrs_exceptions || 0} primary exception / ${isa.ifrs_consequential || 0} consequential IAS 1.16 / ${isa.ifrs_enhancements || 0} enhancement</div>
            <div class="card-sub">Execution: ${isa.performed || 0} performed on synthetic data · ${isa.simulated || 0} simulated · ${isa.considered || 0} considered · ${isa.partial || 0} partial · ${isa.not_performed || 0} not performed · ${isa.not_applicable || 0} not applicable · ${isa.workpapers_total || 0} working papers cross-referenced to ISA · draft statements carry IFRS exception standards (${(isa.ifrs_exception_standards || []).map((x) => esc(x)).join(', ') || 'none'}) and are not yet in full compliance · synthetic demonstration, not an audit opinion and not a compliance certificate · partner sign-off pending.</div>
          </div>
          <button class="card-link" type="button" data-tab="methodology">Open ISA &amp; IFRS methodology →</button>
        </div>
        <div class="coverage-metrics">
          <div class="coverage-metric"><div class="coverage-metric-label">Standards in map</div><div class="coverage-metric-value">${isa.total || 0}</div></div>
          <div class="coverage-metric"><div class="coverage-metric-label">Performed</div><div class="coverage-metric-value good">${isa.performed || 0}</div></div>
          <div class="coverage-metric"><div class="coverage-metric-label">Simulated</div><div class="coverage-metric-value warn">${isa.simulated || 0}</div></div>
          <div class="coverage-metric"><div class="coverage-metric-label">Partial</div><div class="coverage-metric-value warn">${isa.partial || 0}</div></div>
          <div class="coverage-metric"><div class="coverage-metric-label">Not applicable</div><div class="coverage-metric-value">${isa.not_applicable || 0}</div></div>
          <div class="coverage-metric"><div class="coverage-metric-label">Unmapped</div><div class="coverage-metric-value ${Number(isa.unmapped || 0) ? 'bad' : 'good'}">${isa.unmapped || 0}</div></div>
        </div>
      </div>` : '';

    return `
      <div class="overview-grid">
        ${conclusionHtml}
        ${glanceHtml}
      </div>
      <div class="overview-grid">
        ${workflowHtml}
        ${reviewerHtml}
      </div>
      ${assuranceHtml}
      <div class="coverage-strip-wrap">${coverageHtml}</div>
      ${isaHtml}
      <div class="deliverables-strip">${deliverablesHtml}</div>`;
  }

  // ------------------------------------------------------------------ planning & risk tab
  function renderPlanningTab() {
    const ov = state.overview;
    const en = ov.engagement || {};
    const stats = ov.stats || {};
    const mat = en.materiality || {};
    const planted = ov.planted_evaluation || {};
    const risks = ov.risks || [];
    const docs = ov.documents || [];

    const matRows = mat.overall ? [
      ['Overall', mat.overall, 'overall'],
      ['Performance', mat.performance, 'performance'],
      ['Clearly trivial', mat.trivial, 'trivial'],
    ].map(([label, value, cls]) => {
      const width = Math.max(2, Math.min(100, (Number(value || 0) / Number(mat.overall || 1)) * 100));
      return `
        <div class="mat-row">
          <div class="mat-label">${esc(label)}</div>
          <div class="mat-bar"><div class="mat-fill ${cls}" style="width:${width}%"></div></div>
          <div class="mat-amount">${esc(money(value))}</div>
        </div>`;
    }).join('') : emptyNote('Planning has not set materiality yet.');
    const materialityHtml = `
      <div class="subcard">
        <div class="card-head">
          <div>
            <div class="card-kicker">Planning</div>
            <div class="card-title">Materiality</div>
            <div class="card-sub">${mat.benchmark_name ? `${esc(mat.benchmark_name)} benchmark · ${(Number(mat.benchmark_rate || 0) * 100).toFixed(1)}%` : 'Set at the Planning stage'}</div>
          </div>
        </div>
        ${mat.overall ? `<div class="materiality-ladder">${matRows}</div>
          <div class="section-label">Basis</div>
          <div class="opinion-text" style="font-size:12px">${esc(mat.basis || '')}</div>` : matRows}
      </div>`;

    let plantedBody;
    if (planted.rows && planted.rows.length) {
      const total = Number(planted.expected_total || 0);
      const hit = Number(planted.detected_expected || 0);
      const width = total ? Math.round((hit / total) * 100) : 0;
      const items = planted.rows.map((row) => {
        const ok = Boolean(row.detected);
        const refs = (row.exception_refs || []).map((r) => `<span class="ref">${esc(r)}</span>`).join(' ');
        return `
          <div class="planted-item">
            <span class="planted-icon ${ok ? 'hit' : 'miss'}">${ok ? '✓' : '!'}</span>
            <div>
              <div class="planted-title">${esc(row.matched || row.title || row.error_type)}</div>
              <div class="planted-meta">
                <span>${esc(money(row.amount))}</span>
                ${refs || '<span>no linked exception</span>'}
              </div>
            </div>
          </div>`;
      }).join('');
      const missed = (planted.missed || []).length;
      const fps = (planted.false_positives || []).length;
      plantedBody = `
        <div class="planted-progress"><div style="width:${width}%"></div></div>
        <div class="chip-row" style="margin-top:0;margin-bottom:11px">
          ${chip(planted.all_detected ? 'All expected errors detected' : `${missed} missed`, planted.all_detected ? 'chip-green' : 'chip-rose')}
          ${chip(`False positives ${fps}`, fps === 0 ? 'chip-green' : 'chip-rose')}
          ${chip(`Recall ${pct(planted.recall || 0)}`, 'chip-blue')}
        </div>
        <div class="planted-list">${items}</div>`;
    } else {
      plantedBody = emptyNote('Planted error evaluation appears once the fieldwork stages have completed.');
    }
    const plantedHtml = `
      <div class="subcard">
        <div class="card-head">
          <div>
            <div class="card-kicker">Detection benchmark</div>
            <div class="card-title">Planted error recall</div>
            <div class="card-sub">Known misstatements seeded in the synthetic source files</div>
          </div>
          ${planted.rows && planted.rows.length ? `<div class="planted-score">${Number(planted.detected_expected || 0)}/${Number(planted.expected_total || 0)} <small>detected</small></div>` : ''}
        </div>
        ${plantedBody}
      </div>`;

    const riskHtml = `
      <div class="subcard">
        <div class="card-head">
          <div>
            <div class="card-kicker">Risk assessment</div>
            <div class="card-title">Risk register</div>
            <div class="card-sub">${risks.length} risks · ${stats.significant_risks || 0} significant · ${stats.fraud_risks || 0} fraud-risk indicators</div>
          </div>
        </div>
        ${risks.length ? `<div class="risk-list risk-cols">${risks.map((r) => {
          const tags = [
            `<span class="risk-tag">${esc(r.inherent_risk || 'Normal')}</span>`,
            r.significant ? '<span class="risk-tag sig">Significant</span>' : '',
            r.fraud_risk ? '<span class="risk-tag fraud">Fraud risk</span>' : '',
            ...(r.linked_procedures || []).map((p) => `<span class="risk-tag">${esc(p)}</span>`),
          ].filter(Boolean).join('');
          const ctrlTags = (r.controls || []).map((c) => {
            const ineff = c.conclusion === 'Ineffective';
            return `<button class="risk-tag ctrl${ineff ? ' ineff' : ''}" type="button" data-control="${esc(c.control_ref)}" title="${esc(c.name)} — ${esc(c.conclusion)}">${esc(c.control_ref)}${ineff ? ' · ineffective' : ''}</button>`;
          }).join('');
          const further = (r.further_procedures || []).length
            ? `<div class="risk-further"><strong>Further procedure:</strong> ${esc(truncate((r.further_procedures || []).join(' '), 260))}</div>` : '';
          return `
            <div class="risk-item">
              <div class="risk-ref">${esc(r.risk_ref)}</div>
              <div class="risk-body">
                <div class="risk-title">${esc(r.description)}</div>
                <div class="risk-meta">${tags}</div>
                ${ctrlTags ? `<div class="risk-meta risk-ctrl-row"><span class="faint" style="font-size:10.5px">Controls</span>${ctrlTags}</div>` : ''}
                ${further}
              </div>
            </div>`;
        }).join('')}</div>` : emptyNote('The Risk Assessment stage has not run yet.')}
      </div>`;

    const docRows = docs.map((d) => `
      <div class="keyfig-item">
        <span title="${esc(d.filename)}">${esc(d.filename)}</span>
        <span class="mono" title="SHA-256 ${esc(d.sha256)}">${esc(hashShort(d.sha256, 12))}</span>
      </div>`).join('');

    return `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Planning</div>
          <h2>Strategy, risk &amp; materiality</h2>
          <p>Materiality, risk register, detection benchmark and source data lineage. The benchmark is fixed before fieldwork; the risk register links each significant risk to the procedures that address it.</p>
        </div>
        <div class="intro-badge">
          ${chip(mat.overall ? `Overall materiality ${money(mat.overall)}` : 'Materiality pending', 'chip-blue')}
          ${chip(`${risks.length} risks · ${stats.fraud_risks || 0} fraud-risk`, 'chip-gold')}
        </div>
      </div>
      <div class="overview-grid">
        ${materialityHtml}
        ${plantedHtml}
      </div>
      <div style="margin-top:16px">${riskHtml}</div>
      <div style="margin-top:16px">
        <details class="disclosure">
          <summary><span>Source documents &amp; SHA-256 hashes · ${docs.length} files</span></summary>
          <div class="doc-grid">${docRows || '<div class="glance-empty">No source documents registered.</div>'}</div>
        </details>
      </div>`;
  }

  // ------------------------------------------------------------------ execution tab
  function renderExecutionTab() {
    const ov = state.overview;
    const stages = (ov.stages || []).slice().sort((a, b) => Number(a.stage_no) - Number(b.stage_no));
    const done = stages.filter(isDone).length;
    const pending = stages.length - done;
    const busy = state.runningAll || Boolean(state.runningStage) || state.resetting;
    return `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Fieldwork</div>
          <h2>Fieldwork programme</h2>
          <p>Eleven sequential stages take the synthetic engagement from acceptance and data intake to the Partner Review Pack: planning, risk assessment, five fieldwork cycles, financial statements, independent review and completion. Run all pending stages from the top bar, or run the next stage here. Completed stages are idempotent.</p>
        </div>
        <div class="intro-badge">
          <span class="pill pill-info" id="stage-count">${done}/${stages.length}</span>
          ${chip(`${pending} pending`, pending ? 'chip-gold' : 'chip-green')}
          ${pending ? `<button class="btn btn-primary btn-sm" type="button" onclick="App.runAll()" ${busy ? 'disabled' : ''}>▶ Run pending stages</button>` : ''}
        </div>
      </div>
      <div class="panel flush">
        <div id="stage-list" class="stage-list stage-list-page">${renderStagesHtml()}</div>
      </div>`;
  }

  // ------------------------------------------------------------------ deliverables tab
  function renderDeliverablesTab() {
    const ov = state.overview;
    const artifacts = ov.artifacts || [];
    const totalBytes = artifacts.reduce((sum, a) => sum + Number(a.size || 0), 0);
    const intro = `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Completion</div>
          <h2>Reports &amp; exports</h2>
          <p>Every file below is generated from the current engagement and can be downloaded directly. Files are written to the engagement's deliverables folder on this computer. <code>Audit_Log.json</code> is refreshed after the final stage and after every partner decision.</p>
        </div>
        <div class="intro-badge">
          ${chip(`${artifacts.length} files`, 'chip-blue')}
          ${chip(bytes(totalBytes), 'chip-gold')}
          ${chip(`Financial year end ${(ov.engagement || {}).year_end || '—'}`, 'chip-green')}
        </div>
      </div>`;
    if (!artifacts.length) {
      return `${intro}
        <div class="subcard">
          ${emptyNote('No deliverables generated yet. Complete the 11-stage audit workflow to produce the Partner Review Pack, draft report, strategy and completion memoranda, working papers, financial statements, ISA compliance matrix, IFRS compliance checklist, audit plan matrix and audit log.')}
          <div class="card-actions"><button class="btn btn-primary btn-sm" type="button" data-tab="execution">Open fieldwork programme →</button></div>
        </div>`;
    }
    const cards = artifacts.map((a) => {
      const url = a.download_url || `/api/artifacts/${a.id}/download`;
      return `
        <div class="artifact-card">
          <span class="file-badge ${fileClass(a.filename)}">${esc(fileExt(a.filename).toUpperCase())}</span>
          <div class="file-meta">
            <div class="file-name" title="${esc(a.filename)}">${esc(a.filename)}</div>
            <div class="file-sub">${esc(String(a.kind || '').replace(/_/g, ' '))} · ${esc(bytes(a.size))}</div>
          </div>
          <a class="btn btn-ghost btn-sm" href="${esc(url)}" target="_blank" rel="noopener">Download ↓</a>
        </div>`;
    }).join('');
    return `${intro}
      <div class="subcard" style="margin-bottom:14px;display:flex;align-items:center;gap:12px;flex-wrap:wrap;border-color:var(--primary-border);background:#f4f9ff">
        <a class="btn btn-primary" href="/api/engagements/${esc(state.currentId)}/artifacts.zip" download>Download all ${artifacts.length} files (ZIP) ↓</a>
        <span class="card-sub" style="margin:0;flex:1;min-width:220px">One click downloads every deliverable as a single ZIP. Use this if the browser blocks several single-file downloads in a row (each single file opens in a new tab).</span>
      </div>
      <div class="artifact-grid">${cards}</div>
      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">Audit trail note</div><div class="card-title">Files stay aligned with the engagement record</div></div>
        </div>
        <div class="card-sub">Deliverables are regenerated when the Partner Review Pack stage runs. The <code>Audit_Log.json</code> snapshot is rewritten automatically after the final stage-completion entry and after each synthetic partner decision, so its hash chain matches the live audit trail.</div>
      </div>`;
  }

  // ------------------------------------------------------------------ workpapers tab
  function renderWorkpapersTab() {
    const ov = state.overview;
    const wps = (ov.workpapers || []).slice().sort((a, b) => Number(a.order || 99) - Number(b.order || 99) || String(a.workpaper_ref).localeCompare(String(b.workpaper_ref)));
    const phase = (w) => w.phase_label || w.cycle || '—';
    const intro = `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Engagement file</div>
          <h2>Working papers</h2>
          <p>Each working paper records its ISA references, phase, objective, assertions, procedures performed, results, conclusion, preparer and reviewer. Open a working paper to inspect the full procedure trail and sign-off status. Partner sign-off is never recorded by the system.</p>
        </div>
        <div class="intro-badge">${chip(`${wps.length} working papers`, 'chip-gold')} ${chip(`${wps.filter((w) => w.status === 'Passed').length} passed`, 'chip-green')} ${chip(`${wps.filter((w) => String(w.status || '').toLowerCase().includes('exception')).length} with exceptions`, 'chip-rose')} ${chip(`${wps.filter((w) => w.reviewed_by).length} reviewed`, 'chip-blue')}</div>
      </div>`;
    if (!wps.length) return intro + emptyNote('No working papers yet. Run the audit stages from the Command Center.');
    const rows = wps.map((w) => {
      const refs = (w.exception_refs || []).map((r) => `<button class="chip chip-gold" type="button" data-ex="${esc(r)}" style="cursor:pointer">${esc(r)}</button>`).join(' ');
      const conf = Math.max(0, Math.min(1, Number(w.confidence || 0)));
      const isaRefs = (w.isa_refs || []).length
        ? `<div class="wp-isa">${w.isa_refs.map((r) => `<span class="isa-tag">${esc(r)}</span>`).join('')}</div>`
        : '<span class="faint">—</span>';
      return `
        <tr>
          <td class="wrap"><div style="color:var(--text);font-weight:700">${esc(w.display_name || w.title)}</div><div class="faint" style="font-size:10.5px;margin-top:2px">${esc(phase(w))}${w.fsli ? ' · <span style="color:var(--primary);font-weight:600">' + esc(w.fsli.statement_type || '') + ' FSLI — ' + esc(w.fsli.fsli || '') + '</span>' : ''}</div></td>
          <td class="wrap"><div class="faint" style="font-size:10.8px">${esc(w.cycle || '')}</div><div class="faint" style="font-size:10.5px;margin-top:2px">${esc(w.prepared_by || '')}</div></td>
          <td>${isaRefs}</td>
          <td>${wpStatusPill(w.status)}</td>
          <td class="nowrap"><span class="confidence"><span class="confidence-bar"><span style="width:${Math.round(conf * 100)}%"></span></span>${Math.round(conf * 100)}%</span></td>
          <td>${refs || '<span class="faint">—</span>'}</td>
          <td><div class="wp-conclusion">${esc(truncate(w.conclusion || '', 170))}</div></td>
          <td class="nowrap"><button class="link-btn" type="button" data-wp="${w.id}">Open file →</button></td>
        </tr>`;
    }).join('');
    return `${intro}
      <div class="callout" style="margin-bottom:12px"><strong>File naming convention:</strong> <code>&lt;Client short form&gt; - &lt;workpaper name&gt; &lt;audit year&gt;</code> — e.g. <strong>NPIL - Understanding the business entity and its environment 2026</strong>. Phases run Acceptance → Planning → Risk assessment → Fieldwork → Reporting → Quality review → Completion.</div>
      <div class="table-wrap">
        <table class="data-table wp-table">
          <thead><tr><th>Workpaper file</th><th>Index / prepared by</th><th>ISA references</th><th>Status</th><th>Confidence</th><th>Findings</th><th>Conclusion</th><th></th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;
  }

  // ------------------------------------------------------------------ exceptions tab
  function renderExceptionsTab() {
    const ov = state.overview;
    const exs = (ov.exceptions || []).slice();
    const agg = ov.aggregate || {};
    const intro = `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Evaluation · ISA 450</div>
          <h2>Misstatements &amp; findings</h2>
          <p>Every misstatement or finding is linked to a hashed source extract and a working paper. Proposed adjustments are recommendations only; the draft statements do not reflect them until management records the entries and the file is re-run.</p>
        </div>
        <div class="intro-badge">${chip(`${exs.length} misstatements & findings`, 'chip-gold')} ${chip(`${Number(ov.stats && ov.stats.high) || 0} high severity`, 'chip-rose')} ${chip(`Aggregate profit overstatement ${money(agg.profit_overstatement)}`, 'chip-blue')}</div>
      </div>`;
    if (!exs.length) return intro + emptyNote('No misstatements or findings recorded yet. Run the audit stages from the Command Center.');

    const rows = exs.map((ex) => `
      <tr>
        <td class="nowrap">
          <button class="link-btn mono" type="button" data-ex="${esc(ex.exception_ref)}" title="Open exception detail">${esc(ex.exception_ref)}</button>
          <div class="faint mono" style="font-size:10px;margin-top:3px">${esc(ex.exception_type)}</div>
        </td>
        <td class="wrap" style="min-width:230px"><div style="color:var(--text);font-weight:650">${esc(ex.title)}</div><div class="faint" style="font-size:10.8px;margin-top:3px">${esc(ex.cycle)} · ${esc(ex.assertion)}</div></td>
        <td>${severityPill(ex.severity)}</td>
        <td class="num">${esc(money(ex.amount))}</td>
        <td>${matClassPill(ex.materiality_class)}</td>
        <td class="wrap" style="min-width:260px">${esc(ex.proposed_adjustment)}</td>
        <td class="nowrap"><button class="link-btn" type="button" data-ex="${esc(ex.exception_ref)}">View evidence →</button><div class="faint" style="font-size:10px;margin-top:3px;white-space:normal;max-width:240px">${esc(wpName(ex.workpaper_ref))} · EVD-${esc(ex.evidence_id)}</div></td>
      </tr>`).join('');

    const aggRows = (agg.lines || []).map((line) => `
      <tr>
        <td class="mono" style="color:var(--gold-2)">${esc(line.exception_ref)}</td>
        <td class="wrap">${esc(truncate(line.title, 80))}</td>
        <td class="num">${esc(money(line.profit_overstatement))}</td>
        <td class="num">${esc(money(line.asset_overstatement))}</td>
        <td class="num">${esc(money(-Number(line.liability_overstatement || 0)))}</td>
        <td class="wrap faint">${esc(line.disclosure_impact || '—')}</td>
      </tr>`).join('');

    return `${intro}
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Ref</th><th>Exception</th><th>Severity</th><th class="num">Amount (USD)</th><th>Materiality</th><th>Proposed adjustment</th><th>Evidence</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div>
            <div class="card-kicker">Summary of misstatements</div>
            <div class="card-title">Aggregate misstatement schedule</div>
            <div class="card-sub">Positive profit/assets = overstatement · positive liabilities = understatement · identity ${agg.identity_holds ? 'holds' : 'does not hold'}</div>
          </div>
          <div>${chip(`Profit overstatement ${money(agg.profit_overstatement)}`, 'chip-rose')}</div>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Ref</th><th>Exception</th><th class="num">Profit overstatement</th><th class="num">Asset overstatement</th><th class="num">Liabilities understated</th><th>Disclosure impact</th></tr></thead>
            <tbody>
              ${aggRows}
              <tr class="total-row">
                <td colspan="2">Aggregate known misstatement</td>
                <td class="num">${esc(money(agg.profit_overstatement))}</td>
                <td class="num">${esc(money(agg.assets_net_overstatement))}</td>
                <td class="num">${esc(money(agg.liabilities_net_understatement))}</td>
                <td class="wrap faint">Identity difference ${esc(money(agg.balance_sheet_identity_difference))}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="card-sub" style="margin-top:9px">${esc(agg.note || '')}</div>
      </div>`;
  }

  // ------------------------------------------------------------------ assurance desks (PBC / controls / JE)
  function approvalPill(status) {
    const s = String(status || '');
    return `<span class="pill ${s === 'Approved' ? 'pill-good' : 'pill-info'}">${esc(s || '—')}</span>`;
  }

  function riskBandPill(band) {
    const s = String(band || '');
    const cls = s === 'High' ? 'pill-high' : s === 'Medium' ? 'pill-medium' : 'pill-low';
    return `<span class="pill ${cls}">${esc(s || '—')}</span>`;
  }

  function controlPill(conclusion) {
    const s = String(conclusion || '');
    return `<span class="pill ${s === 'Effective' ? 'pill-good' : 'pill-high'}">${esc(s || '—')}</span>`;
  }

  function evidenceBoxHtml(ev, filenameFallback) {
    if (!ev) return emptyNote('No evidence record is linked.');
    const filename = ev.filename || filenameFallback || 'source extract';
    return `
      <div class="evidence-box">
        <div class="evidence-file">
          <span class="file-badge ${fileClass(filename)}">${esc(fileExt(filename).toUpperCase())}</span>
          <span class="name">${esc(filename)}</span>
          ${ev.id ? `<span class="chip chip-green">EVD-${esc(ev.id)}</span>` : ''}
        </div>
        <div class="evidence-locator">${esc(ev.locator || '')}</div>
        <div class="section-label">Excerpt</div>
        <div class="evidence-excerpt">${esc(ev.excerpt || '')}</div>
        <div class="section-label">Reliability</div>
        <div class="card-sub" style="font-size:11.5px;color:var(--text-2)">${esc(ev.reliability || '—')}${ev.created_at ? ` · captured ${esc(fmtTs(ev.created_at))}` : ''}</div>
        <div class="section-label">Document hash</div>
        <div class="hash-block">SHA-256 ${esc(ev.sha256 || '—')}</div>
      </div>`;
  }

  function schedCell(value) {
    if (typeof value === 'number' && Number.isFinite(value)) {
      return esc(value.toLocaleString('en-US', { maximumFractionDigits: 2 }));
    }
    return esc(value == null ? '' : String(value));
  }

  async function ensureCache(key, path) {
    if (state.cache[key] != null) return state.cache[key];
    const eid = state.currentId;
    if (eid == null) return null;
    const data = await api('GET', `/api/engagements/${eid}${path}`);
    if (state.currentId === eid) state.cache[key] = data;
    return data;
  }

  // ---- PBC desk tab
  function renderPbcTab(pbc) {
    if (!pbc) return emptyNote('No PBC desk data available.');
    const s = pbc.summary || {};
    const reqs = pbc.requests || [];
    const filter = state.pbcFilter || 'all';
    const shown = reqs.filter((r) => (filter === 'all' ? true : filter === 'diff' ? !r.tb_agreed : Boolean(r.tb_agreed)));
    const intro = `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Fieldwork · Client requests</div>
          <h2>Client requests (PBC) &amp; reconciliation</h2>
          <p>Every request is answered by the client finance team from a source schedule, reconciled by the audit team to the trial balance or general ledger, then reviewed and approved on the PBC desk. Open any row to inspect the schedule, reconciliation, discussion thread, evidence hash and approval trail.</p>
        </div>
        <div class="intro-badge">
          ${chip(`${s.approved || 0}/${s.total || 0} approved`, 'chip-green')}
          ${chip(`${s.agreed || 0} agreed`, 'chip-blue')}
          ${chip(`${s.differences || 0} differences`, (s.differences || 0) ? 'chip-gold' : 'chip-green')}
          ${chip(`${s.exception_linked_differences || 0} linked to exceptions`, 'chip-gold')}
          ${chip(`${s.scope_limitations || 0} scope limitation · RV-05`, (s.scope_limitations || 0) ? 'chip-gold' : 'chip-blue')}
          ${chip(`${s.messages || 0} desk messages`, 'chip-blue')}
        </div>
      </div>`;
    if (!reqs.length) return intro + emptyNote('No PBC requests recorded yet. They are generated when the Independent Review stage runs.');
    const filters = `
      <div class="subtabs" role="tablist" aria-label="PBC filter">
        ${[['all', `All requests (${reqs.length})`], ['diff', `Differences (${s.differences || 0})`], ['agreed', `Agreed (${s.agreed || 0})`]].map(([k, label]) => `
          <button class="subtab${filter === k ? ' active' : ''}" type="button" data-pbc-filter="${esc(k)}">${esc(label)}</button>`).join('')}
      </div>`;
    const rows = shown.map((r) => {
      const ok = Boolean(r.tb_agreed);
      const scopeLimit = !ok && !r.exception_ref && Boolean(r.follow_up_ref);
      const recon = ok
        ? '<span class="pill pill-good">Agreed</span>'
        : scopeLimit
          ? `<span class="pill pill-high">Scope limitation</span><div style="margin-top:4px"><button class="chip chip-gold" type="button" data-tab="pack" style="cursor:pointer" title="Carried to the Independent Reviewer and the payroll workpaper">→ ${esc(r.follow_up_ref)}</button></div>`
          : `<span class="pill pill-high">Explained diff</span>${r.exception_ref ? `<div style="margin-top:4px"><button class="link-btn mono" type="button" data-ex="${esc(r.exception_ref)}">${esc(r.exception_ref)}</button></div>` : ''}`;
      return `
        <tr>
          <td class="nowrap">
            <button class="link-btn mono" type="button" data-pbc="${esc(r.pbc_ref)}">${esc(r.pbc_ref)}</button>
            <div class="faint" style="font-size:10px;margin-top:3px">${esc(r.category || '')}</div>
          </td>
          <td class="wrap" style="min-width:220px">
            <div style="color:var(--text);font-weight:650">${esc(r.title)}</div>
            <div class="faint" style="font-size:10.8px;margin-top:3px">${esc(r.priority || '')} priority${r.procedure_ref ? ` · ${esc(r.procedure_ref)}` : ''}</div>
          </td>
          <td>${approvalPill(r.status)}</td>
          <td class="wrap" style="min-width:210px">
            <div>${esc(r.schedule_name || '—')}</div>
            <div class="faint" style="font-size:10.5px;margin-top:2px">${esc(r.source_file || '')}${r.source_rows ? ` · ${esc(r.source_rows)} row(s)` : ''}</div>
          </td>
          <td class="num">${esc(qty(r.schedule_total, r.unit))}</td>
          <td class="wrap" style="min-width:150px">
            <div>${esc(r.tb_account_name || r.tb_account || '—')}</div>
            <div class="faint mono" style="font-size:10.5px;margin-top:2px">${esc(r.tb_account || '')} · ${esc(qty(r.tb_balance, r.unit))}</div>
          </td>
          <td class="num">${esc(qty(r.difference, r.unit))}</td>
          <td class="nowrap">${recon}</td>
          <td class="nowrap"><button class="link-btn" type="button" data-pbc="${esc(r.pbc_ref)}">Open →</button></td>
        </tr>`;
    }).join('');
    return `${intro}${filters}
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>PBC ref</th><th>Request</th><th>Status</th><th>Schedule / source</th><th class="num">Schedule total</th><th>TB / GL reference</th><th class="num">Difference</th><th>Reconciliation</th><th></th></tr></thead>
          <tbody>${rows || '<tr><td colspan="9" class="faint" style="padding:18px">No requests match this filter.</td></tr>'}</tbody>
        </table>
      </div>
      <div class="card-sub" style="margin-top:10px">Schedule totals are computed from the underlying datasets and reconciled to the trial balance or GL. Differences are never suppressed: each is explained against the exception it supports or carried to the Independent Reviewer as a scope limitation (PBC-20 → RV-05 / payroll workpaper). Quantities honour the request unit (PBC-21 is measured in employees). Full workbook: <code>PBC_Ledger.xlsx</code>.</div>`;
  }

  // ---- controls tab
  function renderControlsTab(ctrl) {
    if (!ctrl) return emptyNote('No control-testing data available.');
    const s = ctrl.summary || {};
    const controls = ctrl.controls || [];
    const filter = state.controlFilter || 'all';
    const shown = controls.filter((c) => (filter === 'all' ? true
      : filter === 'ineffective' ? c.conclusion === 'Ineffective' : c.conclusion === 'Effective'));
    const bt = s.by_type || {};
    const intro = `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Fieldwork · Tests of controls</div>
          <h2>Control testing &amp; further procedures</h2>
          <p>Twenty controls across eight cycles are tested against real dataset populations. Ineffective controls are linked to the exceptions they failed to prevent, and each carries a further substantive procedure recorded in the risk register and the tests of controls workpaper.</p>
        </div>
        <div class="intro-badge">
          ${chip(`${s.effective || 0}/${s.total || 0} effective`, 'chip-green')}
          ${chip(`${s.ineffective || 0} ineffective`, (s.ineffective || 0) ? 'chip-rose' : 'chip-green')}
          ${chip(`${s.exceptions_total || 0} exceptions noted`, 'chip-gold')}
          ${chip(`${s.further_procedures || 0} further procedures`, 'chip-blue')}
        </div>
      </div>`;
    if (!controls.length) return intro + emptyNote('No controls tested yet. They are generated when the Independent Review stage runs.');
    const typeChips = ['Manual', 'Automated', 'IT-dependent'].map((t) => chip(`${bt[t] || 0} ${t}`, 'chip-blue')).join('');
    const filters = `
      <div class="subtabs" role="tablist" aria-label="Controls filter">
        ${[['all', `All controls (${controls.length})`], ['ineffective', `Ineffective (${s.ineffective || 0})`], ['effective', `Effective (${s.effective || 0})`]].map(([k, label]) => `
          <button class="subtab${filter === k ? ' active' : ''}" type="button" data-control-filter="${esc(k)}">${esc(label)}</button>`).join('')}
      </div>`;
    const rows = shown.map((c) => {
      const ineff = c.conclusion === 'Ineffective';
      const risks = (c.risk_refs || []).map((r) => `<span class="risk-tag">${esc(r)}</span>`).join('');
      const exs = (c.linked_exception_refs || []).map((r) => `<button class="chip chip-gold" type="button" data-ex="${esc(r)}" style="cursor:pointer">${esc(r)}</button>`).join(' ');
      return `
        <tr>
          <td class="nowrap">
            <button class="link-btn mono" type="button" data-control="${esc(c.control_ref)}">${esc(c.control_ref)}</button>
            <div class="faint" style="font-size:10px;margin-top:3px">${esc(c.cycle || '')}</div>
          </td>
          <td class="wrap" style="min-width:230px">
            <div style="color:var(--text);font-weight:650">${esc(c.name)}</div>
            <div class="faint" style="font-size:10.8px;margin-top:3px">${esc(c.control_type || '')} · ${esc(c.timing || '')} · ${esc(c.frequency || '')}</div>
          </td>
          <td class="nowrap"><div class="risk-inline">${risks || '<span class="faint">—</span>'}</div></td>
          <td class="nowrap"><div class="mono">${esc(c.tested_count)}/${esc(c.sample_size)}</div><div class="faint" style="font-size:10px">tested</div></td>
          <td class="num">${esc(c.exceptions_count)}</td>
          <td>${controlPill(c.conclusion)}</td>
          <td class="wrap" style="min-width:240px;max-width:340px">${ineff ? `<div class="ctrl-deficiency">${esc(truncate(c.deficiency || '', 150))}</div><div class="faint" style="margin-top:4px;font-size:10.8px"><strong>Further:</strong> ${esc(truncate(c.further_procedure || '', 130))}</div><div style="margin-top:5px">${exs}</div>` : `<span class="faint">${esc(truncate(c.test_result || '', 130))}</span>`}</td>
          <td class="nowrap"><button class="link-btn" type="button" data-control="${esc(c.control_ref)}">Open →</button></td>
        </tr>`;
    }).join('');
    return `${intro}
      <div class="chip-row" style="margin:0 0 12px">${typeChips}</div>${filters}
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Control</th><th>Name / attribute</th><th>Risks</th><th>Sample</th><th class="num">Exceptions</th><th>Conclusion</th><th>Deficiency &amp; further procedure</th><th></th></tr></thead>
          <tbody>${rows || '<tr><td colspan="8" class="faint" style="padding:18px">No controls match this filter.</td></tr>'}</tbody>
        </table>
      </div>
      <div class="card-sub" style="margin-top:10px">Ineffective controls: ${esc((s.ineffective_refs || []).join(', ') || 'none')}. Full workbook: <code>Control_Testing.xlsx</code>.</div>`;
  }

  // ---- JE analytics tab
  function renderJeTab(je) {
    if (!je) return emptyNote('No journal-entry analytics available.');
    const s = je.summary || {};
    const rules = je.rules || [];
    const entries = je.entries || [];
    const flagged = je.flagged_entries || [];
    const counts = s.rule_counts || {};
    const intro = `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Fieldwork · Journal entry testing</div>
          <h2>Manual journal analytics &amp; hit matrix</h2>
          <p>The complete manual journal population (GL source = <code>Manual journal</code>) is evaluated against ten risk rules. Every hit is linked to the source GL row and document SHA-256. The Saturday 27 Dec 2025 ADMIN entry INV-2025-0912 (USD 180,000) ties the cut-off, AR confirmation and JE tests together.</p>
        </div>
        <div class="intro-badge">
          ${chip(`${s.population || 0} manual journals`, 'chip-blue')}
          ${chip(`${s.flagged_entries || 0} flagged entries`, (s.flagged_entries || 0) ? 'chip-gold' : 'chip-green')}
          ${chip(`${s.total_hits || 0} rule hits`, 'chip-gold')}
          ${chip(`${s.high_risk_entries || 0} high risk`, 'chip-rose')}
        </div>
      </div>`;
    if (!entries.length) return intro + emptyNote('No manual journals analysed yet. They are generated when the Independent Review stage runs.');
    const ruleCards = rules.map((r) => `
      <div class="rule-card">
        <div class="rule-code">${esc(r.code)}</div>
        <div class="rule-body">
          <div class="rule-name">${esc(r.name)}</div>
          <div class="rule-desc">${esc(r.description)}</div>
        </div>
        <div class="rule-hits${counts[r.code] ? ' on' : ''}" title="Hits">${esc(counts[r.code] || 0)}</div>
      </div>`).join('');
    const ruleHeads = rules.map((r) => `<th class="mx-col" title="${esc(r.name)}">${esc(r.code)}</th>`).join('');
    const matrixRows = flagged.map((e) => {
      const hits = e.rules_hit || [];
      const ruleCells = rules.map((r) => `<td class="mx-col">${hits.includes(r.code) ? '<span class="mx-hit" title="Hit">●</span>' : '<span class="mx-none">·</span>'}</td>`).join('');
      return `
        <tr>
          <td class="nowrap"><button class="link-btn mono" type="button" data-je="${esc(e.entry_no)}">${esc(e.entry_no)}</button><div class="faint" style="font-size:10px;margin-top:2px">${esc(e.manual_ref || '')}</div></td>
          <td class="nowrap"><span class="mono">${esc(e.journal_date || '')}</span><div class="faint" style="font-size:10px;margin-top:2px">${esc(e.posted_at || '')}</div></td>
          <td class="nowrap">${esc(e.posted_by || '')}</td>
          <td class="nowrap">${esc(e.reference || '')}</td>
          <td class="num">${esc(money(e.amount))}</td>
          <td class="num">${esc(e.hit_count)}</td>
          <td>${riskBandPill(e.risk_band)}</td>
          <td class="nowrap">${e.linked_exception_ref ? `<button class="link-btn mono" type="button" data-ex="${esc(e.linked_exception_ref)}">${esc(e.linked_exception_ref)}</button>` : '<span class="faint">—</span>'}</td>
          ${ruleCells}
          <td class="nowrap"><button class="link-btn" type="button" data-je="${esc(e.entry_no)}">Evidence →</button></td>
        </tr>`;
    }).join('');
    const allRows = entries.map((e) => `
      <tr>
        <td class="nowrap"><button class="link-btn mono" type="button" data-je="${esc(e.entry_no)}">${esc(e.entry_no)}</button></td>
        <td class="nowrap mono">${esc(e.manual_ref || '')}</td>
        <td class="nowrap mono">${esc(e.journal_date || '')}</td>
        <td class="nowrap mono">${esc(String(e.posted_at || '').replace('T', ' '))}</td>
        <td class="nowrap">${esc(e.posted_by || '')}</td>
        <td class="nowrap">${esc(e.reference || '')}</td>
        <td class="num">${esc(money(e.amount))}</td>
        <td class="nowrap">${(e.rules_hit || []).length ? (e.rules_hit || []).map((c) => `<span class="rule-chip">${esc(c)}</span>`).join('') : '<span class="faint">—</span>'}</td>
        <td>${e.hit_count ? riskBandPill(e.risk_band) : '<span class="pill pill-low">Low</span>'}</td>
        <td class="nowrap"><button class="link-btn" type="button" data-je="${esc(e.entry_no)}">Open →</button></td>
      </tr>`).join('');
    const ruleGrid = ruleCards;
    return `${intro}
      <div class="card-head" style="margin:0 0 8px">
        <div>
          <div class="card-kicker">Rule set</div>
          <div class="card-title">10 journal-entry risk rules · hit counts</div>
        </div>
        <div class="intro-badge">${chip(`Flagged value ${money(s.flagged_value)}`, 'chip-gold')}${chip(`Medium risk ${s.medium_risk_entries || 0}`, 'chip-blue')}</div>
      </div>
      <div class="rule-grid">${ruleGrid}</div>
      <div class="card-head" style="margin:20px 0 8px">
        <div>
          <div class="card-kicker">Hit matrix</div>
          <div class="card-title">Flagged entries · ${flagged.length} of ${entries.length} manual journals</div>
          <div class="card-sub">Sorted by hit count then amount. Click any entry, or any dot column, to drill into the evidence and hash.</div>
        </div>
      </div>
      <div class="table-wrap matrix-wrap">
        <table class="data-table matrix-table">
          <thead><tr>
            <th>Entry</th><th>Journal / posted</th><th>Posted by</th><th>Reference</th><th class="num">Amount (USD)</th><th class="num">Hits</th><th>Risk</th><th>Exception</th>${ruleHeads}<th>Evidence</th>
          </tr></thead>
          <tbody>${matrixRows}</tbody>
        </table>
      </div>
      <div style="margin-top:16px">
        <details class="disclosure">
          <summary><span>Complete manual journal population · ${entries.length} entries</span></summary>
          <div class="table-wrap" style="margin-top:10px">
            <table class="data-table">
              <thead><tr><th>Entry</th><th>Manual ref</th><th>Journal date</th><th>Posted at</th><th>Posted by</th><th>Reference</th><th class="num">Amount (USD)</th><th>Rules hit</th><th>Risk band</th><th></th></tr></thead>
              <tbody>${allRows}</tbody>
            </table>
          </div>
        </details>
      </div>
      <div class="card-sub" style="margin-top:10px">Full workbook: <code>Journal_Entry_Analysis.xlsx</code>. Evidence links point to the matching row of <code>gl_entries.csv</code> and carry its SHA-256 hash.</div>`;
  }

  // ---- risk coverage scorecard tab
  function coveragePill(status) {
    const s = String(status || '');
    const cls = s.startsWith('Gap') ? 'pill-high'
      : s.startsWith('Deficiency') ? 'pill-medium'
        : s.startsWith('Covered') ? 'pill-good' : 'pill-info';
    return `<span class="pill ${cls}">${esc(s)}</span>`;
  }

  function coverageMetricsHtml(s) {
    return `
      <div class="coverage-metrics">
        <div class="coverage-metric"><div class="coverage-metric-label">Closed loop</div><div class="coverage-metric-value">${s.closed || 0}<small>/${s.total || 0}</small></div><div class="coverage-metric-sub">${pct(s.closure_rate || 0)} of risks have procedure + evidence</div></div>
        <div class="coverage-metric"><div class="coverage-metric-label">Covered</div><div class="coverage-metric-value good">${s.covered || 0}</div><div class="coverage-metric-sub">no control deficiency</div></div>
        <div class="coverage-metric"><div class="coverage-metric-label">Deficiency / further procedures</div><div class="coverage-metric-value warn">${s.deficiencies || 0}</div><div class="coverage-metric-sub">${esc((s.deficiency_refs || []).join(', ') || 'none')}</div></div>
        <div class="coverage-metric"><div class="coverage-metric-label">Coverage gaps</div><div class="coverage-metric-value ${Number(s.gaps || 0) ? 'bad' : 'good'}">${s.gaps || 0}</div><div class="coverage-metric-sub">${esc((s.gap_refs || []).join(', ') || 'none')}</div></div>
        <div class="coverage-metric"><div class="coverage-metric-label">Distinct evidence</div><div class="coverage-metric-value">${s.evidence_distinct || 0}</div><div class="coverage-metric-sub">${s.evidence_total || 0} risk-to-evidence links</div></div>
      </div>`;
  }

  function renderCoverageTab(sc) {
    if (!sc) return emptyNote('No coverage scorecard available.');
    const s = sc.summary || {};
    const rows = sc.rows || [];
    const filter = state.coverageFilter || 'all';
    const shown = rows.filter((r) => {
      if (filter === 'covered') return Boolean(r.covered);
      if (filter === 'deficiency') return (r.ineffective_controls || []).length > 0;
      if (filter === 'gap') return Boolean(r.gap);
      return true;
    });
    const intro = `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Fieldwork · Risk coverage scorecard</div>
          <h2>Risk-to-evidence closed loop · ${esc(wpName('WP-14'))}</h2>
          <p>Every risk in the register is traced through the controls that address it, the workpapers and procedures performed, the evidence records captured, the exceptions raised and the resulting conclusion. The scorecard never suppresses a gap: a missing procedure, missing evidence or ineffective control is flagged explicitly on the risk and carried into the Partner Review Pack and management letter.</p>
        </div>
        <div class="intro-badge">
          ${chip(`${s.closed || 0}/${s.total || 0} risks closed`, (s.closed || 0) === (s.total || 0) && s.total ? 'chip-green' : 'chip-gold')}
          ${chip(`${s.covered || 0} covered`, 'chip-green')}
          ${chip(`${s.deficiencies || 0} deficiency`, (s.deficiencies || 0) ? 'chip-gold' : 'chip-green')}
          ${chip(`${s.gaps || 0} gap${Number(s.gaps || 0) === 1 ? '' : 's'}`, Number(s.gaps || 0) ? 'chip-rose' : 'chip-green')}
          ${chip(`${s.evidence_distinct || 0} evidence records`, 'chip-blue')}
        </div>
      </div>`;
    if (!rows.length) return intro + emptyNote('No risks found in the register. Run the Risk Assessment stage first.');
    const filters = `
      <div class="subtabs" role="tablist" aria-label="Coverage filter">
        ${[
          ['all', `All risks (${rows.length})`],
          ['covered', `Covered (${s.covered || 0})`],
          ['deficiency', `Deficiency (${s.deficiencies || 0})`],
          ['gap', `Gaps (${s.gaps || 0})`],
        ].map(([k, label]) => `
          <button class="subtab${filter === k ? ' active' : ''}" type="button" data-cov-filter="${esc(k)}">${esc(label)}</button>`).join('')}
      </div>`;
    const tableRows = shown.map((r) => {
      const ctrls = (r.controls || []).map((c) => {
        const ineff = c.conclusion === 'Ineffective';
        return `<button class="risk-tag ctrl${ineff ? ' ineff' : ''}" type="button" data-control="${esc(c.control_ref)}" title="${esc(c.name || '')} — ${esc(c.conclusion || '')}">${esc(c.control_ref)}</button>`;
      }).join('');
      const wps = (r.linked_procedures || []).map((w) => `<span class="risk-tag">${esc(w)}</span>`).join('');
      const exs = (r.exception_refs || []).map((ex) => `<button class="chip chip-gold" type="button" data-ex="${esc(ex)}" style="cursor:pointer">${esc(ex)}</button>`).join(' ');
      const breakdown = Object.entries(r.evidence_breakdown || {})
        .sort((a, b) => b[1] - a[1])
        .map(([k, v]) => `<span class="cov-bd">${esc(k)} ${esc(v)}</span>`).join('');
      return `
        <tr>
          <td class="nowrap">
            <button class="link-btn mono" type="button" data-cov="${esc(r.risk_ref)}">${esc(r.risk_ref)}</button>
            <div class="faint" style="font-size:10px;margin-top:3px">${esc(r.inherent_risk || '')}${r.significant ? ' · significant' : ''}${r.fraud_risk ? ' · fraud' : ''}</div>
          </td>
          <td class="wrap" style="min-width:150px">
            <div style="color:var(--text);font-weight:600">${esc(r.cycle || '—')}</div>
            <div class="faint" style="font-size:10.5px;margin-top:2px">${esc(r.assertion || '')}</div>
          </td>
          <td class="wrap" style="min-width:150px"><div class="risk-inline">${ctrls || '<span class="faint">—</span>'}</div>${(r.ineffective_controls || []).length ? `<div class="cov-flag">Ineffective: ${esc(r.ineffective_controls.join(', '))}</div>` : ''}</td>
          <td class="wrap" style="min-width:170px"><div class="risk-inline">${wps || '<span class="faint">—</span>'}</div><div class="faint" style="font-size:10.5px;margin-top:3px">${esc(r.procedures_total || 0)} procedure${Number(r.procedures_total || 0) === 1 ? '' : 's'}</div></td>
          <td class="wrap" style="min-width:130px"><div class="mono" style="font-weight:650">${esc(r.evidence_count || 0)}</div><div class="cov-bd-row">${breakdown || '<span class="faint">none</span>'}</div></td>
          <td class="wrap" style="min-width:110px">${exs || '<span class="faint">—</span>'}</td>
          <td class="nowrap">${coveragePill(r.status)}</td>
          <td class="nowrap"><button class="link-btn" type="button" data-cov="${esc(r.risk_ref)}">Trace →</button></td>
        </tr>`;
    }).join('');
    return `${intro}
      ${coverageMetricsHtml(s)}
      ${filters}
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th>Risk</th><th>Cycle / assertion</th><th>Controls</th><th>Workpapers / procedures</th><th>Evidence</th><th>Exceptions</th><th>Status</th><th></th></tr></thead>
          <tbody>${tableRows || `<tr><td colspan="8" class="faint" style="padding:18px">No risks match this filter.</td></tr>`}</tbody>
        </table>
      </div>
      <div class="card-sub" style="margin-top:10px">Full workbook: <code>Coverage_Scorecard.xlsx</code> (Summary, Risk Coverage, Deficiencies &amp; Gaps, Evidence Links). Coverage and deficiency counts are also included in the Partner Review Pack and the draft management letter.</div>`;
  }

  async function openCoverageRisk(ref) {
    if (!ref) return;
    openDrawer('Coverage scorecard', `Risk ${ref}`, loadingDrawer('Tracing controls, procedures, evidence and exceptions…'));
    try {
      const data = await ensureCache('coverage', '/scorecard');
      const r = (data && data.rows || []).find((x) => x.risk_ref === ref);
      if (!r) {
        openDrawer('Coverage scorecard', `Risk ${ref}`, emptyNote('This risk could not be found in the current scorecard.'));
        return;
      }
      renderCoverageDrawer(r);
    } catch (err) {
      openDrawer('Coverage scorecard', `Risk ${ref}`, emptyNote(esc(err.message || 'Unknown error')));
    }
  }

  function renderCoverageDrawer(r) {
    const s = state.overview && state.overview.stats || {};
    const wp14 = (state.overview && state.overview.workpapers || []).find((w) => w.workpaper_ref === 'WP-14');
    const ctrlHtml = (r.controls || []).length ? (r.controls || []).map((c) => {
      const ineff = c.conclusion === 'Ineffective';
      const exChips = (c.linked_exception_refs || []).map((x) => `<button class="chip chip-gold" type="button" data-ex="${esc(x)}" style="cursor:pointer">${esc(x)}</button>`).join(' ');
      return `
        <div class="cov-trace-item">
          <div class="cov-trace-head">
            <button class="link-btn mono" type="button" data-control="${esc(c.control_ref)}">${esc(c.control_ref)}</button>
            ${controlPill(c.conclusion)}
            ${c.workpaper_ref ? `<span class="risk-tag">${esc(c.workpaper_ref)}</span>` : ''}
          </div>
          <div class="cov-trace-name">${esc(c.name || 'Control')}</div>
          ${ineff ? `<div class="cov-flag">${esc(c.deficiency || 'Deficiency noted')}</div><div class="faint" style="font-size:11px;margin-top:4px"><strong>Further procedure:</strong> ${esc(c.further_procedure || '—')}</div>` : ''}
          ${exChips ? `<div class="chip-row" style="margin-top:6px">${exChips}</div>` : ''}
        </div>`;
    }).join('') : emptyNote('No controls are linked to this risk.');
    const wpHtml = (r.workpapers || []).length ? (r.workpapers || []).map((w) => `
      <button class="cov-link-row" type="button" data-wp="${esc(w.id)}">
        <span style="font-weight:650;color:var(--text)">${esc(w.display_name || wpName(w.ref))}</span>
        <span class="wrap">${esc(w.title || '')}</span>
        <span class="faint nowrap">${esc(w.procedure_count || 0)} proc.</span>
      </button>`).join('') : emptyNote('No workpapers are linked to this risk.');
    const pbcHtml = (r.pbc_links || []).length ? (r.pbc_links || []).map((p) => {
      const tail = p.exception_ref
        ? `<button class="chip chip-gold" type="button" data-ex="${esc(p.exception_ref)}" style="cursor:pointer">${esc(p.exception_ref)}</button>`
        : p.follow_up_ref
          ? `<span class="chip chip-gold">Scope limitation → ${esc(p.follow_up_ref)}</span>`
          : '<span class="pill pill-good">Agreed</span>';
      return `
        <div class="cov-link-row static">
          <button class="link-btn mono" type="button" data-pbc="${esc(p.pbc_ref)}">${esc(p.pbc_ref)}</button>
          <span class="wrap">${esc(p.title || '')}</span>
          <span class="nowrap">${tail}</span>
        </div>`;
    }).join('') : emptyNote('No PBC requests are linked to this risk.');
    const exHtml = (r.exceptions || []).length ? `
      <div class="linked-ex-list">${(r.exceptions || []).map((ex) => `
        <div class="linked-ex-row">
          <button class="link-btn mono" type="button" data-ex="${esc(ex.exception_ref)}">${esc(ex.exception_ref)}</button>
          <span class="wrap">${esc(ex.title || '')}</span>
          <span class="mono nowrap">${esc(money(ex.amount || 0))}</span>
        </div>`).join('')}</div>` : emptyNote('No exceptions are linked to this risk.');
    const evHtml = (r.evidence_refs || []).length ? `
      <div class="cov-evidence-list">${(r.evidence_refs || []).map((ev) => `
        <div class="cov-evidence-row"><span class="chip chip-blue">EVD-${esc(ev.evidence_id)}</span><span class="faint wrap">${esc((ev.sources || []).slice(0, 4).join(' · '))}</span></div>`).join('')}</div>` : emptyNote('No evidence records are linked to this risk.');
    const statusChips = [
      coveragePill(r.status),
      chip(`${r.inherent_risk || '—'} inherent`, r.inherent_risk === 'High' ? 'chip-rose' : r.inherent_risk === 'Medium' ? 'chip-gold' : 'chip-blue'),
      r.significant ? chip('Significant risk', 'chip-gold') : '',
      r.fraud_risk ? chip('Fraud risk', 'chip-rose') : '',
      chip(`${r.procedures_total || 0} procedures`, 'chip-blue'),
      chip(`${r.evidence_count || 0} evidence records`, 'chip-blue'),
    ].filter(Boolean).join('');
    const html = `
      <div class="chip-row" style="margin-top:0">${statusChips}</div>
      <div class="detail-grid">
        <div class="detail-item"><div class="detail-label">Risk</div><div class="detail-value mono">${esc(r.risk_ref)}</div></div>
        <div class="detail-item"><div class="detail-label">Cycle</div><div class="detail-value">${esc(r.cycle || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Assertion</div><div class="detail-value">${esc(r.assertion || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Controls</div><div class="detail-value">${esc((r.controls || []).length)} (${esc((r.effective_controls || []).length)} effective)</div></div>
        <div class="detail-item"><div class="detail-label">Exceptions</div><div class="detail-value">${esc((r.exception_refs || []).length)}</div></div>
        <div class="detail-item"><div class="detail-label">Distinct evidence</div><div class="detail-value">${esc(r.evidence_count || 0)}</div></div>
      </div>
      <div class="drawer-section"><h3>Risk description</h3><div class="drawer-text">${esc(r.description || '—')}</div></div>
      <div class="drawer-section"><h3>Controls addressing the risk</h3><div class="cov-trace-list">${ctrlHtml}</div></div>
      <div class="drawer-section"><h3>Workpapers &amp; procedures</h3><div class="cov-trace-list">${wpHtml}</div></div>
      <div class="drawer-section"><h3>PBC evidence requests</h3><div class="cov-trace-list">${pbcHtml}</div></div>
      <div class="drawer-section"><h3>Exceptions</h3>${exHtml}</div>
      <div class="drawer-section"><h3>Evidence trail</h3>
        <div class="cov-bd-row" style="margin-bottom:8px">${Object.entries(r.evidence_breakdown || {}).map(([k, v]) => `<span class="cov-bd">${esc(k)} ${esc(v)}</span>`).join('') || '<span class="faint">none</span>'}</div>
        ${evHtml}
      </div>
      ${(r.further_procedures || []).length ? `<div class="drawer-section"><h3>Further procedures required</h3>${r.further_procedures.map((p) => `<div class="callout gold" style="margin-bottom:6px">${esc(p)}</div>`).join('')}</div>` : ''}
      <div class="drawer-section" style="display:flex;gap:8px;flex-wrap:wrap">
        ${wp14 ? `<button class="btn btn-ghost btn-sm" type="button" data-wp="${esc(wp14.id)}">Open coverage scorecard →</button>` : ''}
        <button class="btn btn-ghost btn-sm" type="button" data-tab="pack">Open Partner Review →</button>
      </div>`;
    openDrawer(`Coverage scorecard · ${r.cycle || 'Risk'}`, `${r.risk_ref} · ${s.scorecard_total ? `${s.scorecard_closed || 0}/${s.scorecard_total} risks closed` : 'Risk trace'}`, html);
  }

  // ------------------------------------------------------------------ statements tab
  function renderStatementsTab(st) {
    if (!st) return emptyNote('No statement data available.');
    const checks = st.checks || [];
    const passed = checks.filter((c) => c.passed).length;
    const sub = FS_TABS.map((t) => `<button class="subtab${state.fsTab === t.key ? ' active' : ''}" type="button" data-fs-tab="${esc(t.key)}">${esc(t.label)}</button>`).join('');
    return `
      <div class="tab-intro">
        <div>
          <h2>Draft financial statements</h2>
          <p>IFRS-style primary statements and notes prepared from the trial balance, general ledger and supporting datasets. Figures do not reflect the audit adjustments proposed in the Partner Review Pack.</p>
        </div>
        <div class="intro-badge">${chip(`${passed}/${checks.length} articulation checks passed`, passed === checks.length ? 'chip-green' : 'chip-rose')} ${chip(st.status || 'Draft', 'chip-gold')}</div>
      </div>
      <div class="stmt-head">
        <div>
          <div class="stmt-title">${esc(st.entity || '')}</div>
          <div class="stmt-sub">${esc(st.framework || '')} · year ended ${esc(st.year_end || '')} · ${esc(st.currency || 'USD')} · ${esc(st.prepared_by || '')}</div>
        </div>
        <div class="draft-stamp">DRAFT · SUBJECT TO AUDIT ADJUSTMENTS</div>
      </div>
      <div class="subtabs">${sub}</div>
      <div class="subcard">${renderFsPanel(st)}</div>`;
  }

  function fsRow(line, options = {}) {
    const cls = line.kind === 'total' ? 'total-row' : line.kind === 'subtotal' ? 'subtotal-row' : '';
    const prior = line.prior === undefined || line.prior === null ? '—' : money(line.prior);
    const cur = line.current === undefined || line.current === null ? '—' : money(line.current);
    if (options.single) return `<tr class="${cls}"><td>${esc(line.label)}</td><td>${esc(cur)}</td></tr>`;
    return `<tr class="${cls}"><td>${esc(line.label)}</td><td>${esc(cur)}</td><td>${esc(prior)}</td></tr>`;
  }

  function renderFsPanel(st) {
    switch (state.fsTab) {
      case 'pl': return renderProfitOrLoss(st);
      case 'cash': return renderCashFlows(st);
      case 'equity': return renderEquity(st);
      case 'notes': return renderNotes(st);
      case 'checks': return renderChecks(st);
      case 'sfp':
      default: return renderSfp(st);
    }
  }

  function renderSfp(st) {
    const sfp = st.statement_of_financial_position;
    if (!sfp) return emptyNote('Statement of financial position is not available.');
    const section = (label) => `<tr class="section-row"><td colspan="3">${esc(label)}</td></tr>`;
    const subhead = (label) => `<tr class="subhead-row"><td colspan="3">${esc(label)}</td></tr>`;
    const rows = [
      section('Assets'),
      ...sfp.assets.non_current.map((l) => fsRow(l)),
      ...sfp.assets.current.map((l) => fsRow(l)),
      fsRow(sfp.assets.total),
      section('Equity and liabilities'),
      subhead('Equity'),
      ...sfp.equity.map((l) => fsRow(l)),
      subhead('Liabilities'),
      ...sfp.liabilities.non_current.map((l) => fsRow(l)),
      ...sfp.liabilities.current.map((l) => fsRow(l)),
      fsRow(sfp.liabilities.total),
      fsRow(sfp.total_equity_and_liabilities),
    ].join('');
    return `
      <div class="stmt-head"><div><div class="stmt-title">Statement of Financial Position</div><div class="stmt-sub">As at ${esc(st.year_end)} · ${esc(st.currency)}</div></div></div>
      <div class="table-wrap"><table class="stmt-table">
        <thead><tr><th>Line item</th><th>${esc(String(st.year_end || '').slice(0, 4) || 'Current')}</th><th>Prior year</th></tr></thead>
        <tbody>${rows}</tbody>
      </table></div>`;
  }

  function renderProfitOrLoss(st) {
    const rows = (st.profit_or_loss || []).map((l) => fsRow(l)).join('');
    return `
      <div class="stmt-head"><div><div class="stmt-title">Statement of Profit or Loss</div><div class="stmt-sub">Year ended ${esc(st.year_end)} · ${esc(st.currency)}</div></div></div>
      <div class="table-wrap"><table class="stmt-table">
        <thead><tr><th>Line item</th><th>${esc(String(st.year_end || '').slice(0, 4) || 'Current')}</th><th>Prior year</th></tr></thead>
        <tbody>${rows}</tbody>
      </table></div>
      <div class="card-sub" style="margin-top:11px">Other comprehensive income: ${esc(st.other_comprehensive_income || 'None')}</div>`;
  }

  function renderCashFlows(st) {
    const cf = st.cash_flows;
    if (!cf) return emptyNote('Cash flow statement is not available.');
    const section = (label) => `<tr class="section-row"><td colspan="3">${esc(label)}</td></tr>`;
    const rows = [
      section('Operating activities'),
      ...(cf.operating || []).map((l) => fsRow(l)),
      section('Investing activities'),
      ...(cf.investing || []).map((l) => fsRow(l)),
      section('Financing activities'),
      ...(cf.financing || []).map((l) => fsRow(l)),
      fsRow(cf.net_change),
      fsRow(cf.opening_cash),
      fsRow(cf.closing_cash),
    ].join('');
    return `
      <div class="stmt-head"><div><div class="stmt-title">Statement of Cash Flows</div><div class="stmt-sub">Indirect method · year ended ${esc(st.year_end)} · ${esc(st.currency)}</div></div></div>
      <div class="table-wrap"><table class="stmt-table">
        <thead><tr><th>Line item</th><th>2025</th><th>2024</th></tr></thead>
        <tbody>${rows}</tbody>
      </table></div>`;
  }

  function renderEquity(st) {
    const cie = st.changes_in_equity;
    if (!cie) return emptyNote('Statement of changes in equity is not available.');
    const head = ['Movement', ...(cie.columns || [])].map((c, i) => `<th${i === 0 ? ' style="text-align:left"' : ''}>${esc(c)}</th>`).join('');
    const periodRows = (cie.periods && cie.periods.length ? cie.periods : [{ label: '', rows: cie.rows || [] }]).map((p) => {
      const label = p.label ? `<tr class="section-row"><td colspan="${1 + (cie.columns || []).length}">${esc(p.label)}</td></tr>` : '';
      return label + (p.rows || []).map((r) => {
        const cls = r.kind === 'total' ? 'total-row' : '';
        return `<tr class="${cls}"><td>${esc(r.label)}</td>${(r.values || []).map((v) => `<td>${esc(money(v))}</td>`).join('')}</tr>`;
      }).join('');
    }).join('');
    return `
      <div class="stmt-head"><div><div class="stmt-title">Statement of Changes in Equity</div><div class="stmt-sub">Years ended 31 December 2024 and 2025 · ${esc(st.currency)}</div></div></div>
      <div class="table-wrap"><table class="stmt-table equity-table">
        <thead><tr>${head}</tr></thead>
        <tbody>${periodRows}</tbody>
      </table></div>`;
  }

  function renderNotes(st) {
    const notes = st.notes || [];
    if (!notes.length) return emptyNote('No notes have been generated.');
    return `
      <div class="stmt-head"><div><div class="stmt-title">Notes to the Draft Financial Statements</div><div class="stmt-sub">${notes.length} notes · year ended ${esc(st.year_end)}</div></div></div>
      <div class="notes-list">${notes.map((n) => `
        <div class="note-card">
          <div class="note-num">${esc(n.note)}</div>
          <div>
            <div class="note-title">${esc(n.title)}</div>
            <div class="note-body">${esc(n.body)}</div>
          </div>
        </div>`).join('')}</div>`;
  }

  function renderChecks(st) {
    const checks = st.checks || [];
    const passed = checks.filter((c) => c.passed).length;
    return `
      <div class="stmt-head">
        <div><div class="stmt-title">Articulation Checks</div><div class="stmt-sub">${passed}/${checks.length} checks passed · recomputed from the trial balance, ledger and statements</div></div>
        <div>${chip(st.all_checks_passed ? 'All checks passed' : 'Checks require attention', st.all_checks_passed ? 'chip-green' : 'chip-rose')}</div>
      </div>
      <div class="fs-checks">${checks.map((c) => `
        <div class="fs-check ${c.passed ? 'pass' : 'fail'}">
          <div class="ico">${c.passed ? '✓' : '!'}</div>
          <div>
            <div class="name">${esc(c.name)}</div>
            <div class="detail">${esc(c.detail)}</div>
          </div>
        </div>`).join('')}</div>`;
  }

  // ------------------------------------------------------------------ partner pack tab
  function renderPackTab(pack) {
    if (!pack) return emptyNote('Partner Review Pack not available.');
    const ov = state.overview;
    const isaS = ov.isa || {};
    const ifrsS = ov.ifrs || {};
    const decision = pack.partner_decision || (ov.review_pack && ov.review_pack.partner_decision) || null;
    const dm = decisionMeta(decision);

    const decisionBanner = dm ? `
      <div class="decision-banner ${dm.cls}">
        <div>
          <h3>${esc(dm.title)}</h3>
          <p>${esc(decision.comment || dm.blurb)}</p>
        </div>
        <div class="decision-meta">Recorded by ${esc(decision.partner_name || 'Malwin T\'ng Ming Wei')}<br>${esc(fmtTs(decision.decided_at))}</div>
      </div>` : `
      <div class="decision-banner">
        <div>
          <h3>Awaiting human partner decision</h3>
          <p>The audit team has completed the engagement file and prepared the draft deliverables. Only a human partner can record the decision at this gate; the system never signs or issues a report.</p>
        </div>
        <div class="decision-meta">Decision gate: L4<br>System signature: none</div>
      </div>`;

    const form = `
      <div class="decision-form">
        <div class="card-head">
          <div>
            <div class="card-kicker">Human gate · L4</div>
            <div class="card-title">${decision ? 'Record a new partner decision' : 'Record partner decision'}</div>
            <div class="card-sub">Synthetic demonstration only — this records a workflow decision in the hash-chained audit log and does not sign a real audit report.${decision ? ' The latest decision supersedes earlier ones.' : ''}</div>
          </div>
        </div>
        <div class="form-grid">
          <div class="field">
            <label for="partner-name">Engagement partner</label>
            <input id="partner-name" class="input" type="text" placeholder="Malwin T'ng Ming Wei" value="${esc(decision ? decision.partner_name || '' : 'Malwin T\'ng Ming Wei')}" autocomplete="off">
          </div>
          <div class="field">
            <label for="partner-comment">Review comment</label>
            <textarea id="partner-comment" class="textarea" placeholder="Summarise the partner's rationale, required follow-up, or approval conditions…"></textarea>
          </div>
        </div>
        <div class="decision-actions">
          <button class="btn btn-green btn-sm" type="button" onclick="App.recordDecision('approved')">Approve draft (synthetic)</button>
          <button class="btn btn-amber btn-sm" type="button" onclick="App.recordDecision('returned')">Return for follow-up</button>
          <button class="btn btn-rose btn-sm" type="button" onclick="App.recordDecision('rejected')">Reject</button>
          <span class="spacer"></span>
          <span class="decision-hint">Recorded in the audit log with a hash-chain entry.</span>
        </div>
      </div>`;

    const op = pack.draft_opinion || {};
    const agg = pack.aggregate_misstatement || {};
    const rv = pack.reviewer || {};
    const reviewerNotes = rv.notes || [];
    const reviewerChecks = rv.checks || [];
    const artifacts = (ov.artifacts && ov.artifacts.length) ? ov.artifacts : (pack.artifact_manifest || []);

    const aggRows = (agg.lines || []).map((line) => `
      <tr>
        <td class="mono" style="color:var(--gold-2)">${esc(line.exception_ref)}</td>
        <td class="wrap">${esc(truncate(line.title, 72))}</td>
        <td class="num">${esc(money(line.profit_overstatement))}</td>
        <td class="num">${esc(money(line.asset_overstatement))}</td>
        <td class="num">${esc(money(-Number(line.liability_overstatement || 0)))}</td>
        <td class="wrap faint">${esc(line.disclosure_impact || '—')}</td>
      </tr>`).join('');

    const checksHtml = reviewerChecks.length ? `
      <div class="fs-checks" style="margin-top:11px">${reviewerChecks.map((c) => `
        <div class="fs-check ${c.passed ? 'pass' : 'fail'}">
          <div class="ico">${c.passed ? '✓' : '!'}</div>
          <div><div class="name">${esc(c.name)}</div><div class="detail">${esc(c.detail)}</div></div>
        </div>`).join('')}</div>` : '';

    const reviewerRows = reviewerNotes.map((n) => `
      <tr id="rv-${esc(n.id)}">
        <td class="nowrap"><span class="mono" style="color:var(--gold-2)">${esc(n.id)}</span><div class="faint" style="font-size:10px;margin-top:2px;white-space:normal;max-width:190px">${esc(wpName(n.workpaper_ref))}</div></td>
        <td>${reviewerStatusPill(n.status)}<div style="margin-top:4px">${chip(n.severity || 'Info', n.severity === 'High' ? 'chip-rose' : 'chip-blue')}</div></td>
        <td class="wrap"><div style="color:var(--text)">${esc(n.challenge)}</div><div class="faint" style="margin-top:5px;font-size:11px">Response: ${esc(n.response)}</div></td>
      </tr>`).join('');

    const basisPoints = (op.basis_points || []).map((p) => `<li>${esc(p)}</li>`).join('');
    const kams = (op.key_audit_matters || []).map((k) => `
      <div class="subcard" style="padding:12px 13px;margin-top:8px">
        <div class="card-title" style="font-size:12.5px">${esc(k.matter)}</div>
        <div class="opinion-text" style="font-size:11.5px;margin-top:4px"><strong>Why significant:</strong> ${esc(k.why)}</div>
        <div class="opinion-text" style="font-size:11.5px;margin-top:3px"><strong>How addressed:</strong> ${esc(k.response)}</div>
      </div>`).join('');
    const otherMatters = (op.other_matters || []).map((x) => `<div class="exec-item">${esc(x)}</div>`).join('');
    const openItems = (pack.open_items || []).map((x) => `<div class="open-item">${esc(x)}</div>`).join('');
    const nextSteps = (pack.next_steps || []).map((x, i) => `<div class="next-step"><span class="step-num">${i + 1}</span><span>${esc(x)}</span></div>`).join('');
    const fsChecks = pack.financial_statement_checks || [];
    const fsPassed = fsChecks.filter((c) => c.passed).length;

    // ---- assurance desks, coverage scorecard and draft management letter
    const pbcS = pack.pbc_summary || {};
    const ctrlS = pack.controls_summary || {};
    const jeS = pack.je_summary || {};
    const scS = pack.coverage_scorecard || {};
    const scSum = scS.summary || {};
    const ml = pack.management_letter || {};
    const allEv = (rv.evidence_verification && rv.evidence_verification.all_records) || null;

    const pbcDiffRows = (pbcS.difference_rows || []).map((r) => `
      <tr>
        <td class="mono nowrap"><button class="link-btn mono" type="button" data-pbc="${esc(r.pbc_ref)}">${esc(r.pbc_ref)}</button></td>
        <td class="wrap">${esc(r.title)}</td>
        <td class="num nowrap">${esc(qty(r.schedule_total, r.unit))}</td>
        <td class="num nowrap">${esc(qty(r.tb_balance, r.unit))}</td>
        <td class="num nowrap">${esc(qty(r.difference, r.unit))}</td>
        <td class="wrap">${r.exception_ref ? `<button class="chip chip-gold" type="button" data-ex="${esc(r.exception_ref)}" style="cursor:pointer">${esc(r.exception_ref)}</button>` : r.follow_up_ref ? `<span class="chip chip-gold">Scope limitation → ${esc(r.follow_up_ref)}</span>` : esc(r.resolution || '')}</td>
      </tr>`).join('');
    const ineffRows = (ctrlS.ineffective_items || []).map((c) => `
      <tr>
        <td class="mono nowrap"><button class="link-btn mono" type="button" data-control="${esc(c.control_ref)}">${esc(c.control_ref)}</button><div class="faint" style="font-size:10px;margin-top:2px">${esc(c.cycle || '')}</div></td>
        <td class="nowrap"><div class="risk-inline">${(c.risk_refs || []).map((x) => `<span class="risk-tag">${esc(x)}</span>`).join('')}</div></td>
        <td class="wrap"><div class="ctrl-deficiency">${esc(c.deficiency || '')}</div><div class="faint" style="margin-top:4px;font-size:10.8px"><strong>Further:</strong> ${esc(c.further_procedure || '')}</div><div style="margin-top:5px">${(c.linked_exception_refs || []).map((x) => `<button class="chip chip-gold" type="button" data-ex="${esc(x)}" style="cursor:pointer">${esc(x)}</button>`).join(' ')}</div></td>
      </tr>`).join('');
    const jeHighRows = (jeS.high_risk_items || []).map((r) => `
      <tr>
        <td class="mono nowrap"><button class="link-btn mono" type="button" data-je="${esc(r.entry_no)}">${esc(r.entry_no)}</button></td>
        <td class="nowrap mono">${esc(r.journal_date || '')}</td>
        <td class="nowrap">${esc(r.posted_by || '')}</td>
        <td class="nowrap">${esc(r.reference || '')}</td>
        <td class="num nowrap">${esc(money(r.amount))}</td>
        <td class="num">${esc(r.hit_count)}</td>
        <td class="wrap">${(r.rules_hit || []).map((c) => `<span class="rule-chip">${esc(c)}</span>`).join('')}</td>
        <td class="nowrap">${r.linked_exception_ref ? `<button class="link-btn mono" type="button" data-ex="${esc(r.linked_exception_ref)}">${esc(r.linked_exception_ref)}</button>` : '<span class="faint">—</span>'}</td>
      </tr>`).join('');
    const scRows = (scS.rows || []).map((r) => `
      <tr>
        <td class="mono nowrap"><button class="link-btn mono" type="button" data-cov="${esc(r.risk_ref)}">${esc(r.risk_ref)}</button></td>
        <td class="wrap">${esc(r.cycle || '')} <span class="faint">/ ${esc(r.assertion || '')}</span></td>
        <td class="wrap">${(r.controls || []).map((c) => `<span class="risk-tag ctrl${c.conclusion === 'Ineffective' ? ' ineff' : ''}">${esc(c.control_ref)}</span>`).join(' ') || '<span class="faint">—</span>'}</td>
        <td class="wrap">${(r.linked_procedures || []).map((w) => `<span class="risk-tag">${esc(w)}</span>`).join(' ') || '<span class="faint">—</span>'}</td>
        <td class="num">${esc(r.evidence_count || 0)}</td>
        <td class="wrap">${(r.exception_refs || []).map((x) => `<button class="chip chip-gold" type="button" data-ex="${esc(x)}" style="cursor:pointer">${esc(x)}</button>`).join(' ') || '<span class="faint">—</span>'}</td>
        <td class="nowrap">${coveragePill(r.status)}</td>
      </tr>`).join('');
    const mlRecs = (ml.recommendations || []).map((x) => `<div class="exec-item">${esc(x)}</div>`).join('');
    const mlRespRows = (ml.response_items || []).map((r) => `
      <tr>
        <td class="mono nowrap">${esc(r.ref)}</td>
        <td class="wrap">${esc(r.area || '')}</td>
        <td class="wrap">${esc(r.observation || '')}</td>
        <td class="wrap">${esc(r.recommendation || '')}</td>
        <td class="wrap faint">${esc(r.management_response || '—')}</td>
        <td class="wrap faint">${esc(r.owner || '—')}</td>
        <td class="wrap faint">${esc(r.due_date || '—')}</td>
      </tr>`).join('');

    return `
      <div class="tab-intro">
        <div>
          <h2>Partner Review Pack</h2>
          <p>Final review file for the engagement partner: draft opinion, misstatement schedule, PBC/control/JE assurance summaries, risk coverage scorecard, draft management letter, independent reviewer challenges, open items and deliverables. Generated ${esc(fmtTs(pack.generated_at))} · pack stage: ${esc(pack.stage || 'final')}.</p>
        </div>
        <div class="intro-badge">${chip(op.type || 'Draft opinion', op.qualified ? 'chip-gold' : 'chip-green')} ${chip(`FS checks ${fsPassed}/${fsChecks.length}`, fsPassed === fsChecks.length ? 'chip-green' : 'chip-rose')} ${chip(`${scSum.closed || 0}/${scSum.total || 0} risks closed`, (scSum.closed || 0) === (scSum.total || 0) && scSum.total ? 'chip-green' : 'chip-gold')} ${chip(`${rv.open_challenges || 0} open challenges`, (rv.open_challenges || 0) > 0 ? 'chip-gold' : 'chip-green')}</div>
      </div>
      ${decisionBanner}
      ${form}

      <div class="pack-section">
        <h3>Executive summary</h3>
        <div class="exec-list">${(pack.executive_summary || []).map((x) => `<div class="exec-item">${esc(x)}</div>`).join('')}</div>
      </div>

      <div class="pack-section">
        <h3>Draft audit opinion</h3>
        <div class="pack-opinion">
          <div class="chip-row" style="margin-top:0;margin-bottom:8px">${chip(op.status || 'DRAFT — NOT SIGNED', 'chip-gold')} ${chip(op.addressee || '', 'chip-blue')}</div>
          <h4>${esc(op.type || 'Draft opinion')}</h4>
          <p>${esc(op.opinion_paragraph || '')}</p>
          <h4 style="font-size:13px">${esc(op.basis_heading || 'Basis for Opinion')}</h4>
          <p>${esc(op.basis_paragraph || '')}</p>
          <ul>${basisPoints}</ul>
          <h4 style="font-size:13px;margin-top:13px">Key Audit Matters</h4>
          ${kams}
          <h4 style="font-size:13px;margin-top:13px">Going concern</h4>
          <p>${esc(op.going_concern || '')}</p>
          ${otherMatters ? `<h4 style="font-size:13px;margin-top:13px">Other matters</h4><div class="exec-list">${otherMatters}</div>` : ''}
          <p class="faint" style="margin-top:10px;font-size:11px">Signature: ${esc(op.signature_block || 'Not signed.')}</p>
        </div>
      </div>

      <div class="pack-section">
        <h3>Aggregate misstatement schedule</h3>
        <div class="subcard">
          <div class="chip-row" style="margin-top:0;margin-bottom:10px">
            ${chip(`Profit overstatement ${money(agg.profit_overstatement)}`, 'chip-rose')}
            ${chip(`Net assets overstatement ${money(agg.assets_net_overstatement)}`, 'chip-gold')}
            ${chip(`Liabilities understated ${money(agg.liabilities_net_understatement)}`, 'chip-blue')}
            ${chip(`Identity ${agg.identity_holds ? 'holds' : 'does not hold'}`, agg.identity_holds ? 'chip-green' : 'chip-rose')}
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Ref</th><th>Exception</th><th class="num">Profit overstatement</th><th class="num">Asset overstatement</th><th class="num">Liabilities understated</th><th>Disclosure impact</th></tr></thead>
              <tbody>
                ${aggRows}
                <tr class="total-row"><td colspan="2">Aggregate known misstatement</td><td class="num">${esc(money(agg.profit_overstatement))}</td><td class="num">${esc(money(agg.assets_net_overstatement))}</td><td class="num">${esc(money(agg.liabilities_net_understatement))}</td><td class="wrap faint">Identity difference ${esc(money(agg.balance_sheet_identity_difference))}</td></tr>
              </tbody>
            </table>
          </div>
          <div class="card-sub" style="margin-top:9px">${esc(agg.note || '')}</div>
        </div>
      </div>

      <div class="pack-section">
        <h3>Assurance desks — PBC, tests of controls and JE analytics</h3>
        <div class="subcard">
          <div class="card-head">
            <div>
              <div class="card-kicker">Assurance desk · ${esc(wpName('WP-11'))}</div>
              <div class="card-title">PBC reconciliation desk</div>
              <div class="card-sub">Every difference between the PBC schedule and the ledger/TB reference is classified: either linked to a quantified exception or, where no audit evidence exists at all, carried as a scope limitation to the Independent Reviewer.</div>
            </div>
          </div>
          <div class="chip-row" style="margin-top:10px">
            ${chip(`${pbcS.total || 0} requests`, 'chip-blue')}
            ${chip(`${pbcS.agreed || 0} agreed`, 'chip-green')}
            ${chip(`${pbcS.differences || 0} differences`, (pbcS.differences || 0) ? 'chip-gold' : 'chip-green')}
            ${chip(`${pbcS.exception_linked_differences || 0} linked to exceptions`, 'chip-gold')}
            ${chip(`${(pbcS.scope_limitation_refs || []).length} scope limitation`, (pbcS.scope_limitation_refs || []).length ? 'chip-rose' : 'chip-green')}
            ${chip(`${pbcS.messages || 0} desk messages`, 'chip-blue')}
          </div>
          ${pbcDiffRows ? `
            <div class="table-wrap" style="margin-top:11px">
              <table class="data-table">
                <thead><tr><th>Ref</th><th>Request</th><th class="num">Schedule</th><th class="num">Ledger / TB</th><th class="num">Difference</th><th>Resolution</th></tr></thead>
                <tbody>${pbcDiffRows}</tbody>
              </table>
            </div>` : emptyNote('No PBC differences recorded.')}
          <div class="card-sub" style="margin-top:9px">${(pbcS.scope_limitation_refs || []).length
            ? `Scope limitation ${esc((pbcS.scope_limitation_refs || []).join(', '))} → Reviewer ${esc((pbcS.scope_follow_up_refs || []).join(', '))}. It is <strong>not</strong> aggregated as a quantified misstatement and is not linked to an exception.`
            : 'No scope limitations recorded in the PBC desk.'}</div>
        </div>
        <div class="subcard" style="margin-top:12px">
          <div class="card-head">
            <div>
              <div class="card-kicker">Assurance desk · ${esc(wpName('WP-12'))}</div>
              <div class="card-title">Tests of controls</div>
              <div class="card-sub">Controls concluded ineffective are not treated as a basis for reliance: each carries the deficiency, the further substantive procedure performed and the linked exceptions.</div>
            </div>
          </div>
          <div class="chip-row" style="margin-top:10px">
            ${chip(`${ctrlS.total || 0} controls tested`, 'chip-blue')}
            ${chip(`${ctrlS.effective || 0} effective`, 'chip-green')}
            ${chip(`${ctrlS.ineffective || 0} ineffective`, (ctrlS.ineffective || 0) ? 'chip-rose' : 'chip-green')}
            ${chip(`${ctrlS.further_procedures || 0} further procedures`, 'chip-gold')}
            ${chip(`${ctrlS.exceptions_total || 0} exceptions linked`, 'chip-gold')}
          </div>
          ${ineffRows ? `
            <div class="table-wrap" style="margin-top:11px">
              <table class="data-table">
                <thead><tr><th>Control</th><th>Risks</th><th>Deficiency, further procedure &amp; linked exceptions</th></tr></thead>
                <tbody>${ineffRows}</tbody>
              </table>
            </div>` : emptyNote('No ineffective controls recorded.')}
        </div>
        <div class="subcard" style="margin-top:12px">
          <div class="card-head">
            <div>
              <div class="card-kicker">Assurance desk · ${esc(wpName('WP-13'))}</div>
              <div class="card-title">Journal entry analytics</div>
              <div class="card-sub">High-risk manual journals — entries hitting three or more rules, or carrying a direct exception link — are listed here for partner attention and cross-referenced to the full population on the JE Analytics tab.</div>
            </div>
          </div>
          <div class="chip-row" style="margin-top:10px">
            ${chip(`${jeS.population || 0} manual journals`, 'chip-blue')}
            ${chip(`${jeS.flagged_entries || 0} flagged`, 'chip-gold')}
            ${chip(`${jeS.high_risk_entries || 0} high risk`, 'chip-rose')}
            ${chip(`${jeS.total_hits || 0} rule hits`, 'chip-blue')}
            ${chip(`${(jeS.linked_exception_refs || []).length} linked exceptions`, 'chip-gold')}
          </div>
          ${jeHighRows ? `
            <div class="table-wrap" style="margin-top:11px">
              <table class="data-table">
                <thead><tr><th>Entry</th><th>Date</th><th>Posted by</th><th>Reference</th><th class="num">Amount</th><th class="num">Hits</th><th>Rules hit</th><th>Exception</th></tr></thead>
                <tbody>${jeHighRows}</tbody>
              </table>
            </div>` : emptyNote('No high-risk journals flagged.')}
        </div>
      </div>

      <div class="pack-section">
        <h3>Methodology &amp; compliance snapshot — ISA and IFRS</h3>
        <div class="subcard">
          <div class="card-head">
            <div>
              <div class="card-kicker">ISA methodology · IFRS Accounting Standards</div>
              <div class="card-title">${isaS.addressed || 0}/${isaS.applicable || 0} applicable ISA standards mapped · IFRS ${ifrsS.compliant || 0} compliant / ${ifrsS.exceptions || 0} exception / ${ifrsS.enhancements || 0} enhancement</div>
              <div class="card-sub">The draft financial statements are <strong>not yet in full compliance with IFRS Accounting Standards</strong>. The IFRS checklist is a working-paper evaluation, not a compliance certificate; the system never signs.</div>
            </div>
            <button class="btn btn-ghost btn-sm" type="button" data-tab="methodology">Open methodology →</button>
          </div>
          <div class="chip-row" style="margin-top:10px">
            ${chip(`${isaS.workpapers_total || 0} working papers`, 'chip-blue')}
            ${chip(`ISA ${isaS.performed || 0} performed · ${isaS.simulated || 0} simulated · ${isaS.considered || 0} considered · ${isaS.partial || 0} partial · ${isaS.not_applicable || 0} N/A · ${isaS.unmapped || 0} unmapped`, 'chip-blue')}
            ${chip(`IFRS ${ifrsS.total || 0} mapped · ${ifrsS.in_scope || 0} in scope`, 'chip-gold')}
            ${chip(`IFRS exceptions: ${(ifrsS.exception_standards || []).join(', ') || 'none'}`, 'chip-rose')}
            ${chip(`IFRS enhancements: ${ifrsS.enhancements || 0}`, 'chip-gold')}
            ${chip(`IFRS N/A ${ifrsS.not_applicable || 0} · not yet effective ${ifrsS.not_yet_effective || 0}`, 'chip-blue')}
          </div>
          <div class="card-sub" style="margin-top:8px">${esc(ifrsS.conclusion || '')}</div>
        </div>
      </div>

      <div class="pack-section">
        <h3>Risk coverage scorecard · ${esc(wpName('WP-14'))}</h3>
        <div class="subcard">
          <div class="card-head">
            <div>
              <div class="card-kicker">Closed loop · risk → control → procedure → evidence → conclusion</div>
              <div class="card-title">${scSum.closed || 0}/${scSum.total || 0} risks closed loop · ${pct(scSum.closure_rate || 0)} closure · ${scSum.covered || 0} covered without a control deficiency</div>
              <div class="card-sub">A risk is closed when it has at least one linked procedure and at least one evidence record. Where a linked control is ineffective the risk is reported as a deficiency with further procedures performed, never as clean coverage. Gaps are never suppressed.</div>
            </div>
            <button class="btn btn-ghost btn-sm" type="button" data-tab="coverage">Open scorecard →</button>
          </div>
          ${coverageMetricsHtml(scSum)}
          ${scRows ? `
            <div class="table-wrap" style="margin-top:12px">
              <table class="data-table">
                <thead><tr><th>Risk</th><th>Cycle / assertion</th><th>Controls</th><th>Procedures</th><th class="num">Evidence</th><th>Exceptions</th><th>Status</th></tr></thead>
                <tbody>${scRows}</tbody>
              </table>
            </div>` : emptyNote('No scorecard rows recorded.')}
        </div>
      </div>

      <div class="pack-section">
        <h3>Management letter &amp; internal control deficiency communication (DRAFT — NOT SIGNED)</h3>
        <div class="subcard">
          <div class="chip-row" style="margin-top:0;margin-bottom:10px">
            ${chip(ml.status || 'DRAFT — NOT SIGNED — SYNTHETIC DEMONSTRATION', 'chip-gold')}
            ${chip('Draft only — never signed by the system', 'chip-rose')}
          </div>
          <div class="card-title">${esc(ml.title || 'Management Letter and Internal Control Deficiency Communication (DRAFT)')}</div>
          <div class="card-sub" style="margin-top:4px"><strong>${esc(ml.addressee || '')}</strong><br>${esc(ml.subject || '')}</div>
          <p class="opinion-text" style="font-size:11.5px;margin-top:9px">${esc(ml.intro || '')}</p>
          <div class="chip-row">
            ${chip(`${(ml.summary || {}).ineffective_controls || 0} control deficiencies`, 'chip-rose')}
            ${chip(`${(ml.summary || {}).pbc_differences || 0} PBC differences`, 'chip-gold')}
            ${chip(`${(ml.summary || {}).pbc_scope_limitations || 0} scope limitation`, 'chip-gold')}
            ${chip(`${(ml.summary || {}).je_flagged_entries || 0} JE flagged (${(ml.summary || {}).je_high_risk_entries || 0} high risk)`, 'chip-gold')}
            ${chip(`${(ml.summary || {}).risk_deficiencies || 0} risk deficiencies`, 'chip-gold')}
            ${chip(`${(ml.summary || {}).risk_coverage_gaps || 0} coverage gaps`, 'chip-green')}
          </div>
          <div class="card-kicker" style="margin-top:12px">Recommendations</div>
          <div class="exec-list" style="margin-top:6px">${mlRecs || emptyNote('No recommendations recorded.')}</div>
          <div class="card-kicker" style="margin-top:14px">Management response schedule (${(ml.response_items || []).length} items — management fields intentionally blank)</div>
          <div class="table-wrap" style="margin-top:6px">
            <table class="data-table">
              <thead><tr><th>Ref</th><th>Area</th><th>Observation</th><th>Recommendation</th><th>Management response</th><th>Owner</th><th>Due date</th></tr></thead>
              <tbody>${mlRespRows || `<tr><td colspan="7">${emptyNote('No response items.')}</td></tr>`}</tbody>
            </table>
          </div>
          <div class="card-sub" style="margin-top:9px">${esc(ml.management_response_note || '')}</div>
          <div class="subcard" style="margin-top:11px">
            <div class="card-kicker">Draft sign-off — NOT SIGNED</div>
            <div class="mono" style="font-size:11px;margin-top:6px;white-space:pre-line">${esc(ml.signoff || '')}</div>
          </div>
          <div class="card-sub" style="margin-top:9px">${esc(ml.boundary_note || '')} Download the draft as <strong>Management_Letter_Draft.docx</strong> / <strong>.pdf</strong> on the Deliverables tab.</div>
        </div>
      </div>

      <div class="pack-section">
        <h3>Independent reviewer challenges</h3>
        <div class="subcard">
          <div class="chip-row" style="margin-top:0;margin-bottom:10px">
            ${chip(`${rv.open_challenges || 0} open`, (rv.open_challenges || 0) > 0 ? 'chip-gold' : 'chip-green')}
            ${chip(`${rv.resolved_or_passed || 0} passed or resolved`, 'chip-green')}
            ${chip(`Exception evidence ${rv.evidence_verification ? `${rv.evidence_verification.verified}/${rv.evidence_verification.total} verified` : 'not verified'}`, rv.evidence_verification && rv.evidence_verification.all_ok ? 'chip-green' : 'chip-rose')}
            ${allEv ? chip(`All evidence records ${allEv.verified}/${allEv.total} verified`, allEv.all_ok ? 'chip-green' : 'chip-rose') : ''}
            ${chip(`Reviewer checks ${rv.all_checks_passed ? 'passed' : 'need attention'}`, rv.all_checks_passed ? 'chip-green' : 'chip-rose')}
          </div>
          ${checksHtml}
          ${reviewerNotes.length ? `
            <div class="table-wrap" style="margin-top:13px">
              <table class="data-table">
                <thead><tr><th>Challenge</th><th>Status</th><th>Challenge &amp; response</th></tr></thead>
                <tbody>${reviewerRows}</tbody>
              </table>
            </div>` : emptyNote('No reviewer notes recorded.')}
        </div>
      </div>

      <div class="pack-section">
        <h3>Open items &amp; next steps</h3>
        <div class="overview-grid">
          <div class="subcard">
            <div class="card-title" style="margin-bottom:9px">Open items</div>
            ${openItems ? `<div class="open-list">${openItems}</div>` : emptyNote('No open reviewer challenges.')}
          </div>
          <div class="subcard">
            <div class="card-title" style="margin-bottom:9px">Next steps</div>
            <div class="next-steps">${nextSteps || emptyNote('No next steps recorded.')}</div>
          </div>
        </div>
      </div>

      <div class="pack-section">
        <h3>Deliverables</h3>
        <div class="subcard deliverable-callout">
          <div>
            <div class="card-title">${artifacts.length} deliverable${artifacts.length === 1 ? '' : 's'} ready for download</div>
            <div class="card-sub">Partner Review Pack, draft audit report and draft management letter in DOCX/PDF; Workpapers, Financial Statements, PBC Ledger, Control Testing, JE Analysis, Coverage Scorecard, ISA Compliance Matrix, Audit Plan Matrix and IFRS Compliance Checklist in XLSX; Exceptions Register in CSV and the Audit Log in JSON.</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <a class="btn btn-ghost btn-sm" href="/api/engagements/${esc(state.currentId)}/artifacts.zip" download>Download all (ZIP) ↓</a>
            <button class="btn btn-primary btn-sm" type="button" data-tab="deliverables">Open deliverables →</button>
          </div>
        </div>
      </div>`;
  }

  // ------------------------------------------------------------------ audit trail tab
  function renderTrailTab(log) {
    if (!log) return emptyNote('Audit log not available.');
    const ver = log.verification || {};
    const entries = log.entries || [];
    const valid = Boolean(ver.valid);
    const rows = entries.map((e) => {
      const details = String(e.details || '');
      const ts = e.ts || '';
      return `
        <tr>
          <td class="mono faint nowrap">${esc(e.id)}</td>
          <td class="nowrap" style="font-size:11px;color:var(--text-2)">${esc(fmtTs(ts))}</td>
          <td class="log-actor nowrap">${esc(e.actor)}</td>
          <td class="nowrap"><span class="log-action">${esc(e.action)}</span></td>
          <td><div class="log-details" title="${esc(details)}">${esc(details)}</div></td>
          <td class="hash nowrap" title="Hash ${esc(e.hash)}\nPrev ${esc(e.prev_hash)}">${esc(hashShort(e.hash, 16))}</td>
        </tr>`;
    }).join('');
    return `
      <div class="tab-intro">
        <div>
          <h2>Append-only audit trail</h2>
          <p>Every stage start and completion, fieldwork result and partner decision is appended to a SHA-256 hash chain. Any edit to an earlier entry breaks verification from that point onward.</p>
        </div>
        <div class="intro-badge">${chip(`${entries.length} entries`, 'chip-gold')} ${chip(valid ? 'Hash chain valid' : 'Hash chain broken', valid ? 'chip-green' : 'chip-rose')}</div>
      </div>
      <div class="chain-banner${valid ? '' : ' bad'}">
        <div>
          <div class="chain-title">${valid ? '✓ Audit log hash chain verified' : '✗ Audit log hash chain broken'}</div>
          <div class="chain-meta">${entries.length} entries · ${valid ? `head ${esc(hashShort(ver.head, 24))}` : `broken at entry #${esc(ver.broken_at)}`} · verification recomputed from the stored chain</div>
        </div>
        <div class="chain-head">${valid ? `HEAD ${esc(ver.head || 'GENESIS')}` : `BROKEN_AT ${esc(ver.broken_at)}`}</div>
      </div>
      <div class="subcard">
        ${entries.length ? `
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>#</th><th>Timestamp</th><th>Actor</th><th>Action</th><th>Details</th><th>Entry hash</th></tr></thead>
              <tbody>${rows}</tbody>
            </table>
          </div>` : emptyNote('No audit log entries recorded for this engagement.')}
      </div>`;
  }

  // ------------------------------------------------------------------ drawers
  // ------------------------------------------------------------------ ISA methodology tab
  function isaStatusPill(status) {
    const map = {
      performed: ['Performed (synthetic)', 'st-good'],
      simulated: ['Simulated (synthetic)', 'st-warn'],
      considered: ['Considered', 'st-info'],
      partial: ['Partial', 'st-warn'],
      not_performed: ['Not performed', 'st-bad'],
      not_applicable: ['Not applicable', 'st-neutral'],
    };
    const entry = map[status] || [status || '—', 'st-neutral'];
    return `<span class="status-pill ${entry[1]}">${esc(entry[0])}</span>`;
  }

  function ifrsStatusPill(status) {
    const map = {
      compliant: ['Compliant', 'st-good'],
      exception: ['Exception (primary)', 'st-bad'],
      consequential: ['Consequential (IAS 1.16)', 'st-warn'],
      enhancement: ['Enhancement', 'st-warn'],
      not_applicable: ['Not applicable', 'st-neutral'],
      not_yet_effective: ['Not yet effective', 'st-neutral'],
    };
    const entry = map[status] || [status || '—', 'st-neutral'];
    return `<span class="status-pill ${entry[1]}" title="${esc(status || '')}">${esc(entry[0])}</span>`;
  }

  function renderMethodologyTab(m) {
    if (!m) return emptyNote('ISA methodology read model is not available.');
    const s = m.summary || {};
    const phases = m.phases || [];
    const standards = (m.isa_compliance || {}).items || [];
    const plan = m.plan_matrix || [];
    const register = m.signoff_register || [];
    const groups = (m.sampling || {}).groups || [];
    const completion = m.completion || {};
    const en = m.engagement || {};
    const doneCount = Number(completion.items_done || 0);
    const totalCount = Number(completion.items_total || 0);

    const phaseCards = phases.map((p) => `
      <div class="phase-card ${p.status === 'Complete' ? 'done' : ''}">
        <div class="phase-top"><span class="phase-name">${esc(p.label)}</span><span class="pill ${p.status === 'Complete' ? 'pill-good' : 'pill-info'}">${esc(p.status)}</span></div>
        <div class="phase-objective">${esc(p.objective)}</div>
        <div class="phase-meta"><span>${(p.workpapers || []).length}/${(p.workpapers_expected || []).length} working papers</span><span>${Number(p.procedures || 0)} procedures</span></div>
        <div class="phase-wps">${(p.workpapers || []).map((r) => `<span class="isa-tag">${esc(wpName(r))}</span>`).join('') || '<span class="faint">Not started</span>'}</div>
      </div>`).join('');

    const isaRows = standards.map((i) => `
      <tr>
        <td class="nowrap"><div class="mono" style="color:var(--gold-2);font-weight:700">${esc(i.code)}</div><div class="faint" style="font-size:10.5px">${esc(i.phase_label || '')}</div></td>
        <td class="wrap"><div style="color:var(--text);font-weight:650">${esc(i.title)}</div><div class="isa-req">${(i.requirements || []).map((r) => esc(r)).join(' · ')}</div></td>
        <td class="nowrap">${isaStatusPill(i.status)}</td>
        <td class="wrap"><div class="wp-conclusion" style="max-width:420px">${esc(i.performed || '')}</div></td>
        <td>${(i.workpapers || []).length ? (i.workpapers || []).map((r) => `<span class="isa-tag">${esc(wpName(r))}</span>`).join('') : '<span class="faint">—</span>'}</td>
        <td class="wrap"><div class="isa-limit">${esc(i.limitation || '')}</div></td>
      </tr>`).join('');

    const ifrsData = m.ifrs_compliance || {};
    const ifrsS = ifrsData.summary || {};
    const ifrsItems = ifrsData.items || [];
    const ifrsInScope = ifrsItems.filter((i) => i.status !== 'not_applicable' && i.status !== 'not_yet_effective');
    const ifrsRows = ifrsInScope.map((i) => {
      const exc = (i.exception_refs || []).map((r) => `<button class="chip chip-gold" type="button" data-ex="${esc(r)}" style="cursor:pointer">${esc(r)}</button>`).join(' ') + ((i.disclosure_gaps || []).length ? `<div class="faint" style="font-size:10.5px;margin-top:4px;max-width:220px">${i.disclosure_gaps.map((g) => esc(g)).join('; ')}</div>` : '');
      return `
        <tr>
          <td class="nowrap"><div class="mono" style="color:var(--gold-2);font-weight:700">${esc(i.code)}</div><div class="faint" style="font-size:10.5px">${esc(i.category || '')}</div></td>
          <td class="wrap"><div style="color:var(--text);font-weight:650">${esc(i.title)}</div><div class="isa-req">${(i.requirements || []).map((r) => esc(r)).join(' · ')}</div></td>
          <td class="nowrap">${ifrsStatusPill(i.status)}</td>
          <td class="wrap"><div class="wp-conclusion" style="max-width:420px">${esc(i.performed || '')}</div></td>
          <td class="nowrap">${exc || '<span class="faint">—</span>'}</td>
          <td>${(i.workpapers || []).length ? (i.workpapers || []).map((r) => `<span class="isa-tag">${esc(wpName(r))}</span>`).join('') : '<span class="faint">—</span>'}</td>
          <td class="wrap"><div style="color:var(--text);font-weight:600">${esc(i.conclusion || '')}</div><div class="isa-limit">${esc(i.limitation || '')}</div></td>
        </tr>`;
    }).join('');
    const ifrsMapRows = (ifrsData.statement_map || []).map((st) => `
      <tr>
        <td class="wrap"><div style="color:var(--text);font-weight:650">${esc(st.statement)}</div><div class="faint" style="font-size:10.5px">${esc(st.focus || '')}</div></td>
        <td class="nowrap mono">${Number(st.standards_count || 0)}</td>
        <td class="wrap"><div class="isa-req">${(st.standards || []).map((x) => esc(x)).join(' · ')}</div></td>
        <td class="wrap">${(st.exceptions || []).map((x) => `<button class="chip chip-gold" type="button" data-ex="${esc(x)}" style="cursor:pointer">${esc(x)}</button>`).join(' ') || '<span class="faint">—</span>'}</td>
        <td class="wrap" style="color:var(--text);font-weight:600">${esc(st.conclusion || '')}</td>
      </tr>`).join('');

    const planRows = plan.map((r) => {
      const controls = (r.controls || []).map((c) => `<span class="isa-tag ${c.conclusion === 'Ineffective' ? 'tag-bad' : 'tag-good'}" title="${esc(c.name || '')}">${esc(c.control_ref)} ${esc(c.conclusion === 'Ineffective' ? '×' : '✓')}</span>`).join(' ');
      const wps = (r.workpapers || []).map((w) => `<button class="isa-tag tag-link" type="button" data-wp="${esc(w.id)}" title="${esc(w.title || '')}">${esc(w.display_name || wpName(w.ref))}</button>`).join(' ');
      const findings = (r.exceptions || []).map((e) => `<button class="chip chip-gold" type="button" data-ex="${esc(e.exception_ref || e)}" style="cursor:pointer">${esc(e.exception_ref || e)}</button>`).join(' ');
      const sig = [r.significant ? '<span class="isa-tag tag-bad">Significant</span>' : '', r.fraud_risk ? '<span class="isa-tag tag-bad">Fraud</span>' : ''].join(' ');
      const stCls = r.gap ? 'pill-high' : r.covered ? 'pill-good' : 'pill-warn';
      return `
        <tr>
          <td class="nowrap"><div class="mono" style="color:var(--gold-2);font-weight:700">${esc(r.risk_ref)}</div><div class="faint" style="font-size:10.5px">${esc(r.inherent_risk || '')}</div></td>
          <td class="wrap"><div style="color:var(--text);font-weight:650">${esc(r.description || '')}</div><div class="faint" style="font-size:10.5px;margin-top:2px">${esc(r.cycle || '')} · ${esc(r.assertion || '')}</div><div style="margin-top:4px">${sig}</div></td>
          <td>${controls || '<span class="faint">—</span>'}</td>
          <td class="wrap"><div class="wp-conclusion" style="max-width:300px">${esc(r.planned_response || '')}</div></td>
          <td>${wps || '<span class="faint">—</span>'}</td>
          <td class="nowrap"><div class="mono">${Number(r.evidence_count || 0)}</div>${findings ? `<div style="margin-top:4px">${findings}</div>` : ''}</td>
          <td class="nowrap"><span class="pill ${stCls}">${esc(r.gap ? 'Coverage gap' : r.covered ? 'Covered' : 'Deficiency — further procedures')}</span></td>
        </tr>`;
    }).join('');

    const samplingRows = groups.map((g) => `
      <tr>
        <td class="wrap"><div style="color:var(--text);font-weight:650">${esc(g.label)}</div><div class="faint" style="font-size:10.5px">${esc(g.population)}</div></td>
        <td class="wrap">${esc(g.selection)}</td>
        <td class="nowrap">${esc(g.sample)}</td>
        <td class="nowrap mono">${Number(g.exceptions || 0)}</td>
        <td class="wrap">${esc(g.result)}</td>
      </tr>`).join('');

    const completionItems = (completion.items || []).map((i) => `
      <div class="completion-item ${i.done ? 'done' : 'open'}">
        <div class="completion-mark">${i.done ? '✓' : '○'}</div>
        <div><div class="completion-label">${esc(i.label)}</div><div class="completion-detail">${esc(i.detail)}</div></div>
      </div>`).join('');

    const openPoints = (completion.open_review_points || []).map((n) => `
      <div class="reviewer-mini">
        <div class="reviewer-mini-top"><span class="reviewer-id">${esc(n.id)} · ${esc(wpName(n.workpaper_ref))}</span><span class="pill pill-high">Open</span></div>
        <div class="reviewer-text">${esc(n.challenge || '')}</div>
      </div>`).join('');

    const signoffRows = register.map((r) => {
      const wp = (m.workpaper_index || []).find((w) => w.ref === r.ref);
      return `
        <tr>
          <td class="wrap"><button class="link-btn" style="font-weight:650;text-align:left" type="button" data-wp="${esc(wp ? wp.id : '')}" ${wp ? '' : 'disabled'}>${esc(r.display_name || wp && wp.display_name || r.title)}</button><div class="faint" style="font-size:10.5px;margin-top:2px">${esc(r.phase_label || '')}</div></td>
          <td class="wrap"><div>${esc(r.prepared_by || '—')}</div><div class="faint" style="font-size:10.5px">${esc(r.prepared_at ? fmtTs(r.prepared_at) : '—')}</div></td>
          <td class="wrap"><div>${esc(r.reviewed_by || '—')}</div><div class="faint" style="font-size:10.5px">${esc(r.reviewed_at ? fmtTs(r.reviewed_at) : '—')}</div></td>
          <td class="nowrap"><span class="pill ${String(r.review_status || '').startsWith('Reviewed — open') ? 'pill-warn' : 'pill-good'}">${esc(r.review_status || '—')}</span></td>
          <td class="wrap"><span class="pill pill-warn">${esc(r.partner_signoff || 'Pending — human partner')}</span></td>
        </tr>`;
    }).join('');

    return `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Methodology · ${esc(en.framework || 'IFRS')} · ISA</div>
          <h2>ISA methodology &amp; engagement file</h2>
          <p>How this demonstration engagement applies International Standards on Auditing and the IFRS Accounting Standards: the standards addressed, the draft IFRS compliance checklist, the seven audit phases, the risk-response matrix, sampling strategy, completion checklist and sign-off register. Every working paper is cross-referenced to the standards it supports.</p>
        </div>
        <div class="intro-badge">
          ${chip(`${s.addressed || 0}/${s.applicable || 0} applicable ISA standards mapped`, 'chip-green')}
          ${chip(`${s.performed || 0} performed · ${s.simulated || 0} simulated · ${s.considered || 0} considered · ${s.partial || 0} partial · ${s.not_applicable || 0} N/A`, 'chip-blue')}
          ${chip(`IFRS: ${s.ifrs_compliant || 0} compliant · ${s.ifrs_exceptions || 0} primary exception · ${s.ifrs_consequential || 0} consequential (IAS 1.16) · ${s.ifrs_enhancements || 0} enhancement`, 'chip-rose')}
          ${chip(`${s.workpapers_total || 0} working papers`, 'chip-gold')}
          ${chip(`sign-off pending · human partner`, 'chip-rose')}
        </div>
      </div>
      <div class="callout gold methodology-boundary"><strong>Boundary note.</strong> ${esc(m.boundary_note || '')}</div>

      <div class="method-summary">
        <div class="method-stat"><div class="method-stat-label">Standards in methodology map</div><div class="method-stat-value">${s.total || 0}</div><div class="method-stat-sub">ISA and ISQM 1/2 · ${s.mapped || 0} mapped · ${s.unmapped || 0} unmapped</div></div>
        <div class="method-stat"><div class="method-stat-label">Performed (synthetic data)</div><div class="method-stat-value good">${s.performed || 0}</div><div class="method-stat-sub">deterministic procedures executed on synthetic data</div></div>
        <div class="method-stat"><div class="method-stat-label">Simulated</div><div class="method-stat-value warn">${s.simulated || 0}</div><div class="method-stat-sub">synthetic dataset rows standing in for external or human interactions</div></div>
        <div class="method-stat"><div class="method-stat-label">Partial</div><div class="method-stat-value warn">${s.partial || 0}</div><div class="method-stat-sub">ISA 250 · 501 · 510 · 540 · 570 with stated limits</div></div>
        <div class="method-stat"><div class="method-stat-label">Not applicable</div><div class="method-stat-value">${s.not_applicable || 0}</div><div class="method-stat-sub">ISA 402 · 600 · 720 · 800 · 805 · 810</div></div>
        <div class="method-stat"><div class="method-stat-label">Unmapped</div><div class="method-stat-value ${Number(s.unmapped || 0) ? 'bad' : 'good'}">${s.unmapped || 0}</div><div class="method-stat-sub">applicable standards without design or execution</div></div>
      </div>

      <div class="subcard">
        <div class="card-head">
          <div><div class="card-kicker">Audit phases</div><div class="card-title">${s.phases_complete || 0}/${s.phases_total || 0} ISA phases complete</div><div class="card-sub">Acceptance → strategy and planning → risk assessment → fieldwork → reporting → quality review and sign-off → completion.</div></div>
        </div>
        <div class="phase-grid">${phaseCards}</div>
      </div>

      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">ISA map and execution</div><div class="card-title">${s.total || 0} standards · ${s.mapped || 0} mapped · ${s.addressed || 0}/${s.applicable || 0} applicable addressed · ${s.unmapped || 0} unmapped</div><div class="card-sub">Mapping and execution are stated separately: every standard is mapped in the catalogue, and the execution column states honestly whether it was performed on synthetic data, simulated, considered, partial, not performed or not applicable.</div></div>
        </div>
        <div class="table-wrap">
          <table class="data-table method-table">
            <thead><tr><th>Standard</th><th>Title and key requirements</th><th>Status</th><th>How addressed in this engagement</th><th>Working papers</th><th>Honest limitation</th></tr></thead>
            <tbody>${isaRows}</tbody>
          </table>
        </div>
      </div>

      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">IFRS Accounting Standards compliance checklist · ${esc(wpName('WP-22'))}</div><div class="card-title">${ifrsS.compliant || 0} compliant · ${ifrsS.exceptions || 0} primary exception · ${ifrsS.consequential || 0} consequential IAS 1.16 (not a separate primary exception) · ${ifrsS.enhancements || 0} enhancement · ${ifrsS.not_applicable || 0} not applicable · ${ifrsS.not_yet_effective || 0} not yet effective</div><div class="card-sub">The draft financial statements are <strong>not yet in full compliance with IFRS Accounting Standards</strong>. Primary exception standards: ${(ifrsS.exception_standards || []).map((x) => esc(x)).join(', ') || 'none'} (${(ifrsS.exception_refs || []).map((x) => esc(x)).join(', ') || 'none'}). As a consequence, IAS 1.16 fair presentation is not achieved (consequential, not counted as a separate primary exception). This checklist is a working-paper evaluation, not an IFRS compliance certificate.</div></div>
        </div>
        <div class="callout gold" style="margin:10px 0 12px"><strong>IFRS conclusion.</strong> ${esc(ifrsS.conclusion || '')}</div>
        <div class="chip-row" style="margin-bottom:12px">
          ${chip(`${ifrsS.total || 0} standards mapped`, 'chip-blue')}
          ${chip(`${ifrsS.in_scope || 0} in scope`, 'chip-gold')}
          ${chip(`${ifrsS.exceptions || 0} primary exception standard(s)`, 'chip-rose')}
          ${chip(`${ifrsS.consequential || 0} consequential IAS 1.16`, 'chip-gold')}
          ${chip(`${ifrsS.enhancements || 0} enhancement`, 'chip-gold')}
          ${chip(`${ifrsS.unmapped || 0} unmapped`, 'chip-blue')}
          ${chip(`draft qualified opinion`, 'chip-rose')}
        </div>
        <div class="table-wrap">
          <table class="data-table method-table">
            <thead><tr><th>IFRS</th><th>Standard and key requirements</th><th>Status</th><th>How addressed in the draft statements</th><th>Exceptions</th><th>Working papers</th><th>Conclusion and limitation</th></tr></thead>
            <tbody>${ifrsRows || '<tr><td colspan="7" class="faint">No IFRS checklist data yet.</td></tr>'}</tbody>
          </table>
        </div>
        <div class="section-label" style="margin-top:14px">Statement-by-statement conclusion</div>
        <div class="table-wrap">
          <table class="data-table method-table">
            <thead><tr><th>Primary statement / note area</th><th>Standards mapped</th><th>Standards</th><th>Exceptions</th><th>Conclusion</th></tr></thead>
            <tbody>${ifrsMapRows || '<tr><td colspan="5" class="faint">No statement mapping yet.</td></tr>'}</tbody>
          </table>
        </div>
        <div class="callout" style="margin-top:12px"><strong>Boundary note.</strong> ${esc(ifrsData.boundary_note || '')}</div>
      </div>

      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">Audit plan matrix · strategy, risk and sampling</div><div class="card-title">${plan.length} risks · ${s.plan_covered || 0} covered · ${s.plan_deficiencies || 0} with control deficiencies and further procedures · ${s.plan_gaps || 0} gaps</div><div class="card-sub">Each assessed risk is traced to response controls, planned response, working papers, evidence and the resulting conclusion.</div></div>
        </div>
        <div class="table-wrap">
          <table class="data-table method-table">
            <thead><tr><th>Risk</th><th>Risk of material misstatement</th><th>Controls</th><th>Planned response</th><th>Working papers</th><th>Evidence / findings</th><th>Conclusion</th></tr></thead>
            <tbody>${planRows || '<tr><td colspan="7" class="faint">No risk data yet.</td></tr>'}</tbody>
          </table>
        </div>
      </div>

      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">Completeness, evaluation and review</div><div class="card-title">${doneCount}/${totalCount} completion items complete · ${completion.open_review_point_count || 0} review points open for the partner</div><div class="card-sub">${esc(completion.signoff_statement || '')}</div></div>
        </div>
        <div class="completion-grid">${completionItems}</div>
        ${openPoints ? `<div class="section-label" style="margin-top:14px">Open review points escalated to the engagement partner</div><div class="reviewer-mini-list">${openPoints}</div>` : ''}
      </div>

      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">Sign-off register</div><div class="card-title">Preparer and reviewer recorded for all ${register.length} working papers</div><div class="card-sub">Roles are recorded by the system; the engagement partner's signature line is intentionally left pending and can only be completed by a human outside this demonstration.</div></div>
        </div>
        <div class="table-wrap">
          <table class="data-table method-table">
            <thead><tr><th>Workpaper file</th><th>Prepared by</th><th>Reviewed by</th><th>Review status</th><th>Partner sign-off</th></tr></thead>
            <tbody>${signoffRows || '<tr><td colspan="5" class="faint">No working papers yet.</td></tr>'}</tbody>
          </table>
        </div>
      </div>

      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">Sampling &amp; testing strategy · ${esc(wpName('WP-21'))}</div><div class="card-title">${groups.length} population groups tested</div><div class="card-sub">${esc((m.sampling || {}).principle || '')}</div></div>
        </div>
        <div class="table-wrap">
          <table class="data-table method-table">
            <thead><tr><th>Population</th><th>Selection basis</th><th>Sample</th><th>Findings</th><th>Result</th></tr></thead>
            <tbody>${samplingRows || '<tr><td colspan="5" class="faint">No sampling data yet.</td></tr>'}</tbody>
          </table>
        </div>
      </div>`;
  }

  // ------------------------------------------------------------------ checklists tabs (planning and completion are separate)
  function clStatusPill(status, label) {
    const map = {
      addressed: 'pill-good', partial: 'pill-open', exception: 'pill-high',
      not_performed: 'pill-high', not_applicable: 'pill-info', open_for_partner: 'pill-open',
    };
    return `<span class="pill ${map[status] || 'pill-info'}">${esc(label || status || '—')}</span>`;
  }

  function renderChecklistsTab(cl, section) {
    const isPlanning = section === 'planning';
    if (!cl) return emptyNote(isPlanning ? 'Planning checklists are not available.' : 'Completion checklists are not available.');
    const s = cl.summary || {};
    const packs = cl.packs || [];
    const disc = cl.disclosure_checklist || {};
    const discItems = disc.items || [];
    const discS = disc.summary || {};
    const series = (cl.framework || {}).series || [];
    const fwUnmapped = (cl.framework || {}).unmapped || [];
    const strengths = cl.strengthening || [];
    const en = cl.engagement || {};
    const labels = cl.status_labels || {};
    const order = cl.status_order || [];
    const f = state.clFilter || 'all';
    const fp = state.clPack || 'all';
    const wpList = (state.overview && state.overview.workpapers) || [];
    const wpById = {};
    wpList.forEach((w) => { wpById[w.workpaper_ref] = w; });
    const wpBtn = (ref) => {
      const w = wpById[ref];
      return w
        ? `<button class="isa-tag tag-link" type="button" data-wp="${w.id}" title="${esc(w.title || '')}">${esc(w.display_name || w.title || ref)}</button>`
        : `<span class="isa-tag">${esc(ref)}</span>`;
    };

    const filterBtns = ['all', ...order].map((k) => {
      const count = k === 'all' ? s.items : s[k];
      const active = f === k;
      return `<button class="btn btn-sm ${active ? 'btn-primary' : 'btn-ghost'}" type="button" data-cl-filter="${esc(k)}">${esc(k === 'all' ? 'All statuses' : (labels[k] || k))} (${Number(count || 0)})</button>`;
    }).join('');

    const packBtns = ['all', ...packs.map((p) => p.key)].map((k) => {
      const pk = packs.find((x) => x.key === k);
      const active = fp === k;
      const label = pk ? pk.title : 'All packs';
      return `<button class="btn btn-sm ${active ? 'btn-primary' : 'btn-ghost'}" type="button" data-cl-pack="${esc(k)}">${esc(label)}${pk ? ` (${pk.summary.items})` : ` (${s.items})`}</button>`;
    }).join('');

    const packCards = packs.map((p) => {
      const ps = p.summary || {};
      const worst = ps.exception ? 'exception' : (ps.not_performed ? 'not_performed' : (ps.open_for_partner ? 'open_for_partner' : (ps.partial ? 'partial' : 'addressed')));
      return `
        <div class="gate-card">
          <div class="gate-head"><span class="mono" style="color:var(--gold-2);font-weight:800">${esc(p.phase || '')}</span>${clStatusPill(worst, `${ps.items || 0} items`)}</div>
          <div class="gate-title">${esc(p.title)}</div>
          <div class="faint" style="font-size:10.5px;margin-top:2px">${esc(p.description || '')}</div>
          <div class="chip-row" style="margin-top:7px">
            <span class="chip chip-green">${Number(ps.addressed || 0)} addressed</span>
            <span class="chip chip-gold">${Number(ps.partial || 0)} partial</span>
            <span class="chip chip-rose">${Number(ps.exception || 0)} exception</span>
            <span class="chip chip-rose">${Number(ps.not_performed || 0)} not performed</span>
            <span class="chip chip-blue">${Number(ps.not_applicable || 0)} N/A</span>
            <span class="chip chip-gold">${Number(ps.open_for_partner || 0)} open for partner</span>
          </div>
        </div>`;
    }).join('');

    const packSections = packs.filter((p) => fp === 'all' || p.key === fp).map((p) => {
      const items = (p.items || []).filter((it) => f === 'all' || it.status === f);
      const rows = items.map((it) => `
        <tr>
          <td class="nowrap"><div class="mono" style="color:var(--gold-2);font-weight:700">${esc(it.id)}</div></td>
          <td class="wrap"><div style="color:var(--text);font-weight:650">${esc(it.title)}</div><div class="faint" style="font-size:10.5px;margin-top:2px">${esc(it.guidance || '')}</div></td>
          <td class="wrap">${(it.isa || []).map((x) => `<span class="isa-tag">${esc(x)}</span>`).join(' ') || '<span class="faint">—</span>'}${(it.ifrs || []).length ? `<div style="margin-top:3px">${it.ifrs.map((x) => `<span class="isa-tag">${esc(x)}</span>`).join(' ')}</div>` : ''}</td>
          <td class="wrap">${(it.workpapers || []).map(wpBtn).join(' ') || '<span class="faint">—</span>'}</td>
          <td class="nowrap">${clStatusPill(it.status, it.status_label)}</td>
          <td class="wrap"><div class="wp-conclusion" style="max-width:420px">${esc(it.basis || '')}</div></td>
        </tr>`).join('');
      return `
        <div class="subcard" style="margin-top:16px">
          <div class="card-head">
            <div>
              <div class="card-kicker">${esc(p.phase || '')} · ${esc((p.isa_refs || []).join(' · '))}</div>
              <div class="card-title">${esc(p.title)}</div>
              <div class="card-sub">${esc(p.description || '')}</div>
            </div>
          </div>
          <div class="table-wrap">
            <table class="data-table method-table">
              <thead><tr><th>ID</th><th>Checklist item and guidance</th><th>ISA / IFRS references</th><th>Working papers</th><th>Status</th><th>Basis / result</th></tr></thead>
              <tbody>${rows || '<tr><td colspan="6" class="faint">No checklist items match this filter.</td></tr>'}</tbody>
            </table>
          </div>
        </div>`;
    }).join('');

    const strengthBlock = `
      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">Platform strengthening · ${strengths.length} deterministic safeguards</div><div class="card-title">Where this platform goes beyond a static working-paper pack</div><div class="card-sub">Concrete, traceable safeguards that reduce the failure modes of form-based audit files: manual re-keying, broken cross-references, unverifiable evidence, blank forms that imply completion and macros or embedded credentials.</div></div>
        </div>
        <div class="table-wrap">
          <table class="data-table method-table">
            <thead><tr><th>ID</th><th>Safeguard</th><th>How it strengthens the file</th><th>Evidence</th></tr></thead>
            <tbody>${strengths.map((st) => `
              <tr>
                <td class="nowrap"><div class="mono" style="color:var(--gold-2);font-weight:700">${esc(st.id)}</div></td>
                <td class="wrap"><div style="color:var(--text);font-weight:650">${esc(st.title)}</div></td>
                <td class="wrap"><div class="wp-conclusion" style="max-width:520px">${esc(st.detail)}</div></td>
                <td class="wrap"><span class="isa-tag">${esc(st.evidence)}</span></td>
              </tr>`).join('') || '<tr><td colspan="4" class="faint">No data.</td></tr>'}</tbody>
          </table>
        </div>
      </div>`;

    const head = isPlanning ? `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Methodology · Planning · ${esc(en.framework || 'IFRS Accounting Standards')} · ISA / ISQM</div>
          <h2>Planning checklists</h2>
          <p>${esc(cl.subtitle || '')} Four neutral planning packs, the five-series workpaper framework and the deterministic safeguards that strengthen the file. Planning is kept as its own first-class model — it is not bundled with completion.</p>
        </div>
        <div class="intro-badge">
          ${chip(`${s.packs || 0} planning packs · ${s.items || 0} checklist items`, 'chip-blue')}
          ${chip(`${s.addressed || 0} addressed (synthetic) · ${s.partial || 0} partial`, 'chip-green')}
          ${chip(`${s.exception || 0} exception · ${s.not_performed || 0} not performed · ${s.open_for_partner || 0} open for partner`, 'chip-rose')}
          ${chip(`${s.workpapers_mapped || 0}/${(cl.framework || {}).total_workpapers || 0} workpapers mapped to ${s.series || 0} series`, 'chip-gold')}
          ${chip('sign-off pending · human partner', 'chip-rose')}
        </div>
      </div>
      <div class="callout gold methodology-boundary"><strong>Boundary note.</strong> ${esc(cl.boundary_note || '')}</div>
      <div class="callout" style="margin-top:10px"><strong>Separate from completion.</strong> ${esc(cl.scope_note || '')}</div>
      <div class="method-summary">
        <div class="method-stat"><div class="method-stat-label">Planning checklist items</div><div class="method-stat-value">${s.items || 0}</div><div class="method-stat-sub">${s.packs || 0} planning packs · gaps open ${s.gaps_open || 0}</div></div>
        <div class="method-stat"><div class="method-stat-label">Addressed (synthetic)</div><div class="method-stat-value good">${s.addressed || 0}</div><div class="method-stat-sub">evidenced and traceable in the file</div></div>
        <div class="method-stat"><div class="method-stat-label">Partial — limitation noted</div><div class="method-stat-value warn">${s.partial || 0}</div><div class="method-stat-sub">stated limits, manual follow-up required</div></div>
        <div class="method-stat"><div class="method-stat-label">Exception noted</div><div class="method-stat-value bad">${s.exception || 0}</div><div class="method-stat-sub">synthetic exceptions carried to the file</div></div>
        <div class="method-stat"><div class="method-stat-label">Not performed — gap</div><div class="method-stat-value bad">${s.not_performed || 0}</div><div class="method-stat-sub">manual-only steps surfaced honestly</div></div>
        <div class="method-stat"><div class="method-stat-label">Open for partner</div><div class="method-stat-value warn">${s.open_for_partner || 0}</div><div class="method-stat-sub">human review or EQCR sign-off pending</div></div>
      </div>` : `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Methodology · Completion · ${esc(en.framework || 'IFRS Accounting Standards')} · ISQM / ISA</div>
          <h2>Completion &amp; quality management checklists</h2>
          <p>${esc(cl.subtitle || '')} Three neutral completion packs, the note-by-note IFRS disclosure checklist and the deterministic safeguards that strengthen the file. Completion is kept as its own first-class model — it is not bundled with planning.</p>
        </div>
        <div class="intro-badge">
          ${chip(`${s.packs || 0} completion packs · ${s.items || 0} checklist items`, 'chip-blue')}
          ${chip(`${s.addressed || 0} addressed (synthetic) · ${s.partial || 0} partial`, 'chip-green')}
          ${chip(`${s.exception || 0} exception · ${s.not_performed || 0} not performed · ${s.open_for_partner || 0} open for partner`, 'chip-rose')}
          ${chip(`${s.disclosure_items || 0} disclosure items · ${s.disclosure_exceptions || 0} exception(s)`, 'chip-gold')}
          ${chip('sign-off pending · human partner', 'chip-rose')}
        </div>
      </div>
      <div class="callout gold methodology-boundary"><strong>Boundary note.</strong> ${esc(cl.boundary_note || '')}</div>
      <div class="callout" style="margin-top:10px"><strong>Separate from planning.</strong> ${esc(cl.scope_note || '')}</div>
      <div class="method-summary">
        <div class="method-stat"><div class="method-stat-label">Completion checklist items</div><div class="method-stat-value">${s.items || 0}</div><div class="method-stat-sub">${s.packs || 0} completion packs · gaps open ${s.gaps_open || 0}</div></div>
        <div class="method-stat"><div class="method-stat-label">Addressed (synthetic)</div><div class="method-stat-value good">${s.addressed || 0}</div><div class="method-stat-sub">evidenced and traceable in the file</div></div>
        <div class="method-stat"><div class="method-stat-label">Partial — limitation noted</div><div class="method-stat-value warn">${s.partial || 0}</div><div class="method-stat-sub">stated limits, manual follow-up required</div></div>
        <div class="method-stat"><div class="method-stat-label">Exception noted</div><div class="method-stat-value bad">${s.exception || 0}</div><div class="method-stat-sub">synthetic exceptions carried to the file</div></div>
        <div class="method-stat"><div class="method-stat-label">Not performed — gap</div><div class="method-stat-value bad">${s.not_performed || 0}</div><div class="method-stat-sub">manual-only steps surfaced honestly</div></div>
        <div class="method-stat"><div class="method-stat-label">Open for partner</div><div class="method-stat-value warn">${s.open_for_partner || 0}</div><div class="method-stat-sub">human review or EQCR sign-off pending</div></div>
      </div>`;

    const sampling = isPlanning ? (cl.sampling_tools || null) : null;
    const mus = sampling ? (sampling.mus || {}) : null;
    const rsel = sampling ? (sampling.random_selection || {}) : null;
    const musRows = mus ? [
      ...(mus.certainty_stratum || []).map((it) => ({ ...it, stratum_label: '100% stratum' })),
      ...(mus.sampled_stratum || []).map((it) => ({ ...it, stratum_label: 'Sampled stratum' })),
    ] : [];
    const samplingBlock = sampling && mus ? `
      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div>
            <div class="card-kicker">ISA 530-based MUS & system-seeded random selection · persisted per engagement</div>
            <div class="card-title">MUS sampling: ${mus.population_count || 0} manual journals · USD ${Number(mus.population_book_value || 0).toLocaleString()} · sample size ${mus.sample_size_requested || 0} · system seed ${mus.seed || ''}</div>
            <div class="card-sub">${esc((sampling.methodology || {}).title || '')} — ${esc((sampling.methodology || {}).population || '')} Interval USD ${Number(mus.interval || 0).toLocaleString()} · first monetary unit USD ${Number(mus.first_monetary_unit || 0).toLocaleString()} · ${mus.certainty_count || 0} certainty item(s) at 100% + ${mus.sampled_count || 0} sampled item(s) = ${mus.selected_count || 0} selected (${mus.coverage_pct || 0}% value coverage). Selection only — not an audit opinion.</div>
          </div>
        </div>
        <div class="chip-row" style="margin-bottom:10px">
          ${chip(`Requested ${mus.sample_size_requested || 0}`, 'chip-blue')}
          ${chip(`Interval USD ${Number(mus.interval || 0).toLocaleString()}`, 'chip-gold')}
          ${chip(`${mus.certainty_count || 0} certainty · ${mus.sampled_count || 0} sampled · ${mus.selected_count || 0} total`, 'chip-green')}
          ${chip(`${mus.coverage_pct || 0}% value coverage`, 'chip-blue')}
          ${rsel ? chip(`Random selection: ${rsel.selected_count || 0} of ${rsel.population_count || 0} (seed ${rsel.seed || ''})`, 'chip-gold') : ''}
        </div>
        ${sampling.attribute_sampling ? `<div class="chip-row" style="margin-bottom:10px"><span class="chip chip-blue">Attribute sampling plans (binomial)</span>${(sampling.attribute_sampling.plans || []).map((p) => `<span class="chip chip-gold">${Math.round((p.confidence || 0) * 100)}% confidence · TDR ${Math.round((p.tolerable_deviation || 0) * 100)}% · expected ${p.expected_deviations} → n=${p.sample_size}</span>`).join('')}</div>` : ''}
        <div class="table-wrap">
          <table class="data-table method-table">
            <thead><tr><th>Stratum</th><th>Item</th><th>Reference / description</th><th>Posted by</th><th class="num">Amount (USD)</th><th>Selection basis</th></tr></thead>
            <tbody>${musRows.map((it) => `
              <tr>
                <td class="nowrap"><span class="pill ${it.stratum === '100%' ? 'pill-high' : 'pill-info'}">${esc(it.stratum_label)}</span></td>
                <td class="nowrap mono" style="font-weight:700;color:var(--gold-2)">${esc(it.id || '')}</td>
                <td class="wrap"><div style="color:var(--text);font-weight:600">${esc(it.reference || '')}</div><div class="faint" style="font-size:10.5px">${esc(it.description || '')}</div></td>
                <td class="nowrap">${esc(it.posted_by || '—')}</td>
                <td class="num mono">${Number(it.amount || 0).toLocaleString()}</td>
                <td class="wrap"><div class="faint" style="font-size:10.5px">${esc(it.selection || '')}${it.cumulative_monetary_units ? ` · cumulative ${Number(it.cumulative_monetary_units).toLocaleString()} vs target ${Number(it.target_at_selection).toLocaleString()}` : ''}</div></td>
              </tr>`).join('') || '<tr><td colspan="6" class="faint">No MUS selection data.</td></tr>'}</tbody>
          </table>
        </div>
        <div class="section-label" style="margin-top:12px">Methodology — how the two-stratum MUS runs</div>
        <ol style="margin:6px 0 0 18px;padding:0;color:var(--text);font-size:11.5px;line-height:1.55">${((sampling.methodology || {}).steps || []).map((st) => `<li style="margin-bottom:4px">${esc(st)}</li>`).join('')}</ol>
        ${rsel ? `<div class="section-label" style="margin-top:12px">Reproducible random selection (seed ${rsel.seed || ''}, ${rsel.selected_count || 0} items)</div><div style="margin-top:6px">${(rsel.selected || []).map((it) => `<span class="isa-tag">${esc(it.id || '')} · USD ${Number(it.amount || 0).toLocaleString()}</span>`).join(' ')}</div>` : ''}
        <div class="callout" style="margin-top:10px"><strong>Boundary.</strong> ${esc(sampling.boundary_note || '')}</div>
      </div>` : '';

    const planningExtras = isPlanning ? `
      ${samplingBlock}
      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">Workpaper functional framework · ${s.workpapers_mapped || 0} mapped · ${(fwUnmapped || []).length} unmapped</div><div class="card-title">${series.length} functional series covering all working papers</div><div class="card-sub">A neutral functional taxonomy — planning, evidence and completion; funding, equity and financing; investing and operating assets; revenue and receivables; expenditure, payables and related parties. Click a working paper to open it.</div></div>
        </div>
        ${series.map((ser) => `
          <div class="subcard" style="margin-top:12px">
            <div class="card-head">
              <div><div class="card-kicker">Series · ${esc(ser.key)}</div><div class="card-title">${esc(ser.title)}</div><div class="card-sub">${esc(ser.description)}</div></div>
              <span class="pill pill-info">${Number(ser.count || 0)} working papers</span>
            </div>
            <div style="margin-top:8px">${(ser.workpapers || []).map((w) => wpBtn(w.ref)).join(' ')}</div>
          </div>`).join('') || emptyNote('No workpaper framework data yet.')}
      </div>` : `
      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">IFRS disclosure checklist · ${esc(wpName('WP-22'))}</div><div class="card-title">${discItems.length} note-by-note disclosure checks · ${Number(discS.addressed || 0)} addressed · ${Number(discS.partial || 0)} partial · ${Number(discS.exception || 0)} exception · ${Number(discS.not_applicable || 0)} not applicable</div><div class="card-sub">Linked to the IFRS compliance evaluation and the notes in the draft financial statements. Disclosure-only gaps do not change profit; measurement exceptions (such as the trade receivable ECL allowance) do.</div></div>
        </div>
        <div class="table-wrap">
          <table class="data-table method-table">
            <thead><tr><th>ID</th><th>Area and disclosure requirement</th><th>Note</th><th>IFRS</th><th>Status</th><th>Basis / result</th></tr></thead>
            <tbody>${discItems.map((it) => `
              <tr>
                <td class="nowrap"><div class="mono" style="color:var(--gold-2);font-weight:700">${esc(it.id)}</div></td>
                <td class="wrap"><div style="color:var(--text);font-weight:650">${esc(it.area)}</div><div class="faint" style="font-size:10.5px;margin-top:2px">${esc(it.requirement)}</div></td>
                <td class="nowrap">${esc(it.note || '—')}</td>
                <td class="nowrap"><span class="isa-tag">${esc(it.ifrs || '')}</span></td>
                <td class="nowrap">${clStatusPill(it.status, it.status_label)}</td>
                <td class="wrap"><div class="wp-conclusion" style="max-width:420px">${esc(it.basis || '')}</div></td>
              </tr>`).join('') || '<tr><td colspan="6" class="faint">No disclosure checklist data yet.</td></tr>'}</tbody>
          </table>
        </div>
      </div>`;

    return `
      ${head}
      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">${isPlanning ? 'Four planning packs' : 'Three completion packs'} · ${esc(en.client_name || '')} · year end ${esc(en.year_end || '')}</div><div class="card-title">${isPlanning ? 'Planning coverage at a glance' : 'Completion coverage at a glance'}</div><div class="card-sub">${isPlanning ? 'Acceptance and independence → entity understanding and risk → materiality, strategy and sampling → walkthroughs, tests of controls and evidence.' : 'Completion, review and reporting → engagement quality review → ISQM 1 quality management.'}</div></div>
        </div>
        <div class="gate-grid">${packCards}</div>
      </div>

      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">${isPlanning ? 'Planning checklist register' : 'Completion checklist register'} · ${s.items} items</div><div class="card-title">${isPlanning ? 'Planning checklist items with status and basis' : 'Completion checklist items with status and basis'}</div><div class="card-sub">Every item shows its ISA / IFRS references, linked working papers, deterministic status and the reason for that status.</div></div>
        </div>
        <div class="chip-row" style="margin-bottom:8px">${filterBtns}</div>
        <div class="chip-row" style="margin-bottom:10px">${packBtns}</div>
        ${packSections || emptyNote('No checklist packs match this filter.')}
      </div>

      ${planningExtras}
      ${strengthBlock}`;
  }

  // ------------------------------------------------------------------ supporting workpapers tab
  function swStatusPill(status) {
    const s = String(status || '');
    const cls = s.startsWith('Addressed') ? 'pill-good' : s.startsWith('Exception') ? 'pill-high' : 'pill-open';
    return `<span class="pill ${cls}">${esc(s || '—')}</span>`;
  }

  function renderSupportingWorkpapersTab(sw) {
    if (!sw) return emptyNote('Supporting workpapers are not available.');
    const s = sw.summary || {};
    const wps = sw.workpapers || [];
    const en = sw.engagement || {};
    const fmtCell = (v) => {
      if (typeof v === 'number') return esc(v.toLocaleString());
      return esc(String(v == null ? '' : v));
    };
    const cards = wps.map((w) => {
      const tables = (w.tables || []).map((tb) => `
        <div class="section-label" style="margin-top:10px">${esc(tb.title)}</div>
        <div class="table-wrap">
          <table class="data-table method-table">
            <thead><tr>${(tb.columns || []).map((c) => `<th>${esc(c)}</th>`).join('')}</tr></thead>
            <tbody>${(tb.rows || []).map((r) => `<tr>${r.map((c) => `<td class="wrap">${fmtCell(c)}</td>`).join('')}</tr>`).join('') || `<tr><td colspan="${(tb.columns || []).length}" class="faint">No rows.</td></tr>`}</tbody>
          </table>
        </div>`).join('');
      const linked = (w.linked_workpapers || []).map((r) => `<span class="isa-tag">${esc(wpName(r) || r)}</span>`).join(' ');
      const evItems = w.evidence || [];
      const evBlock = evItems.length ? `
        <div class="section-label" style="margin-top:10px">Evidence chain (${evItems.length} linked record${evItems.length === 1 ? '' : 's'})</div>
        <div class="table-wrap">
          <table class="data-table method-table">
            <thead><tr><th>Evidence ID</th><th>Source document</th><th>Locator</th><th>Excerpt</th><th>SHA-256</th></tr></thead>
            <tbody>${evItems.map((e) => `<tr><td>${e.evidence_id == null ? '—' : esc(String(e.evidence_id))}</td><td class="wrap">${esc(e.filename || '')}</td><td class="wrap">${esc(e.locator || '')}</td><td class="wrap">${esc(e.excerpt || '')}</td><td class="wrap mono">${esc((e.sha256 || '').slice(0, 12))}</td></tr>`).join('')}</tbody>
          </table>
        </div>` : '';
      const signoff = `<div class="faint" style="font-size:10.5px;margin-top:6px">Prepared by: ${esc(w.prepared_by || '—')} · ${esc(w.prepared_at || '')} · Reviewed by: ${esc(w.reviewed_by || '—')}</div>`;
      return `
        <div class="subcard" style="margin-top:16px">
          <div class="card-head">
            <div>
              <div class="card-kicker">${esc(w.phase)} · supporting workpaper</div>
              <div class="card-title">${esc(w.workpaper || w.title)}</div>
              <div class="card-sub">${esc(w.title || '')} — ${esc(w.summary || '')}</div>
            </div>
            ${swStatusPill(w.status)}
          </div>
          ${w.finding ? `<div class="callout gold" style="margin-top:8px"><strong>Finding.</strong> ${esc(w.finding)}</div>` : ''}
          ${tables}
          ${evBlock}
          <div class="callout" style="margin-top:10px"><strong>Conclusion.</strong> ${esc(w.conclusion || '')}</div>
          ${signoff}
          <div class="chip-row" style="margin-top:8px">${linked}</div>
          <div class="faint" style="font-size:10.5px;margin-top:6px">${esc(w.boundary || '')}</div>
        </div>`;
    }).join('');
    return `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Assurance · Supporting workpapers · ${esc(en.framework || 'IFRS Accounting Standards')}</div>
          <h2>Supporting workpapers — planning and completion schedules</h2>
          <p>Auditor-prepared supporting schedules closing specific planning and completion gaps without changing the 43 main workpapers: independence and non-audit declaration, planning discussion and fraud scenarios, IT general controls, accounting estimates register, going-concern forecast, consultation log, file assembly/re-open log, final analytical review, cash flow workings, lease/IBR schedule, related-party checklist, tax reconciliation and compliance (including current tax computation/tax status and deferred tax proof tables), intangible valuation sensitivity, plus materiality update (±20%) and specific materiality consideration tables.</p>
        </div>
        <div class="intro-badge">
          ${chip(`${s.total || 0} supporting workpapers`, 'chip-blue')}
          ${chip(`${s.addressed || 0} addressed (synthetic)`, 'chip-green')}
          ${chip(`${s.partial || 0} partial · ${s.exception || 0} exception`, 'chip-rose')}
          ${chip(`${s.evidence_records || 0} evidence records linked`, 'chip-blue')}
          ${chip('synthetic schedules · never signed', 'chip-gold')}
        </div>
      </div>
      <div class="callout gold methodology-boundary"><strong>Boundary note.</strong> ${esc(sw.boundary_note || '')}</div>
      <div class="method-summary" style="margin-top:14px">
        <div class="method-stat"><div class="method-stat-label">Total schedules</div><div class="method-stat-value">${s.total || 0}</div><div class="method-stat-sub">spanning planning, fieldwork and completion</div></div>
        <div class="method-stat"><div class="method-stat-label">Addressed (synthetic)</div><div class="method-stat-value good">${s.addressed || 0}</div><div class="method-stat-sub">documented, evidence-linked and tied to main workpapers</div></div>
        <div class="method-stat"><div class="method-stat-label">Evidence records</div><div class="method-stat-value">${s.evidence_records || 0}</div><div class="method-stat-sub">source documents, locators, excerpts and SHA-256</div></div>
        <div class="method-stat"><div class="method-stat-label">Partial — limitation</div><div class="method-stat-value warn">${s.partial || 0}</div><div class="method-stat-sub">synthetic evidence gap remains</div></div>
        <div class="method-stat"><div class="method-stat-label">Exception noted</div><div class="method-stat-value bad">${s.exception || 0}</div><div class="method-stat-sub">ITGC / estimates / related party</div></div>
        <div class="method-stat"><div class="method-stat-label">Main workpapers</div><div class="method-stat-value">43</div><div class="method-stat-sub">supporting schedules are separate from the main index</div></div>
        <div class="method-stat"><div class="method-stat-label">Programme procedures</div><div class="method-stat-value">179</div><div class="method-stat-sub">unchanged; supporting work delivers evidence</div></div>
      </div>
      ${cards || emptyNote('No supporting workpapers recorded.')}`;
  }

  // ------------------------------------------------------------------ audit programme tab
  function progOutcomePill(outcome, label) {
    const cls = outcome === 'Passed' ? 'st-good' : outcome === 'Exception' ? 'st-bad' : 'st-warn';
    return `<span class="status-pill ${cls}">${esc(label || outcome || '—')}</span>`;
  }

  function progStagePill(status) {
    const map = {
      completed: ['Completed', 'st-good'],
      completed_with_exceptions: ['Completed with exceptions', 'st-warn'],
      running: ['Running', 'st-warn'],
      failed: ['Failed', 'st-bad'],
      pending: ['Pending', 'st-neutral'],
    };
    const entry = map[status] || [status || 'Pending', 'st-neutral'];
    return `<span class="status-pill ${entry[1]}">${esc(entry[0])}</span>`;
  }

  function progGatePill(status) {
    let cls = 'st-neutral';
    if (status === 'Cleared') cls = 'st-good';
    else if (String(status).startsWith('Cleared with')) cls = 'st-warn';
    else if (String(status).startsWith('Open')) cls = 'st-bad';
    else if (String(status).startsWith('Pending')) cls = 'st-warn';
    else if (String(status).startsWith('Registered')) cls = 'st-info';
    return `<span class="status-pill ${cls}">${esc(status || '—')}</span>`;
  }

  function renderProgrammeTab(p) {
    if (!p) return emptyNote('Audit programme read model is not available.');
    const s = p.summary || {};
    const procs = p.procedures || [];
    const wf = p.workflow || [];
    const gates = p.gates || [];
    const roles = p.roles || [];
    const raci = p.raci || [];
    const assertions = p.assertion_matrix || [];
    const loop = p.review_loop || [];
    const en = p.engagement || {};
    const f = state.progFilters || {};

    const statsHtml = `
      <div class="method-summary prog-summary">
        <div class="method-stat"><div class="method-stat-label">Procedures</div><div class="method-stat-value">${s.procedures_total || 0}</div><div class="method-stat-sub">across ${s.workpapers_with_procedures || 0} of ${s.workpapers || 22} workpapers</div></div>
        <div class="method-stat"><div class="method-stat-label">Passed</div><div class="method-stat-value good">${s.passed || 0}</div><div class="method-stat-sub">no exception noted</div></div>
        <div class="method-stat"><div class="method-stat-label">Exception noted</div><div class="method-stat-value bad">${s.exception_noted || 0}</div><div class="method-stat-sub">procedures raising findings</div></div>
        <div class="method-stat"><div class="method-stat-label">Scope limitation</div><div class="method-stat-value warn">${s.scope_limitations || 0}</div><div class="method-stat-sub">payroll GL (PBC-20 → RV-05)</div></div>
        <div class="method-stat"><div class="method-stat-label">Open for partner</div><div class="method-stat-value warn">${s.open_for_partner || 0}</div><div class="method-stat-sub">review notes and the L4 gate</div></div>
        <div class="method-stat"><div class="method-stat-label">Quality gates</div><div class="method-stat-value">${s.gates_cleared || 0}<small>/${s.gates_total || 0}</small></div><div class="method-stat-sub">${s.gates_attention || 0} open · ${s.gates_pending || 0} pending human partner</div></div>
      </div>`;

    const wfRows = wf.map((w) => `
      <tr>
        <td class="nowrap mono">${esc(String(w.no))}</td>
        <td class="wrap"><div style="color:var(--text);font-weight:650">${esc(w.label)}</div><div class="faint" style="font-size:10.5px">${esc(w.phase || '')}</div></td>
        <td class="wrap"><div>${esc(w.owner || '—')}</div><div class="faint" style="font-size:10.5px">Review: ${esc(w.reviewer || '—')}</div></td>
        <td class="nowrap">${progStagePill(w.status)}</td>
        <td class="nowrap">${w.gate ? `<span class="isa-tag">${esc(w.gate)}</span>` : '<span class="faint">—</span>'}</td>
        <td>${(w.wp || []).length ? w.wp.map((r) => `<span class="isa-tag">${esc(r)}</span>`).join('') : '<span class="faint">Deliverables</span>'}</td>
        <td class="nowrap mono">${Number(w.procedures || 0)}</td>
      </tr>`).join('');

    const gateCards = gates.map((g) => `
      <div class="gate-card">
        <div class="gate-head"><span class="mono" style="color:var(--gold-2);font-weight:800">${esc(g.key)}</span>${progGatePill(g.status)}</div>
        <div class="gate-title">${esc(g.label)}</div>
        <div class="faint" style="font-size:10.5px;margin-top:2px">After ${esc(g.after_stage || '—')} · ${esc(g.owner || '—')}</div>
        <ul class="gate-criteria">${(g.criteria || []).map((c) => `<li>${esc(c)}</li>`).join('')}</ul>
        <div class="gate-evidence">${(g.evidence || []).map((x) => `<span class="isa-tag">${esc(x)}</span>`).join('')}</div>
      </div>`).join('');

    const phaseOpts = ['all', ...new Set(procs.map((x) => x.phase))].map((v) =>
      `<option value="${esc(v)}"${f.phase === v ? ' selected' : ''}>${v === 'all' ? 'All phases' : esc(v)}</option>`).join('');
    const typeOpts = ['all', ...(s.types || []).map((t) => t.type)].map((v) =>
      `<option value="${esc(v)}"${f.type === v ? ' selected' : ''}>${v === 'all' ? 'All procedure types' : esc(v)}</option>`).join('');
    const outOpts = ['all', 'Passed', 'Exception', 'Scope limitation', 'Open for partner'].map((v) => {
      const labels = { all: 'All outcomes', Passed: 'Passed', Exception: 'Exception noted', 'Scope limitation': 'Scope limitation', 'Open for partner': 'Open for partner' };
      return `<option value="${esc(v)}"${f.outcome === v ? ' selected' : ''}>${esc(labels[v] || v)}</option>`;
    }).join('');
    const assertOpts = ['all', ...assertions.map((a) => a.assertion)].map((v) =>
      `<option value="${esc(v)}"${f.assertion === v ? ' selected' : ''}>${v === 'all' ? 'All assertions' : esc(v)}</option>`).join('');

    const procRows = procs.map((x) => `
      <tr data-proc-row="1" data-phase="${esc(x.phase)}" data-type="${esc(x.type)}" data-outcome="${esc(x.outcome)}" data-assertion="${esc((x.assertions || []).join('|'))}" data-q="${esc((x.ref + ' ' + x.wp + ' ' + x.title + ' ' + (x.wp_title || '') + ' ' + x.result + ' ' + (x.risks || []).join(' ') + ' ' + (x.assertions || []).join(' ') + ' ' + (x.outcome_label || '')).toLowerCase())}">
        <td class="nowrap"><button class="link-btn mono" type="button" data-proc="${esc(x.ref)}" title="Open procedure detail">${esc(x.display_ref || x.ref)}</button><div class="faint" style="font-size:10px;white-space:normal;max-width:150px">${esc(x.wp_name || '')}</div></td>
        <td class="wrap"><div style="color:var(--text);font-weight:650">${esc(x.title)}</div><div class="faint" style="font-size:10.5px">${esc(x.type)} · ${esc(x.phase || '')}</div>${(x.assertions || []).length ? `<div class="isa-req">${x.assertions.map((a) => esc(a)).join(' · ')}</div>` : ''}</td>
        <td class="wrap"><div class="wp-conclusion" style="max-width:420px">${esc(x.result || '')}</div></td>
        <td class="nowrap">${x.risks && x.risks.length ? x.risks.map((r) => `<span class="isa-tag">${esc(r)}</span>`).join('') : '<span class="faint">—</span>'}</td>
        <td class="nowrap">${progOutcomePill(x.outcome, x.outcome_label)}</td>
      </tr>`).join('');

    const assertionRows = assertions.map((a) => {
      const exc = (a.exception_refs || []).map((r) => `<span class="chip chip-gold">${esc(r)}</span>`).join(' ') || '<span class="faint">—</span>';
      return `
        <tr>
          <td class="wrap"><div style="color:var(--text);font-weight:650">${esc(a.assertion)}</div></td>
          <td class="nowrap mono">${Number(a.procedures || 0)}</td>
          <td class="nowrap mono">${Number(a.risks || 0)}</td>
          <td class="wrap">${exc}</td>
          <td class="nowrap">${progOutcomePill(a.procedures ? (a.exceptions ? 'Exception' : 'Passed') : 'Exception', a.coverage)}</td>
          <td class="wrap">${(a.key_procedures || []).map((r) => `<span class="isa-tag">${esc(r)}</span>`).join('')}</td>
        </tr>`;
    }).join('');

    const raciRows = raci.map((r) => `
      <tr>
        <td class="wrap"><div style="color:var(--text);font-weight:600">${esc(r.activity)}</div></td>
        <td class="nowrap mono">${esc(r.partner)}</td><td class="nowrap mono">${esc(r.manager)}</td><td class="nowrap mono">${esc(r.senior)}</td>
        <td class="nowrap mono">${esc(r.specialist)}</td><td class="nowrap mono">${esc(r.reviewer)}</td><td class="wrap mono" style="font-size:10.3px">${esc(r.system)}</td>
      </tr>`).join('');

    const roleCards = roles.map((r) => `
      <div class="role-card">
        <div class="card-kicker">${esc(r.type || '')}</div>
        <div style="font-weight:700;font-size:12.5px;color:var(--text)">${esc(r.role)}</div>
        <div class="card-sub" style="margin-top:3px">${esc(r.responsibility || '')}</div>
        <div style="margin-top:6px">${(r.scope || []).map((x) => `<span class="isa-tag">${esc(x)}</span>`).join('')}</div>
      </div>`).join('');

    const loopHtml = loop.map((r) => `
      <div class="loop-step"><span class="step-num">${esc(r.step)}</span><div><div style="font-weight:700;font-size:12px;color:var(--text)">${esc(r.stage)}</div><div class="card-sub" style="margin-top:1px">${esc(r.description || '')}</div><div class="faint" style="font-size:10.5px;margin-top:2px">Output: ${esc(r.output || '')}</div></div></div>`).join('');

    return `
      <div class="tab-intro">
        <div>
          <div class="eyebrow">Methodology · Audit programme &amp; workflow</div>
          <h2>Audit programme, workflow &amp; quality gates</h2>
          <p>Every planned and performed procedure with its type, assertion, risk linkage, ISA reference, population, sample, result, evidence and conclusion — plus the eleven-stage workflow, eight quality gates, RACI and the review loop that drives the file to the human partner.</p>
        </div>
        <div class="intro-badge">
          ${chip(`${s.procedures_total || 0} procedures`, 'chip-blue')}
          ${chip(`${s.passed || 0} passed · ${s.exception_noted || 0} exception noted · ${s.scope_limitations || 0} scope limitation`, 'chip-gold')}
          ${chip(`${s.assertions_covered || 0}/${s.assertions_total || 0} assertions covered`, 'chip-green')}
          ${chip(`${s.gates_cleared || 0}/${s.gates_total || 0} gates cleared or with exceptions`, 'chip-rose')}
          ${chip('sign-off pending · human partner', 'chip-rose')}
        </div>
      </div>
      <div class="callout gold methodology-boundary"><strong>Boundary note.</strong> ${esc(p.boundary_note || '')}</div>
      ${statsHtml}

      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">Engagement workflow · ${wf.length} stages</div><div class="card-title">${s.stages_completed || 0}/${s.workflow_stages || 0} stages completed · every stage has an owner and a reviewer</div><div class="card-sub">Stage status comes from the live stage runs. Gates are the quality checkpoints applied before the file moves on; only a human partner can clear the L4 decision gate.</div></div>
        </div>
        <div class="table-wrap">
          <table class="data-table method-table wf-table">
            <thead><tr><th>#</th><th>Stage</th><th>Owner / reviewer</th><th>Status</th><th>Gate</th><th>Workpapers</th><th>Procedures</th></tr></thead>
            <tbody>${wfRows}</tbody>
          </table>
        </div>
      </div>

      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">Quality gates · ${gates.length} checkpoints</div><div class="card-title">${s.gates_cleared || 0} cleared or cleared with exceptions · ${s.gates_attention || 0} open for partner follow-up · ${s.gates_pending || 0} pending the human partner</div><div class="card-sub">A gate is only as good as its criteria. Each gate lists what must be true before the file moves on, who owns it and the evidence that satisfies it.</div></div>
        </div>
        <div class="gate-grid">${gateCards}</div>
      </div>

      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">Audit programme · ${procs.length} procedures</div><div class="card-title">Procedure register by workpaper</div><div class="card-sub">Click a procedure reference to open the full description, population, selection, evidence and conclusion. Filters apply instantly; nothing is hidden from the count.</div></div>
        </div>
        <div class="prog-filters">
          <input id="prog-search" class="input prog-search" type="search" placeholder="Search procedure, workpaper, risk or result…" value="${esc(f.q || '')}" autocomplete="off" aria-label="Search procedures">
          <select class="select prog-select" data-prog-select="phase" aria-label="Filter by phase">${phaseOpts}</select>
          <select class="select prog-select" data-prog-select="type" aria-label="Filter by type">${typeOpts}</select>
          <select class="select prog-select" data-prog-select="outcome" aria-label="Filter by outcome">${outOpts}</select>
          <select class="select prog-select" data-prog-select="assertion" aria-label="Filter by assertion">${assertOpts}</select>
          <button class="btn btn-ghost btn-sm" type="button" data-prog-reset="1">Reset filters</button>
          <span class="prog-count" id="prog-count">${procs.length} of ${procs.length} procedures</span>
        </div>
        <div class="table-wrap">
          <table class="data-table method-table prog-table" id="prog-table">
            <thead><tr><th>Procedure ref</th><th>Procedure</th><th>Result</th><th>Risks</th><th>Outcome</th></tr></thead>
            <tbody>${procRows || '<tr><td colspan="5" class="faint">No audit procedures recorded yet.</td></tr>'}</tbody>
          </table>
        </div>
      </div>

      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">Assertion coverage · ${s.assertions_covered || 0}/${s.assertions_total || 0} assertions covered</div><div class="card-title">Every financial statement assertion is linked to procedures, risks and exceptions</div><div class="card-sub">Coverage is counted from the programme, not assumed. Exceptions remain visible against the assertion they affect.</div></div>
        </div>
        <div class="table-wrap">
          <table class="data-table method-table assert-table">
            <thead><tr><th>Assertion</th><th>Procedures</th><th>Risks</th><th>Exceptions</th><th>Coverage</th><th>Key procedures</th></tr></thead>
            <tbody>${assertionRows}</tbody>
          </table>
        </div>
      </div>

      <div class="subcard" style="margin-top:16px">
        <div class="card-head">
          <div><div class="card-kicker">RACI · ${raci.length} activities</div><div class="card-title">Who does what — and who decides</div><div class="card-sub">R = responsible, A = accountable, C = consulted, I = informed. The engagement partner is accountable for the L4 decision; the system only records it.</div></div>
        </div>
        <div class="table-wrap">
          <table class="data-table method-table raci-table">
            <thead><tr><th>Activity</th><th>Partner (human)</th><th>Audit Manager Agent</th><th>Fieldwork Agent</th><th>Financial Reporting Agent</th><th>Independent Review Agent</th><th>System</th></tr></thead>
            <tbody>${raciRows}</tbody>
          </table>
        </div>
      </div>

      <div class="split even" style="margin-top:16px;align-items:start">
        <div class="subcard">
          <div class="card-head">
            <div><div class="card-kicker">Engagement team · ${roles.length} roles</div><div class="card-title">Roles and responsibilities</div></div>
          </div>
          <div class="role-list">${roleCards}</div>
        </div>
        <div class="subcard">
          <div class="card-head">
            <div><div class="card-kicker">Review loop · ${loop.length} steps</div><div class="card-title">How review notes are raised, cleared and escalated</div></div>
          </div>
          <div class="review-loop">${loopHtml}</div>
          <div class="callout" style="margin-top:10px"><strong>Current state:</strong> ${s.review_notes_passed || 0} review notes passed, ${s.review_notes_open || 0} open for the partner; reviewer checks ${s.review_checks_passed || 0}/${s.review_checks_total || 0} passed. Open notes are never closed automatically.</div>
        </div>
      </div>`;
  }

  function applyProgFilters() {
    const table = $('#prog-table');
    if (!table) return;
    const f = state.progFilters || {};
    const q = String(f.q || '').trim().toLowerCase();
    const rows = [...table.querySelectorAll('tr[data-proc-row]')];
    let shown = 0;
    rows.forEach((tr) => {
      const ok = (f.phase === 'all' || !f.phase || tr.getAttribute('data-phase') === f.phase)
        && (f.type === 'all' || !f.type || tr.getAttribute('data-type') === f.type)
        && (f.outcome === 'all' || !f.outcome || tr.getAttribute('data-outcome') === f.outcome)
        && (f.assertion === 'all' || !f.assertion || (tr.getAttribute('data-assertion') || '').split('|').includes(f.assertion))
        && (!q || (tr.getAttribute('data-q') || '').includes(q));
      tr.style.display = ok ? '' : 'none';
      if (ok) shown += 1;
    });
    const count = $('#prog-count');
    if (count) count.textContent = `${shown} of ${rows.length} procedures`;
  }

  function renderProgrammeDrawer(x) {
    const wp = (state.overview.workpapers || []).find((w) => w.workpaper_ref === x.wp);
    const exChips = (x.evidence || []).filter((e) => /^EX-\d+$/.test(e)).map((r) => `<button class="chip chip-gold" type="button" data-ex="${esc(r)}" style="cursor:pointer">${esc(r)}</button>`).join(' ');
    const otherEv = (x.evidence || []).filter((e) => !/^EX-\d+$/.test(e)).map((e) => `<span class="isa-tag">${esc(e)}</span>`).join(' ');
    return `
      <div class="chip-row" style="margin-top:0">${progOutcomePill(x.outcome, x.outcome_label)} ${chip(x.type || '—', 'chip-blue')} ${chip(x.phase || '—', 'chip-gold')}</div>
      <div class="detail-grid">
        <div class="detail-item"><div class="detail-label">Workpaper file</div><div class="detail-value">${wp ? `<button class="link-btn" style="font-weight:650;text-align:left" type="button" data-wp="${esc(wp.id)}">${esc(x.wp_display || x.wp_title || x.wp)}</button>` : esc(x.wp_display || x.wp_title || x.wp)}<div class="faint" style="font-size:10.5px">${esc(x.wp_title || '')}</div></div></div>
        <div class="detail-item"><div class="detail-label">Procedure reference</div><div class="detail-value mono">${esc(x.display_ref || x.ref)}</div></div>
        <div class="detail-item"><div class="detail-label">ISA references</div><div class="detail-value">${(x.isa || []).map((r) => `<span class="isa-tag">${esc(r)}</span>`).join('') || '—'}</div></div>
        <div class="detail-item"><div class="detail-label">Assertions</div><div class="detail-value">${(x.assertions || []).map((r) => `<span class="isa-tag">${esc(r)}</span>`).join('') || '—'}</div></div>
        <div class="detail-item"><div class="detail-label">Risks addressed</div><div class="detail-value">${(x.risks || []).map((r) => `<span class="isa-tag">${esc(r)}</span>`).join('') || '—'}</div></div>
        <div class="detail-item"><div class="detail-label">Prepared by</div><div class="detail-value">${esc(x.prepared_by || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Reviewed by</div><div class="detail-value">${esc(x.reviewed_by || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Workpaper status</div><div class="detail-value">${esc(x.wp_status || '—')}</div></div>
      </div>
      <div class="drawer-section"><h3>Purpose</h3><div class="drawer-text">${esc(x.purpose || '—')}</div></div>
      <div class="drawer-section"><h3>Population</h3><div class="drawer-text">${esc(x.population || '—')}</div></div>
      <div class="drawer-section"><h3>Selection basis</h3><div class="drawer-text">${esc(x.selection || '—')}</div></div>
      <div class="drawer-section"><h3>Result</h3><div class="callout">${esc(x.result || '—')}</div></div>
      <div class="drawer-section"><h3>Conclusion</h3><div class="callout gold">${esc(x.conclusion || '—')}</div></div>
      ${(x.wp_isa_requirements || []).length ? `<div class="drawer-section"><h3>ISA requirements addressed by this workpaper</h3><ul class="isa-req-list">${x.wp_isa_requirements.map((r) => `<li>${esc(r)}</li>`).join('')}</ul></div>` : ''}
      <div class="drawer-section"><h3>Evidence</h3><div class="chip-row" style="margin-top:0">${exChips}${otherEv || (!exChips ? '<span class="faint">—</span>' : '')}</div></div>`;
  }

  function openProgrammeProcedure(ref) {
    const p = state.cache.programme;
    if (!p) return;
    const item = (p.procedures || []).find((x) => x.ref === ref);
    if (!item) {
      toast(`Procedure ${ref} was not found.`, 'error');
      return;
    }
    openDrawer('Audit procedure · ' + item.ref, item.title, renderProgrammeDrawer(item));
  }

  function openDrawer(eyebrow, title, html) {
    const drawer = $('#drawer');
    const backdrop = $('#drawer-backdrop');
    const eEl = $('#drawer-eyebrow');
    const tEl = $('#drawer-title');
    const bEl = $('#drawer-body');
    if (!drawer || !backdrop || !eEl || !tEl || !bEl) return;
    eEl.textContent = agentify(jeText(eyebrow || ''));
    tEl.textContent = agentify(jeText(title || ''));
    bEl.innerHTML = html || '';
    localizeWpRefs(bEl);
    bEl.scrollTop = 0;
    backdrop.classList.remove('hidden');
    drawer.classList.remove('hidden');
    drawer.setAttribute('aria-hidden', 'false');
    document.body.classList.add('drawer-open');
  }

  function closeDrawer() {
    const drawer = $('#drawer');
    const backdrop = $('#drawer-backdrop');
    if (!drawer || !backdrop) return;
    drawer.classList.add('hidden');
    drawer.classList.remove('drawer-wide');
    backdrop.classList.add('hidden');
    drawer.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('drawer-open');
  }

  function loadingDrawer(text) {
    return `<div class="loading-block"><span class="spinner"></span> ${esc(text)}</div>`;
  }

  async function openWorkpaper(id) {
    if (!state.overview || !id) return;
    openDrawer('Workpaper', 'Loading workpaper…', loadingDrawer('Fetching procedures and conclusions…'));
    const eid = state.currentId;
    try {
      let wp = state.cache.workpapers[id];
      if (!wp) {
        wp = await api('GET', `/api/engagements/${eid}/workpapers/${id}`);
        if (state.currentId === eid) state.cache.workpapers[id] = wp;
      }
      if (state.currentId !== eid) return;
      renderWorkpaperDrawer(wp);
    } catch (err) {
      openDrawer('Workpaper', 'Unable to load workpaper', emptyNote(esc(err.message || 'Unknown error')));
    }
  }

  function moneySigned(value) {
    const n = Number(value || 0);
    if (!n) return '$0';
    return `${n > 0 ? '+' : '-'}${money(Math.abs(n))}`;
  }

  function pctSigned(value) {
    if (value === null || value === undefined) return '—';
    const n = Number(value);
    return `${n > 0 ? '+' : ''}${(n * 100).toFixed(1)}%`;
  }

  // FSLI workpapers: 1 lead schedule, 2 analytical review, 3 disclosure & presentation, 4 detailed work performed.
  function fsliLeadTable(f) {
    const adjChip = (a) => {
      const exRef = JE_LABEL_REV[a.ref];
      const sideLabel = a.side === 'Cr' ? 'Credit' : 'Debit';
      const tip = `${a.ref} ${sideLabel} ${money(a.amount)}${a.memo ? ' — ' + a.memo : ''}`;
      const inner = `<span class="je-ref">${esc(a.ref)}</span> <span class="mono">${esc(money(a.amount))}</span>`;
      return exRef
        ? `<button type="button" class="je-chip" data-ex="${esc(exRef)}" title="${esc(tip)}">${inner}</button>`
        : `<span class="je-chip" title="${esc(tip)}">${inner}</span>`;
    };
    const sideCell = (list, total) => {
      if (!list.length) return '<span class="faint">—</span>';
      const chips = list.map(adjChip).join('');
      const tot = list.length > 1 ? `<div class="je-total">Total ${esc(money(total))}</div>` : '';
      return chips + tot;
    };
    const rows = (f.lead || []).map((r) => {
      const adjList = r.adjustments || [];
      const debits = adjList.filter((a) => a.side === 'Dr');
      const credits = adjList.filter((a) => a.side === 'Cr');
      const priorCell = (r.prior === null || r.prior === undefined)
        ? `<span class="faint" title="${esc(r.prior_note || 'Prior year not presented')}">—</span>`
        : esc(money(r.prior));
      const varCell = (r.variance === null || r.variance === undefined) ? '—' : esc(moneySigned(r.variance));
      const pctCell = (r.variance_pct === null || r.variance_pct === undefined) ? '—' : esc(pctSigned(r.variance_pct));
      const balTip = r.balance === 'Cr' ? 'Normal balance: Credit (audited = unaudited + credit − debit)' : 'Normal balance: Debit (audited = unaudited + debit − credit)';
      return `<tr>
        <td class="wrap"><div class="lead-item">${esc(r.item)} <span class="bal-tag" title="${esc(balTip)}">${esc(r.balance)}</span></div>${r.caption && r.caption !== r.item ? `<div class="faint" style="font-size:10.5px;margin-top:2px">${esc(r.caption)}</div>` : ''}</td>
        <td class="num mono">${esc(money(r.unaudited))}</td>
        <td class="wrap adj-cell">${sideCell(debits, r.debit_total)}</td>
        <td class="wrap adj-cell">${sideCell(credits, r.credit_total)}</td>
        <td class="num mono" style="font-weight:700;color:var(--text)">${esc(money(r.audited))}</td>
        <td class="num mono">${priorCell}</td>
        <td class="num mono">${varCell}</td>
        <td class="num mono">${pctCell}</td>
      </tr>`;
    }).join('');
    return `<div class="table-wrap"><table class="data-table fsli-table lead-table">
      <thead>
        <tr>
          <th rowspan="2" class="vbottom">Line item</th>
          <th rowspan="2" class="num vbottom">Unaudited</th>
          <th colspan="2" class="group-head">Audit adjustments</th>
          <th rowspan="2" class="num vbottom">Audited</th>
          <th rowspan="2" class="num vbottom">Prior year</th>
          <th colspan="2" class="group-head">Variance</th>
        </tr>
        <tr>
          <th class="num">Debit</th>
          <th class="num">Credit</th>
          <th class="num">USD</th>
          <th class="num">%</th>
        </tr>
      </thead>
      <tbody>${rows}</tbody>
    </table></div>`;
  }

  // Analytical review essay: long-form narrative paragraphs (balance being X, movement and why).
  function fsliNarratives(f) {
    const paras = f.narratives || [];
    if (!paras.length) return '';
    const html = paras.map((p) => `
      <div class="fsli-para">
        <div class="fsli-para-head">${esc(p.heading || '')}</div>
        <p>${esc(p.text || '')}</p>
      </div>`).join('');
    return `<div class="fsli-essay">${html}</div>`;
  }

  function fsliAnalyticsTable(f) {
    const rows = (f.analytics || []).map((a) => `<tr>
      <td class="wrap" style="font-weight:600;color:var(--text)">${esc(a.test)}</td>
      <td class="wrap">${esc(a.expectation)}</td>
      <td class="wrap">${esc(a.actual)}</td>
      <td class="wrap">${esc(a.variance)}</td>
      <td class="wrap">${esc(a.threshold)}</td>
      <td class="wrap">${esc(a.conclusion)}</td>
    </tr>`).join('');
    return `<div class="table-wrap"><table class="data-table fsli-table">
      <thead><tr><th>Analytical procedure</th><th>Expectation</th><th>Actual (audited)</th><th>Variance</th><th>Threshold</th><th>Conclusion</th></tr></thead>
      <tbody>${rows}</tbody>
    </table></div>`;
  }

  function fsliDisclosureTable(f) {
    const rows = (f.disclosure || []).map((d) => {
      const st = String(d.status || '');
      const cls = /^Passed/.test(st) ? 'pill-good' : /^Partial/.test(st) ? 'pill-medium' : /^Exception/.test(st) ? 'pill-high' : 'pill-info';
      return `<tr>
        <td class="wrap">${esc(d.requirement)}</td>
        <td class="wrap"><span class="pill ${cls}" style="white-space:normal">${esc(st)}</span></td>
      </tr>`;
    }).join('');
    return `<div class="table-wrap"><table class="data-table fsli-table">
      <thead><tr><th>IFRS disclosure / presentation requirement</th><th>Status</th></tr></thead>
      <tbody>${rows}</tbody>
    </table></div>`;
  }

  function renderWorkpaperDrawer(wp) {
    const procs = wp.procedures || [];
    const f = wp.fsli || null;
    const refs = (wp.exception_refs || []).map((r) => `<button class="chip chip-gold" type="button" data-ex="${esc(r)}" style="cursor:pointer">${esc(r)}</button>`).join(' ');
    const procStatus = (p) => {
      const label = p.status || p.state || 'Unclassified';
      const cls = /^Passed/.test(label) ? 'pass' : /^Partial/.test(label) ? 'part' : 'fail';
      const text = label === 'Passed' ? '✓ Passed' : label === 'Exception' ? '! Exception' : label === 'Partial' ? '◐ Partial' : '! ' + label;
      return `<span class="proc-status ${cls}">${esc(text)}</span>`;
    };
    const rows = procs.map((p, i) => `
      <tr>
        <td class="nowrap mono" style="color:var(--muted)">${i + 1}</td>
        <td class="wrap"><div style="font-weight:600;color:var(--text)">${esc(p.name)}</div>${(p.phase || p.assertion) ? `<div class="isa-req" style="margin-top:3px">${p.phase ? `<span class="isa-tag">${esc(p.phase)}</span> ` : ''}${p.assertion ? esc(p.assertion) : ''}</div>` : ''}</td>
        <td class="wrap">${esc(p.result || '')}</td>
        <td class="wrap">${(p.evidence || []).length ? (p.evidence || []).map((e) => `<span class="isa-tag ev-tag">${esc(e)}</span>`).join(' ') : '<span class="faint">—</span>'}</td>
        <td class="nowrap">${procStatus(p)}</td>
      </tr>`).join('');
    const chips = `<div class="chip-row" style="margin-top:0">${wpStatusPill(wp.status)} ${chip(`${procs.length} procedures`, 'chip-blue')} ${chip(`${wp.evidence_count || 0} evidence records`, 'chip-gold')} ${refs}</div>`;
    const detailGrid = `
      <div class="detail-grid">
        <div class="detail-item"><div class="detail-label">Phase</div><div class="detail-value">${esc(wp.phase_label || wp.cycle || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">ISA references</div><div class="detail-value">${(wp.isa_refs || []).length ? wp.isa_refs.map((r) => `<span class="isa-tag">${esc(r)}</span>`).join('') : '—'}</div></div>
        ${(wp.ifrs_refs || []).length ? `<div class="detail-item" style="grid-column:1/-1"><div class="detail-label">IFRS references</div><div class="detail-value">${wp.ifrs_refs.map((r) => `<span class="isa-tag">${esc(r)}</span>`).join('')}</div></div>` : ''}
        <div class="detail-item"><div class="detail-label">Confidence</div><div class="detail-value">${Math.round(Number(wp.confidence || 0) * 100)}%</div></div>
        <div class="detail-item"><div class="detail-label">Review status</div><div class="detail-value">${esc(wp.review_status || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Prepared by</div><div class="detail-value">${esc(wp.prepared_by || '—')}${wp.prepared_at ? `<div class="faint" style="font-size:10.5px">${esc(fmtTs(wp.prepared_at))}</div>` : ''}</div></div>
        <div class="detail-item"><div class="detail-label">Reviewed by</div><div class="detail-value">${esc(wp.reviewed_by || '—')}${wp.reviewed_at ? `<div class="faint" style="font-size:10.5px">${esc(fmtTs(wp.reviewed_at))}</div>` : ''}</div></div>
        <div class="detail-item" style="grid-column:1/-1"><div class="detail-label">Partner sign-off</div><div class="detail-value">${esc(wp.partner_signoff || 'Pending — L4 human partner gate')}</div></div>
        <div class="detail-item" style="grid-column:1/-1"><div class="detail-label">Assertions</div><div class="detail-value">${esc(wp.assertions || '—')}</div></div>
        ${(wp.isa_requirements || []).length ? `<div class="detail-item" style="grid-column:1/-1"><div class="detail-label">ISA compliance — requirements addressed (${esc(wp.isa_compliance || 'Compliant')})</div><div class="detail-value"><ul class="isa-req-list">${wp.isa_requirements.map((r) => `<li>${esc(r)}</li>`).join('')}</ul></div></div>` : ''}
        ${(wp.cross_refs || []).length ? `<div class="detail-item" style="grid-column:1/-1"><div class="detail-label">Cross-references</div><div class="detail-value">${wp.cross_refs.map((r) => `<span class="isa-tag">${esc(wpName(r))}</span>`).join('')}</div></div>` : ''}
      </div>`;
    const objective = `<div class="drawer-section"><h3>Objective</h3><div class="drawer-text">${esc(wp.objective || '—')}</div></div>`;
    const conclusion = `<div class="drawer-section"><h3>Conclusion</h3><div class="callout gold">${esc(wp.conclusion || '—')}</div></div>`;
    const reviewerNote = wp.reviewer_note ? `<div class="drawer-section"><h3>Reviewer note</h3><div class="callout">${esc(wp.reviewer_note)}</div></div>` : '';
    const procSection = (title) => `
      <div class="drawer-section">
        <h3>${esc(title)}</h3>
        ${procs.length ? `
          <div class="table-wrap">
            <table class="data-table procedure-table detail-table">
              <thead><tr><th>Step</th><th>Procedure performed</th><th>Work performed and result</th><th>Evidence</th><th>Outcome</th></tr></thead>
              <tbody>${rows}</tbody>
            </table>
          </div>` : emptyNote('No procedures recorded for this workpaper.')}
      </div>`;
    const footer = `<div class="card-sub" style="margin-top:14px">Created ${esc(fmtTs(wp.created_at))}</div>`;
    const drawer = $('#drawer');
    if (f) {
      const intro = `<div class="callout fsli-intro" style="margin-top:12px">
        <div><strong><span class="fsli-type">${esc(f.statement_type || '')}</span> FSLI — ${esc(f.fsli)}</strong></div>
        <div class="faint" style="font-size:11px;margin-top:3px">${esc(f.statement || '')}</div>
        <div class="fsli-flow">1 Lead schedule → 2 Analytical review → 3 Disclosure and presentation → 4 Detailed work performed</div>
        <div class="fsli-rule">Audit adjustments are split into <strong>Debit</strong> and <strong>Credit</strong>. Debit-balance lines (Dr): Audited = Unaudited + Debit − Credit. Credit-balance lines (Cr): Audited = Unaudited + Credit − Debit.</div>
      </div>`;
      const lead = `<div class="drawer-section"><h3>1 · Lead schedule</h3>${fsliLeadTable(f)}<div class="fsli-basis"><strong>Basis:</strong> ${esc(f.basis || '')}</div></div>`;
      const analytics = `<div class="drawer-section"><h3>2 · Analytical review</h3>${fsliNarratives(f)}<div class="fsli-subhead">Analytical procedures summary</div>${fsliAnalyticsTable(f)}</div>`;
      const disclosure = `<div class="drawer-section"><h3>3 · Disclosure and presentation</h3>${fsliDisclosureTable(f)}</div>`;
      const html = `${chips}${intro}${lead}${analytics}${disclosure}${procSection('4 · Detailed work performed')}${conclusion}${objective}${reviewerNote}${detailGrid}${footer}`;
      openDrawer('Workpaper file', wp.display_name || wp.title || 'Workpaper', html);
      if (drawer) drawer.classList.add('drawer-wide');
    } else {
      const html = `${chips}${objective}${conclusion}${reviewerNote}${procSection('Procedures executed')}${detailGrid}${footer}`;
      openDrawer('Workpaper file', wp.display_name || wp.title || 'Workpaper', html);
      if (drawer) drawer.classList.remove('drawer-wide');
    }
  }

  function openException(ref) {
    const ex = (state.overview && state.overview.exceptions || []).find((e) => e.exception_ref === ref);
    if (!ex) {
      toast(`Exception ${ref} was not found.`, 'error');
      return;
    }
    const impact = ex.fs_impact || {};
    const liabUnder = -Number(impact.liabilities || 0);
    const ev = ex.evidence;
    const linkedWp = (state.overview.workpapers || []).find((w) => w.workpaper_ref === ex.workpaper_ref);
    const evidenceHtml = ev ? `
      <div class="evidence-box">
        <div class="evidence-file">
          <span class="file-badge ${fileClass(ev.filename)}">${esc(fileExt(ev.filename).toUpperCase())}</span>
          <span class="name">${esc(ev.filename)}</span>
          <span class="chip chip-green">EVD-${esc(ev.id)}</span>
        </div>
        <div class="evidence-locator">${esc(ev.locator || '')}</div>
        <div class="section-label">Excerpt</div>
        <div class="evidence-excerpt">${esc(ev.excerpt || '')}</div>
        <div class="section-label">Reliability</div>
        <div class="card-sub" style="font-size:11.5px;color:var(--text-2)">${esc(ev.reliability || '—')} · captured ${esc(fmtTs(ev.created_at))}</div>
        <div class="section-label">Document hash</div>
        <div class="hash-block">SHA-256 ${esc(ev.sha256 || '—')}</div>
      </div>` : emptyNote('No evidence record is linked to this exception.');
    const html = `
      <div class="chip-row" style="margin-top:0">${severityPill(ex.severity)} ${matClassPill(ex.materiality_class)} ${chip(ex.status || 'Open', 'chip-gold')} ${chip(ex.cycle || '', 'chip-blue')} ${chip(ex.assertion || '', 'chip-blue')}</div>
      <div class="detail-grid">
        <div class="detail-item"><div class="detail-label">Amount</div><div class="detail-value mono">${esc(money(ex.amount))}</div></div>
        <div class="detail-item"><div class="detail-label">Account</div><div class="detail-value">${esc(ex.account || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Workpaper file</div><div class="detail-value">${esc(wpName(ex.workpaper_ref) || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Detected by</div><div class="detail-value">${esc(ex.detected_by || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Exception type</div><div class="detail-value mono">${esc(ex.exception_type || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Created</div><div class="detail-value">${esc(fmtTs(ex.created_at))}</div></div>
      </div>
      <div class="drawer-section"><h3>Description</h3><div class="drawer-text">${esc(ex.description || '—')}</div></div>
      <div class="drawer-section"><h3>Proposed adjustment</h3><div class="callout gold">${esc(ex.proposed_adjustment || '—')}</div></div>
      <div class="drawer-section"><h3>Financial statement impact</h3>
        <div class="detail-grid" style="margin-top:8px">
          <div class="detail-item"><div class="detail-label">Profit overstatement</div><div class="detail-value mono">${esc(money(impact.profit || 0))}</div></div>
          <div class="detail-item"><div class="detail-label">Asset overstatement</div><div class="detail-value mono">${esc(money(impact.assets || 0))}</div></div>
          <div class="detail-item"><div class="detail-label">Liabilities understated</div><div class="detail-value mono">${esc(money(liabUnder))}</div></div>
          <div class="detail-item"><div class="detail-label">Disclosure impact</div><div class="detail-value" style="font-size:11.5px">${esc(impact.disclosure || 'None')}</div></div>
        </div>
      </div>
      <div class="drawer-section"><h3>Linked evidence</h3>${evidenceHtml}</div>
      <div class="drawer-section" style="display:flex;gap:8px;flex-wrap:wrap">
        ${linkedWp ? `<button class="btn btn-ghost btn-sm" type="button" data-wp="${esc(linkedWp.id)}">Open the workpaper file →</button>` : ''}
        <button class="btn btn-ghost btn-sm" type="button" data-tab="trail">Open audit trail →</button>
      </div>`;
    openDrawer(`Exception · ${ex.exception_ref}`, ex.title || 'Exception', html);
  }

  // Wait: exception drawer workpaper id isn't the ref. We'll handle links by ref separately below if needed.

  async function openPbcRequest(ref) {
    if (!ref) return;
    openDrawer('PBC desk', `PBC request ${ref}`, loadingDrawer('Fetching request, reconciliation and message thread…'));
    try {
      const data = await ensureCache('pbc', '/pbc');
      const r = (data && data.requests || []).find((x) => x.pbc_ref === ref);
      if (!r) {
        openDrawer('PBC desk', `PBC request ${ref}`, emptyNote('This PBC request could not be found in the current engagement.'));
        return;
      }
      renderPbcDrawer(r);
    } catch (err) {
      openDrawer('PBC desk', `PBC request ${ref}`, emptyNote(esc(err.message || 'Unknown error')));
    }
  }

  function renderPbcDrawer(r) {
    const ok = Boolean(r.tb_agreed);
    const wp11 = (state.overview && state.overview.workpapers || []).find((w) => w.workpaper_ref === 'WP-11');
    const cols = r.schedule_columns || [];
    const scheduleRows = r.schedule_rows || [];
    const schedHead = cols.map((c) => `<th>${esc(c)}</th>`).join('');
    const schedBody = scheduleRows.map((row) => `<tr>${row.map((cell) => `<td>${schedCell(cell)}</td>`).join('')}</tr>`).join('');
    const schedHtml = scheduleRows.length ? `
      <div class="table-wrap drawer-sched">
        <table class="data-table">
          <thead><tr>${schedHead}</tr></thead>
          <tbody>${schedBody}</tbody>
        </table>
      </div>` : emptyNote('No schedule rows were returned for this request.');
    const msgs = (r.messages || []).map((m) => `
      <div class="msg-item">
        <div class="msg-head">
          <span class="msg-route">${esc(m.from_agent)} <span class="faint">→</span> ${esc(m.to_agent)}</span>
          <span class="pill pill-info">${esc(m.message_type || '')}</span>
          <span class="faint mono" style="font-size:10px;margin-left:auto">${esc(fmtTs(m.ts))}</span>
        </div>
        <div class="msg-body">${esc(m.body || '')}</div>
      </div>`).join('');
    const risks = (r.risk_refs || []).map((x) => `<span class="risk-tag">${esc(x)}</span>`).join('');
    const ev = {
      id: r.evidence_id, filename: r.source_file, locator: r.evidence_locator, excerpt: r.evidence_excerpt,
      sha256: r.document_sha256, reliability: 'Source extract matched by row locator; document hash recorded at intake',
    };
    const scopeLimit = !ok && !r.exception_ref && Boolean(r.follow_up_ref);
    const unitLabel = r.unit && r.unit !== 'USD' ? r.unit : 'USD';
    const html = `
      <div class="chip-row" style="margin-top:0">
        ${approvalPill(r.status)}
        ${chip(`${r.priority || '—'} priority`, r.priority === 'High' ? 'chip-rose' : r.priority === 'Medium' ? 'chip-gold' : 'chip-blue')}
        ${chip(r.category || '—', 'chip-blue')}
        ${ok ? '<span class="pill pill-good">Agreed to TB / GL</span>' : scopeLimit ? '<span class="pill pill-high">Scope limitation</span>' : '<span class="pill pill-high">Difference explained</span>'}
        ${r.exception_ref ? `<button class="chip chip-gold" type="button" data-ex="${esc(r.exception_ref)}" style="cursor:pointer">${esc(r.exception_ref)}</button>` : ''}
        ${scopeLimit ? `<button class="chip chip-gold" type="button" data-tab="pack" style="cursor:pointer" title="Carried to the Independent Reviewer challenge and the payroll workpaper">→ ${esc(r.follow_up_ref)} · Independent Reviewer</button>` : ''}
      </div>
      <div class="detail-grid">
        <div class="detail-item"><div class="detail-label">PBC ref</div><div class="detail-value mono">${esc(r.pbc_ref)}</div></div>
        <div class="detail-item"><div class="detail-label">Procedure</div><div class="detail-value">${esc(r.procedure_ref || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Risk refs</div><div class="detail-value"><div class="risk-inline">${risks || '—'}</div></div></div>
        <div class="detail-item"><div class="detail-label">Source file</div><div class="detail-value mono" style="font-size:11px">${esc(r.source_file || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Source rows</div><div class="detail-value">${esc(r.source_rows || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Evidence record</div><div class="detail-value">${r.evidence_id ? `EVD-${esc(r.evidence_id)}` : '—'}</div></div>
      </div>
      <div class="drawer-section"><h3>Request</h3><div class="drawer-text">${esc(r.description || '—')}</div></div>
      <div class="drawer-section">
        <h3>Client and audit team responsibilities</h3>
        <div class="detail-grid" style="margin-top:8px">
          <div class="detail-item"><div class="detail-label">Prepared / responded by</div><div class="detail-value">${esc(r.prepared_by || r.client_agent || '—')}</div></div>
          <div class="detail-item"><div class="detail-label">Reconciled / reviewed by</div><div class="detail-value">${esc(r.reviewed_by || r.auditor_agent || '—')}</div></div>
          <div class="detail-item"><div class="detail-label">Approved by</div><div class="detail-value">${esc(r.approved_by || r.ax_reviewer_agent || '—')}</div></div>
          <div class="detail-item"><div class="detail-label">Requested</div><div class="detail-value">${esc(fmtTs(r.requested_at))}</div></div>
          <div class="detail-item"><div class="detail-label">Responded</div><div class="detail-value">${esc(fmtTs(r.responded_at))}</div></div>
          <div class="detail-item"><div class="detail-label">Reviewed / approved</div><div class="detail-value">${esc(fmtTs(r.reviewed_at))} · ${esc(fmtTs(r.approved_at))}</div></div>
        </div>
      </div>
      <div class="drawer-section">
        <h3>Client schedule — ${esc(r.schedule_name || '')}</h3>
        ${schedHtml}
      </div>
      <div class="drawer-section">
        <h3>Reconciliation to TB / GL</h3>
        <div class="detail-grid" style="margin-top:8px">
          <div class="detail-item"><div class="detail-label">Schedule total${unitLabel !== 'USD' ? ` (${esc(unitLabel)})` : ''}</div><div class="detail-value mono">${esc(qty(r.schedule_total, r.unit))}</div></div>
          <div class="detail-item"><div class="detail-label">TB / GL reference${unitLabel !== 'USD' ? ` (${esc(unitLabel)})` : ''}</div><div class="detail-value">${esc(r.tb_account_name || r.tb_account || '—')}<div class="faint mono" style="font-size:10.5px;font-weight:500">${esc(r.tb_account || '')} · ${esc(qty(r.tb_balance, r.unit))}</div></div></div>
          <div class="detail-item"><div class="detail-label">Difference</div><div class="detail-value mono" style="color:${ok ? 'var(--green)' : 'var(--red)'}">${esc(qty(r.difference, r.unit))}</div></div>
        </div>
        <div class="callout${ok ? '' : ' gold'}" style="margin-top:10px">${esc(r.recon_basis || '—')}</div>
        ${scopeLimit ? `<div class="callout gold" style="margin-top:8px"><strong>Scope limitation — not a quantified misstatement.</strong> This difference is carried to Independent Reviewer challenge <strong>${esc(r.follow_up_ref)}</strong> and the payroll workpaper for partner follow-up; it is not included in the aggregate misstatement schedule.</div>` : ''}
      </div>
      <div class="drawer-section"><h3>Client response notes</h3><div class="drawer-text">${esc(r.response_notes || '—')}</div></div>
      <div class="drawer-section"><h3>Evidence &amp; hash</h3>${evidenceBoxHtml(ev, r.source_file)}</div>
      <div class="drawer-section"><h3>Message thread · ${(r.messages || []).length} messages</h3><div class="msg-thread">${msgs || emptyNote('No messages recorded.')}</div></div>
      <div class="drawer-section" style="display:flex;gap:8px;flex-wrap:wrap">
        ${r.exception_ref ? `<button class="btn btn-ghost btn-sm" type="button" data-ex="${esc(r.exception_ref)}">Open exception ${esc(r.exception_ref)} →</button>` : ''}
        ${scopeLimit ? '<button class="btn btn-ghost btn-sm" type="button" data-tab="pack">Open Partner Review for RV-05 →</button>' : ''}
        ${wp11 ? `<button class="btn btn-ghost btn-sm" type="button" data-wp="${esc(wp11.id)}">Open the PBC workpaper →</button>` : ''}
      </div>`;
    openDrawer(`PBC desk · ${r.category || 'Request'}`, `${r.pbc_ref} · ${r.title || 'PBC request'}`, html);
  }

  async function openControl(ref) {
    if (!ref) return;
    openDrawer('Tests of controls', `Control ${ref}`, loadingDrawer('Fetching control test, deficiency and evidence…'));
    try {
      const data = await ensureCache('controls', '/controls');
      const c = (data && data.controls || []).find((x) => x.control_ref === ref);
      if (!c) {
        openDrawer('Tests of controls', `Control ${ref}`, emptyNote('This control could not be found in the current engagement.'));
        return;
      }
      renderControlDrawer(c);
    } catch (err) {
      openDrawer('Tests of controls', `Control ${ref}`, emptyNote(esc(err.message || 'Unknown error')));
    }
  }

  function renderControlDrawer(c) {
    const ineff = c.conclusion === 'Ineffective';
    const wp12 = (state.overview && state.overview.workpapers || []).find((w) => w.workpaper_ref === 'WP-12');
    const risks = (c.risk_refs || []).map((x) => `<span class="risk-tag">${esc(x)}</span>`).join('');
    const exChips = (c.linked_exception_refs || []).map((r) => `<button class="chip chip-gold" type="button" data-ex="${esc(r)}" style="cursor:pointer">${esc(r)}</button>`).join(' ');
    const linked = (c.linked_exceptions || []).map((ex) => `
      <div class="linked-ex-row">
        <button class="link-btn mono" type="button" data-ex="${esc(ex.exception_ref)}">${esc(ex.exception_ref)}</button>
        <span class="wrap">${esc(ex.title || '')}</span>
        <span class="mono nowrap">${esc(money(ex.amount))}</span>
      </div>`).join('');
    const ev = {
      id: c.evidence_id, filename: c.source_file || c.evidence_dataset, locator: c.evidence_locator,
      excerpt: c.evidence_excerpt, sha256: c.document_sha256, reliability: 'Population row matched from source dataset; document hash recorded at intake',
    };
    const html = `
      <div class="chip-row" style="margin-top:0">
        ${controlPill(c.conclusion)}
        ${chip(c.cycle || '—', 'chip-blue')}
        ${chip(c.control_type || '—', 'chip-blue')}
        ${chip(`${c.timing || '—'} · ${c.frequency || '—'}`, 'chip-blue')}
        ${ineff ? chip('Deficiency noted', 'chip-rose') : chip('No deficiency', 'chip-green')}
      </div>
      <div class="detail-grid">
        <div class="detail-item"><div class="detail-label">Control</div><div class="detail-value mono">${esc(c.control_ref)}</div></div>
        <div class="detail-item"><div class="detail-label">Owner</div><div class="detail-value">${esc(c.owner || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Workpaper file</div><div class="detail-value">${esc(wpName(c.workpaper_ref || 'WP-12'))}</div></div>
        <div class="detail-item"><div class="detail-label">Population</div><div class="detail-value">${esc(c.population || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Sample tested</div><div class="detail-value">${esc(c.tested_count)} / ${esc(c.sample_size)}</div></div>
        <div class="detail-item"><div class="detail-label">Exceptions noted</div><div class="detail-value">${esc(c.exceptions_count)}</div></div>
      </div>
      <div class="drawer-section"><h3>Control description</h3><div class="drawer-text">${esc(c.description || '—')}</div></div>
      <div class="drawer-section"><h3>Risks addressed</h3><div class="risk-inline">${risks || '—'}</div></div>
      <div class="drawer-section"><h3>Test procedure</h3><div class="drawer-text">${esc(c.test_procedure || '—')}</div></div>
      <div class="drawer-section"><h3>Test result</h3><div class="callout${ineff ? '' : ' gold'}">${esc(c.test_result || '—')}</div></div>
      ${ineff ? `
        <div class="drawer-section"><h3>Deficiency</h3><div class="callout" style="border-color:var(--red-border);background:var(--red-bg);color:var(--red)">${esc(c.deficiency || '—')}</div></div>
        <div class="drawer-section"><h3>Further substantive procedure</h3><div class="callout gold">${esc(c.further_procedure || '—')}</div></div>
      ` : ''}
      <div class="drawer-section">
        <h3>Linked exceptions</h3>
        ${linked ? `<div class="linked-ex-list">${linked}</div>` : emptyNote('No exceptions are linked to this control.')}
      </div>
      <div class="drawer-section"><h3>Evidence &amp; hash</h3>${evidenceBoxHtml(ev, c.source_file)}</div>
      <div class="drawer-section" style="display:flex;gap:8px;flex-wrap:wrap">
        ${wp12 ? `<button class="btn btn-ghost btn-sm" type="button" data-wp="${esc(wp12.id)}">Open the controls workpaper →</button>` : ''}
        ${exChips ? `<span class="faint" style="font-size:11px;align-self:center">Linked:</span>${exChips}` : ''}
      </div>`;
    openDrawer(`Tests of controls · ${c.cycle || ''}`, `${c.control_ref} · ${c.name || 'Control'}`, html);
  }

  function openJeEntry(entryNo) {
    const data = state.cache.je;
    const e = data && (data.entries || []).find((x) => x.entry_no === entryNo)
      || data && (data.flagged_entries || []).find((x) => x.entry_no === entryNo);
    if (!e) {
      toast(`Journal ${entryNo} was not found in the manual journal population.`, 'error');
      return;
    }
    const rules = (data.rules || []).filter((r) => (e.rules_hit || []).includes(r.code));
    const ruleItems = rules.length ? rules.map((r) => `
      <div class="je-rule-row">
        <span class="rule-chip">${esc(r.code)}</span>
        <div><strong>${esc(r.name)}</strong><div class="faint" style="font-size:11.5px">${esc(r.description)}</div></div>
      </div>`).join('') : emptyNote('No rule was hit by this manual journal.');
    const wp13 = (state.overview && state.overview.workpapers || []).find((w) => w.workpaper_ref === 'WP-13');
    const html = `
      <div class="chip-row" style="margin-top:0">
        ${riskBandPill(e.risk_band)}
        ${chip(`${e.hit_count || 0} rule hit${e.hit_count === 1 ? '' : 's'}`, (e.hit_count || 0) ? 'chip-gold' : 'chip-green')}
        ${e.linked_exception_ref ? `<button class="chip chip-gold" type="button" data-ex="${esc(e.linked_exception_ref)}" style="cursor:pointer">${esc(e.linked_exception_ref)}</button>` : ''}
        ${e.manual_ref ? chip(e.manual_ref, 'chip-blue') : ''}
      </div>
      <div class="detail-grid">
        <div class="detail-item"><div class="detail-label">Entry</div><div class="detail-value mono">${esc(e.entry_no)}</div></div>
        <div class="detail-item"><div class="detail-label">Reference</div><div class="detail-value mono">${esc(e.reference || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Amount</div><div class="detail-value mono">${esc(money(e.amount))}</div></div>
        <div class="detail-item"><div class="detail-label">Journal date</div><div class="detail-value mono">${esc(e.journal_date || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Posted at</div><div class="detail-value mono">${esc(e.posted_at || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Posted by</div><div class="detail-value">${esc(e.posted_by || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Debit account</div><div class="detail-value mono">${esc(e.debit_account || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Credit account</div><div class="detail-value mono">${esc(e.credit_account || '—')}</div></div>
        <div class="detail-item"><div class="detail-label">Manual ID</div><div class="detail-value mono">${esc(e.manual_ref || '—')}</div></div>
      </div>
      <div class="drawer-section"><h3>Description</h3><div class="drawer-text">${esc(e.description || '—')}</div></div>
      <div class="drawer-section"><h3>Rules hit</h3><div class="je-rule-list">${ruleItems}</div></div>
      ${e.exception ? `<div class="drawer-section"><h3>Linked exception</h3><div class="callout gold"><strong>${esc(e.exception.exception_ref)}</strong> — ${esc(e.exception.title || '')} · ${esc(money(e.exception.amount))} · ${esc(e.exception.materiality_class || '')}</div></div>` : ''}
      <div class="drawer-section"><h3>Evidence &amp; hash</h3>${evidenceBoxHtml(e.evidence, 'gl_entries.csv')}</div>
      <div class="drawer-section" style="display:flex;gap:8px;flex-wrap:wrap">
        ${e.linked_exception_ref ? `<button class="btn btn-ghost btn-sm" type="button" data-ex="${esc(e.linked_exception_ref)}">Open exception ${esc(e.linked_exception_ref)} →</button>` : ''}
        ${wp13 ? `<button class="btn btn-ghost btn-sm" type="button" data-wp="${esc(wp13.id)}">Open the journal entry workpaper →</button>` : ''}
      </div>`;
    openDrawer('Manual journal analytics', `${e.entry_no} · ${e.reference || 'Manual journal'}`, html);
  }

  // ------------------------------------------------------------------ actions
  async function seedEngagement() {
    if (state.seeding) return;
    state.seeding = true;
    renderEmpty();
    updateTopbarControls();
    try {
      const data = await api('POST', '/api/engagements/seed', {});
      state.currentId = data.engagement_id;
      state.activeTab = 'overview';
      invalidateCache();
      resetTabErrors();
      await loadEngagements(data.engagement_id);
      toast('Engagement seeded. Run the audit stages to begin.', 'success');
    } catch (err) {
      toast(`Could not seed engagement: ${err.message}`, 'error', 6000);
    } finally {
      state.seeding = false;
      if (!state.overview) renderEmpty();
      updateTopbarControls();
    }
  }

  async function refreshOverview() {
    if (state.currentId == null) return;
    const ov = await api('GET', `/api/engagements/${state.currentId}/overview`);
    state.overview = ov;
    invalidateCache();
    resetTabErrors();
    renderAll();
  }

  async function runAll() {
    const ov = state.overview;
    if (!ov || state.runningAll || state.runningStage || state.resetting) return;
    const pending = (ov.stages || []).filter((s) => !isDone(s)).sort((a, b) => Number(a.stage_no) - Number(b.stage_no));
    if (!pending.length) {
      toast('All stages are already complete. Open Partner Review to review the draft.', 'info');
      return;
    }
    state.runningAll = true;
    state.activeTab = 'execution';
    closeDrawer();
    invalidateCache();
    resetTabErrors();
    renderAll();
    try {
      for (const s of pending) {
        state.runningStage = s.stage_key;
        const local = (state.overview.stages || []).find((x) => x.stage_key === s.stage_key);
        if (local) local.status = 'running';
        renderStages();
        updateTopbarControls();
        const data = await api('POST', `/api/engagements/${state.currentId}/stages/${s.stage_key}/run`, {});
        state.overview = data.overview;
        invalidateCache();
        state.tabError = null;
        renderAll();
        await sleep(160);
      }
      const stats = (state.overview && state.overview.stats) || {};
      toast(`Fieldwork complete: ${stats.stages_completed || 0}/${stats.stages_total || 11} stages, ${stats.exceptions || 0} misstatements and findings, ${stats.artifacts || 0} deliverables. Awaiting partner decision.`, 'success', 6500);
    } catch (err) {
      toast(`Fieldwork stopped: ${err.message}`, 'error', 7000);
      try { await refreshOverview(); } catch (_) { /* keep last state */ }
    } finally {
      state.runningAll = false;
      state.runningStage = null;
      if (state.overview) renderAll();
      else updateTopbarControls();
    }
  }

  async function runStage(key) {
    if (!state.overview || state.runningAll || state.runningStage || state.resetting) return;
    const stage = (state.overview.stages || []).find((s) => s.stage_key === key);
    if (!stage) return;
    state.runningStage = key;
    stage.status = 'running';
    renderStages();
    updateTopbarControls();
    try {
      const data = await api('POST', `/api/engagements/${state.currentId}/stages/${key}/run`, {});
      state.overview = data.overview;
      invalidateCache();
      resetTabErrors();
      state.runningStage = null;
      renderAll();
      const r = data.result || {};
      toast(`${r.label || key} ${r.already_completed ? 'was already complete' : 'completed'}${Number(r.exceptions_found || 0) > 0 ? ` · ${r.exceptions_found} exception${Number(r.exceptions_found) === 1 ? '' : 's'}` : ''}.`, 'success');
    } catch (err) {
      toast(`Stage failed: ${err.message}`, 'error', 7000);
      state.runningStage = null;
      try { await refreshOverview(); } catch (_) { updateTopbarControls(); }
    } finally {
      state.runningStage = null;
      if (state.overview) renderAll();
    }
  }

  async function resetEngagement() {
    if (!state.overview || state.runningAll || state.runningStage || state.resetting) return;
    const eid = state.currentId;
    const client = (state.overview.engagement || {}).client_name || 'this client';
    if (!window.confirm(`Reset the ${client} engagement?\n\nThis deletes the synthetic engagement record, audit log and generated deliverables, then seeds a fresh deterministic copy.`)) return;
    state.resetting = true;
    updateTopbarControls();
    try {
      const data = await api('POST', `/api/engagements/${eid}/reset`, {});
      state.currentId = data.engagement_id;
      state.activeTab = 'overview';
      state.fsTab = 'sfp';
      invalidateCache();
      resetTabErrors();
      await loadEngagements(data.engagement_id);
      toast('Fresh engagement seeded. Run the audit stages to regenerate working papers and deliverables.', 'success', 6000);
    } catch (err) {
      toast(`Reset failed: ${err.message}`, 'error', 7000);
    } finally {
      state.resetting = false;
      if (state.overview) renderAll();
      else updateTopbarControls();
    }
  }

  async function recordDecision(decision) {
    if (state.deciding || !state.overview) return;
    const decisionLabels = { approved: 'APPROVED', returned: 'RETURNED FOR FOLLOW-UP', rejected: 'REJECTED' };
    const partnerInput = $('#partner-name');
    const commentInput = $('#partner-comment');
    const partnerName = ((partnerInput && partnerInput.value) || '').trim() || 'Malwin T\'ng Ming Wei';
    const comment = ((commentInput && commentInput.value) || '').trim();
    const msg = `Record partner decision: ${decisionLabels[decision] || decision.toUpperCase()}?\n\nPartner: ${partnerName}\n\nThis writes to the append-only audit log. Synthetic demonstration only — the system does not sign or issue a real audit report.`;
    if (!window.confirm(msg)) return;
    state.deciding = true;
    $$('.decision-form .btn').forEach((b) => { b.disabled = true; });
    try {
      const data = await api('POST', `/api/engagements/${state.currentId}/partner-decision`, {
        decision, partner_name: partnerName, comment,
      });
      state.overview = data.overview;
      invalidateCache();
      resetTabErrors();
      state.deciding = false;
      renderAll();
      const note = decision === 'approved'
        ? 'Partner decision recorded: approved (synthetic gate). No report is signed or issued.'
        : decision === 'returned'
          ? 'Partner decision recorded: returned for follow-up.'
          : 'Partner decision recorded: rejected.';
      toast(note, decision === 'rejected' ? 'error' : 'success', 6000);
    } catch (err) {
      toast(`Could not record decision: ${err.message}`, 'error', 6500);
    } finally {
      state.deciding = false;
      $$('.decision-form .btn').forEach((b) => { b.disabled = false; });
    }
  }

  // ------------------------------------------------------------------ events
  function bindGlobalEvents() {
    const sel = $('#engagement-select');
    if (sel) {
      sel.addEventListener('change', async (e) => {
        const id = Number(e.target.value);
        if (!id || state.runningAll || state.runningStage || state.resetting) return;
        closeDrawer();
        state.tabError = null;
        await loadOverview(id);
      });
    }
    const runBtn = $('#btn-run');
    if (runBtn) runBtn.addEventListener('click', () => runAll());
    const resetBtn = $('#btn-reset');
    if (resetBtn) resetBtn.addEventListener('click', () => resetEngagement());
    const backdrop = $('#drawer-backdrop');
    if (backdrop) backdrop.addEventListener('click', closeDrawer);

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') closeDrawer();
    });

    document.addEventListener('change', (e) => {
      const sel = e.target && e.target.closest ? e.target.closest('[data-prog-select]') : null;
      if (!sel) return;
      if (!state.progFilters) state.progFilters = { phase: 'all', type: 'all', outcome: 'all', assertion: 'all', q: '' };
      state.progFilters[sel.getAttribute('data-prog-select')] = sel.value;
      applyProgFilters();
    });

    document.addEventListener('input', (e) => {
      if (!e.target || e.target.id !== 'prog-search') return;
      if (!state.progFilters) state.progFilters = { phase: 'all', type: 'all', outcome: 'all', assertion: 'all', q: '' };
      state.progFilters.q = e.target.value || '';
      applyProgFilters();
    });

    document.addEventListener('click', (e) => {
      const clFilter = e.target.closest('[data-cl-filter]');
      if (clFilter) {
        e.preventDefault();
        state.clFilter = clFilter.getAttribute('data-cl-filter') || 'all';
        renderTabContent();
        return;
      }
      const clPack = e.target.closest('[data-cl-pack]');
      if (clPack) {
        e.preventDefault();
        state.clPack = clPack.getAttribute('data-cl-pack') || 'all';
        renderTabContent();
        return;
      }
      const retry = e.target.closest('[data-retry-tab]');
      if (retry) {
        retryActiveTab();
        return;
      }
      const tab = e.target.closest('[data-tab]');
      if (tab) {
        e.preventDefault();
        selectTab(tab.getAttribute('data-tab'));
        return;
      }
      const fsTab = e.target.closest('[data-fs-tab]');
      if (fsTab) {
        e.preventDefault();
        state.fsTab = fsTab.getAttribute('data-fs-tab') || 'sfp';
        renderTabContent();
        return;
      }
      const stage = e.target.closest('[data-stage-run]');
      if (stage) {
        e.preventDefault();
        if (stage.classList.contains('is-runnable')) runStage(stage.getAttribute('data-stage-run'));
        else if (!state.runningAll && !state.runningStage) toast('Complete the previous stage first.', 'info');
        return;
      }
      const wp = e.target.closest('[data-wp]');
      if (wp) {
        e.preventDefault();
        const wpId = Number(wp.getAttribute('data-wp'));
        if (wpId) openWorkpaper(wpId);
        return;
      }
      const ex = e.target.closest('[data-ex]');
      if (ex) {
        e.preventDefault();
        openException(ex.getAttribute('data-ex'));
        return;
      }
      const rvRef = e.target.closest('[data-rv]');
      if (rvRef) {
        e.preventDefault();
        const rid = rvRef.getAttribute('data-rv');
        selectTab('pack');
        window.setTimeout(() => {
          const row = document.getElementById('rv-' + rid);
          ensureCache('pack', '/review-pack').then(() => {
            window.setTimeout(() => {
              const r2 = document.getElementById('rv-' + rid);
              if (r2) { closeDrawer(); r2.scrollIntoView({ block: 'center' }); r2.classList.add('ref-flash'); window.setTimeout(() => r2.classList.remove('ref-flash'), 1800); }
            }, 450);
          }).catch(() => {});
          if (row) { closeDrawer(); row.scrollIntoView({ block: 'center' }); row.classList.add('ref-flash'); }
        }, 60);
        return;
      }
      const riskRef = e.target.closest('[data-risk]');
      if (riskRef) {
        e.preventDefault();
        closeDrawer();
        openCoverageRisk(riskRef.getAttribute('data-risk'));
        return;
      }
      const pbcFilter = e.target.closest('[data-pbc-filter]');
      if (pbcFilter) {
        e.preventDefault();
        state.pbcFilter = pbcFilter.getAttribute('data-pbc-filter') || 'all';
        renderTabContent();
        return;
      }
      const ctrlFilter = e.target.closest('[data-control-filter]');
      if (ctrlFilter) {
        e.preventDefault();
        state.controlFilter = ctrlFilter.getAttribute('data-control-filter') || 'all';
        renderTabContent();
        return;
      }
      const covFilter = e.target.closest('[data-cov-filter]');
      if (covFilter) {
        e.preventDefault();
        state.coverageFilter = covFilter.getAttribute('data-cov-filter') || 'all';
        renderTabContent();
        return;
      }
      const covRow = e.target.closest('[data-cov]');
      if (covRow) {
        e.preventDefault();
        openCoverageRisk(covRow.getAttribute('data-cov'));
        return;
      }
      const pbcRow = e.target.closest('[data-pbc]');
      if (pbcRow) {
        e.preventDefault();
        openPbcRequest(pbcRow.getAttribute('data-pbc'));
        return;
      }
      const ctrlRow = e.target.closest('[data-control]');
      if (ctrlRow) {
        e.preventDefault();
        openControl(ctrlRow.getAttribute('data-control'));
        return;
      }
      const jeRow = e.target.closest('[data-je]');
      if (jeRow) {
        e.preventDefault();
        openJeEntry(jeRow.getAttribute('data-je'));
        return;
      }
      const proc = e.target.closest('[data-proc]');
      if (proc) {
        e.preventDefault();
        openProgrammeProcedure(proc.getAttribute('data-proc'));
        return;
      }
      const progReset = e.target.closest('[data-prog-reset]');
      if (progReset) {
        e.preventDefault();
        state.progFilters = { phase: 'all', type: 'all', outcome: 'all', assertion: 'all', q: '' };
        renderTabContent();
      }
    });
  }

  // ------------------------------------------------------------------ public API
  window.App = {
    closeDrawer,
    seedEngagement,
    runAll,
    recordDecision,
    openWorkpaper,
    openException,
    openPbcRequest,
    openControl,
    openJeEntry,
    openCoverageRisk,
    openProgrammeProcedure,
    resetEngagement,
  };

  boot();
})();
