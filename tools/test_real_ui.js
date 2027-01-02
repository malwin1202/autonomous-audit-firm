// SPDX-License-Identifier: BUSL-1.1
// Copyright (c) 2027 Malwin T'ng Ming Wei
/* Deterministic UI safety test for web/real.js (GOAL M9.1/M9.2):
 * - loads the real script in a mocked DOM, feeds hostile strings through every panel,
 * - asserts every dynamic value is HTML-escaped (no raw <script> / <img onerror>) and no tab throws.
 * Run: node tools/test_real_ui.js
 */
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const X = '<img src=x onerror=alert(1)>';
const Y = '</script><script>alert(1)</script>';

const elements = new Map();
function el(sel) {
  if (!elements.has(sel)) {
    elements.set(sel, { innerHTML: '', textContent: '', value: '', checked: false, disabled: false, style: {}, onclick: null, classList: { toggle() {}, add() {}, remove() {} } });
  }
  return elements.get(sel);
}
const document = { querySelector: (sel) => el(sel), querySelectorAll: () => [] };
const window = globalThis;
window.window = window;
window.document = document;
window.location = { search: '?id=0' };
window.setTimeout = setTimeout;

const code = fs.readFileSync(path.join(__dirname, '..', 'web', 'real.js'), 'utf8');
vm.runInThisContext(code, { filename: 'web/real.js' });
if (!window.RealApp || typeof window.RealApp.renderTab !== 'function') {
  console.error('RealApp not exposed'); process.exit(2);
}

const d = {
  cached: false, cache_status: 'base_hit_workflow_refreshed', base_computed_at: '2025-12-31T00:00:00Z', generated_at: '2025-12-31T00:00:00Z',
  settings_hash: 'a'.repeat(64), workflow_fingerprint: 'b'.repeat(64), result_fingerprint: 'c'.repeat(64), cache_key: 'd'.repeat(64),
  cache: { status: 'hit', note: X }, phase: X, boundary_note: `Boundary ${X}`, warnings: [X], assumptions: [Y],
  engagement: { client_name: X, year_end: '2025-12-31', framework: 'IFRS', currency: 'USD', partner_name: X },
  summary: {
    documents: 1, structured_files: 1, evidence_files: 1, tb_found: true, tb_balanced: true, tb_accounts: 1,
    materiality_available: true, materiality_overall: 100, materiality_benchmark: X, statements_available: true, statements_balanced: true,
    comparative_available: false, workpapers_count: 1, candidates_total: 1, candidates_high: 1, candidates_medium: 0, risks_count: 1,
    data_requests_received: 1, data_requests_total: 1, required_requests_open: 0, review_checks_passed: 1, review_checks_total: 1,
    cash_flow_available: false, management_accounts_available: false, management_accounts_differences: 0, evidence_mapped_groups: 1, material_groups: 1,
    evidence_content_hits: 1, sufficiency_level: 'Limitations noted', sufficiency_open: 1, sufficiency_resolved: 1, sufficiency_top_gap: X,
    sufficiency_significant: 0, sufficiency_moderate: 1, sufficiency_minor: 0, notes_count: 0, ocr_layout_documents: 1, ocr_tables_used: 1,
    llm_fields_enabled: true, llm_fields_assisted_count: 1, llm_fields_fallback_count: 1, document_facts_count: 0, xbrl_available: false,
  },
  settings: { benchmark: 'auto', sample_size: 20, seed: 1, statutory_tax_rate: 20, llm_field_extraction: true, account_overrides: { [X]: 'asset' }, eval: 1 },
  key_figures: { revenue: 100 }, materiality: { available: true, benchmark_label: X, benchmark_amount: 1, rate_pct: 1, overall: 1, performance: 1, trivial: 1, note: Y,
    candidates: [{ label: X, benchmark_amount: 1, rate_pct: 1, overall: 1, selected: true }] },
  tb: { found: true, file: X, rows: 1, total_debit: 1, total_credit: 1, balanced: true, mapping_quality: { available: true, needs_review: [{ code: X, name: X, type_raw: X, class: 'asset', class_source: X, class_confidence: 'High', class_reason: X }], note: X } },
  gl: { found: true, file: X, lines: 1, journal_count: 1, unbalanced: [], manual_journals: 1 },
  tie_out: { available: true, matched: 1, difference_count: 0, difference_total: 0 },
  risks: [{ id: 'R-01', title: X, level: 'Normal', finding: Y, status: 'Open', category: X, response: X, linked_workpapers: [X] }],
  candidates: [{ ref: 'C-01', severity: 'High', title: X, amount: 5, rule: 'SUP', rationale: Y, source_file: X, locator: X,
    disposition: { status: 'Queried', owner: X, response: Y, evidence: X, reviewer_signoff: true, reviewer_name: X } }],
  disposition_summary: { open: 0, queried: 1, replied: 0, cleared: 0, accepted: 0, signed_off: 1, unresolved: 1, note: X },
  statements: {
    available: true, basis: X, all_checks_passed: true,
    pl: { revenue: 100, other_income: 0, cost_of_sales: 0, gross_profit: 100, operating_expenses: 0, depreciation_amortisation: 0, operating_profit: 100, finance_costs: 0, profit_before_tax: 100, tax_expense: 0, profit_for_year: 100, detail: [{ code: X, name: X, class: 'income', amount: 100 }] },
    sfp: { assets: { non_current: [{ caption: X, amount: 1 }], current: [], total_non_current: 1, total_current: 0, total: 1 },
      liabilities: { non_current: [], current: [], total_non_current: 0, total_current: 0, total: 0 },
      equity: { items: [{ caption: X, amount: 1 }], profit_for_year: 0, total: 1 }, total_equity_and_liabilities: 1, balanced: true },
    checks: [{ name: X, passed: true, detail: Y }], comparative: { available: false }, cash_flow: { available: false },
    ppe_rollforward: {}, cost_basis: {},
  },
  management_accounts: { available: false }, supporting_datasets: { datasets: [], compared: 0, differences: 0 },
  confirmations: { available: false }, document_financials: { available: false }, depreciation_recalc: { available: false },
  inventory_nrv: { available: false }, ecl_indication: { available: false }, bank_reconciliation: { available: false }, lease_recalc: { available: false },
  tax_reconciliation: { available: false }, deferred_tax: { available: false }, revenue_cutoff: { available: false }, going_concern: { available: false },
  subsequent_events: { available: false }, subsequent_receipts: { available: false }, ifrs_disclosures: { available: false }, judgements_estimates: { available: false },
  eps: { available: false }, share_based_payments: { available: false }, segments: { available: false }, revenue_disaggregation: { available: false },
  financial_risk: { available: false }, related_party_transactions: { available: false }, contingencies: { available: false }, notes: { available: false },
  consolidation: { available: false }, ratios: { available: false }, analytical_review: { available: false }, adjustments: { available: false },
  going_concern_forecast: { available: true, note: X, level: X, flag_count: 1, flags: [X], inputs: { cash_forecast_next_12m: 1, monthly_burn_forecast: 1, covenant_limit: 1, covenant_actual: 1 } },
  delivery_cutoff: { available: true, note: X, deliveries: 1, tested: 1, matched_exceptions: 1, total_exception_amount: 1, exceptions: [{ journal: X, journal_date: '2025-12-31', invoice: X, delivery_date: '2026-01-02', amount: 1, issue: X }] },
  inventory_nrv_evidence: { available: true, note: X, count: 1, base_write_down: 1, adjusted_write_down: 1, delta: 0, items: [{ item: X, quantity: 1, unit_cost: 1, listing_nrv: 1, evidence_nrv: 1, source: X, base_write_down: 1, adjusted_write_down: 1, delta: 0 }] },
  rou_split: { available: true, note: X, lease_count: 1, lease_liability_pv: 1, rou_asset: 1, recorded_tb_lease_liability: 1, rou_difference_to_tb: 0, year1_interest: 1, year1_payments: 1, year1_principal: 1, weighted_discount_rate_pct: 1, leases: [{ name: X, pv: 1, annual_payment: 1, discount_rate_pct: 1, year1_interest: 1, year1_principal: 1 }] },
  workpapers: [{ ref: 'RWP-01', name: X, type: 'FSLI-style', status: 'Prepared', fs_amount: 100, candidate_refs: ['C-01'], accounts: [X], source_files: X, evidence_files: [X], evidence_content_hits: [{ term: X, file: X, excerpt: Y }], conclusion: X, lead: [{ label: X, amount: 100 }], procedures: [{ name: X, result: Y, status: 'Prepared' }] }],
  je_analytics: { available: false }, sampling: { available: false },
  sampling_evaluation: { available: true, conclusion_level: 'at_or_above_overall', note: X, method: Y, selected_count: 1, recorded_count: 1, known_misstatement: 1, projected_total_misstatement: 1,
    overall_materiality: 100, performance_materiality: 75, trivial: 5, conclusion: X, basic_precision_factor: 3, basic_precision: 3, upper_limit: 4, upper_limit_level: 'below_overall', confidence_level: X, upper_limit_note: X,
    items: [{ id: X, amount: 100, stratum: X, misstatement: 1, note: Y, recorded: true, projected_misstatement: 1 }] },
  misstatement_summary: { available: false },
  proposed_journals: { available: true, count: 1, total_debit: 1, total_credit: 1, balanced: true, profit_impact: -1, note: X,
    entries: [{ ref: 'PA-01', title: X, rule: 'SUP', candidate_ref: 'C-01', amount: 1, balanced: true, narrative: Y, lines: [{ account: X, class: 'expense', debit: 1, credit: 0 }, { account: X, class: 'liability', debit: 0, credit: 1 }] }] },
  proposed_adjustments_posted: { available: true, note: X, journals_count: 1, profit_unadjusted: 100, profit_adjusted: 99, profit_impact: -1, assets_unadjusted: 100, assets_adjusted: 100, liabilities_unadjusted: 0, liabilities_adjusted: 1, equity_unadjusted: 100, equity_adjusted: 99, balanced: true },
  data_requests: [{ ref: 'PBC-R01', item: X, priority: 'Required', status: 'Received', matched_files: [X], why: Y }],
  input_requirements: { available: true, note: X, counts: { auto_derived: 1, explicit: 1, partial: 1, missing: 1, by_design: 1 },
    items: [{ key: X, area: Y, status: 'missing', value: { pd_pct: 4, note: X }, source: Y, detail: X, needed: Y, impact: X },
            { key: 'statutory_tax_rate', area: X, status: 'auto_derived', value: 24, source: Y, detail: X, needed: '', impact: '' }],
    missing_items: [{ key: X, area: Y, needed: X, impact: Y }], manual_judgement_steps: [X, Y] },
  sufficiency: { available: true, level: 'Limitations noted', note: X, isa705_hint: Y, required_received: 1, required_total: 1, recommended_received: 0, recommended_total: 1,
    significant: 0, moderate: 1, minor: 0, open_count: 1, resolved_count: 1, ranking_basis: X, dynamics_note: Y,
    top_gap: { rank: 1, severity: 'Moderate', area: X, finding: Y, importance: 211 },
    limitations: [{ rank: 1, importance: 211, severity: 'Moderate', area: X, finding: Y, implication: X }],
    resolved: [{ area: X, detail: Y, datasets: [X], importance: 111 }], open_required: [], open_recommended: [] },
  review: { draft_status: X, summary_lines: [X], passed: 1, total: 1, checks: [{ name: X, passed: true, detail: Y }], next_steps: [X] },
  documents: [{ filename: X, ext: '.pdf', role: 'evidence', status: 'Text extracted', dataset: 'bank_statement', mapped_groups: [X], mapping_basis: X, content_hits: [{ group: X, term: Y }],
    rows: 1, size_bytes: 1, sha256: 'e'.repeat(64), detail: X, ocr: true, ocr_engine: 'tesseract', layout_recovery: true, ocr_tables_count: 1, multi_column_pages: [1],
    ocr_layout_pages: [{ page: 1, words: 10, column_count: 2, table_count: 1, columns: [{ index: 1, line_count: 3, text_preview: X }] }],
    ocr_tables: [{ name: X, headers: [X, Y], rows: [[X, Y]] }],
    llm_fields: { method: 'regex_fallback', field_sources: { invoice_number: 'local_llm', amount: 'regex' }, fallback_reason: X },
    llm_suggestion: { document_type: X, summary: Y } }],
  document_facts: { fact_count: 0, documents: [] },
  ocr_layout_documents: 1, llm_field_extraction: { enabled: true, boundary: X, documents: [{ file: X, method: 'local_llm_partial', assistive: true, fallback_used: true, fallback_reason: Y, llm_error: X,
    fields: { invoice_number: X, invoice_date: '2025-12-18', amount: 1050, currency: 'USD', customer: Y }, field_sources: { invoice_number: 'local_llm', invoice_date: 'local_llm', amount: 'regex' } }] },
};

const results = {};
let failed = 0;
function check(name, html) {
  const rawImg = /<img\s+src=x/i.test(html);
  const rawScript = /<script>alert\(1\)<\/script>/i.test(html);
  const ok = !rawImg && !rawScript;
  if (!ok) failed += 1;
  results[name] = { ok, length: html.length, rawImg, rawScript };
  if (!ok) console.error('UNESCAPED in', name, rawImg, rawScript);
}

window.RealApp.state.id = 1;
window.RealApp.state.eng = { client_name: X };
window.RealApp.state.data = d;
for (const tab of ['overview', 'statements', 'workpapers', 'risk', 'journals', 'requests', 'review', 'files']) {
  try {
    const html = window.RealApp.renderTab(tab);
    check(tab, html);
    if (!/&lt;img src=x/i.test(html) && tab !== 'review' && tab !== 'statements') console.error('marker missing in', tab);
  } catch (err) {
    failed += 1;
    console.error('renderTab', tab, 'threw:', err && err.stack ? err.stack.split('\n').slice(0, 3).join(' | ') : err);
  }
}
try {
  window.RealApp.state.id = 1; window.RealApp.state.eng = { client_name: X }; window.RealApp.state.data = d; window.RealApp.state.tab = 'files';
  window.RealApp.renderShell();
  const shellHtml = el('#real-view').innerHTML + el('#tab-content').innerHTML;
  check('shell', shellHtml);
  if (!/base_hit_workflow_refreshed/.test(shellHtml)) { failed += 1; console.error('cache status missing in shell'); }
} catch (err) {
  failed += 1;
  console.error('renderShell threw:', err && err.stack ? err.stack.split('\n').slice(0, 3).join(' | ') : err);
}
console.log(JSON.stringify({ ok: failed === 0, results }, null, 1));
process.exit(failed === 0 ? 0 : 1);
