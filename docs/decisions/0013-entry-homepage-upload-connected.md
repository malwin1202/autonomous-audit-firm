# ADR 0013 — Entry homepage and upload wizard connected to the live system

- Date: 2026-12-29
- Status: Accepted
- Related: ADR 0005 (entry design and real-client-data boundary), `app/entry.py`, `app/server.py`, `web/home.html`, `web/home.css`, `web/home.js`, `web/index.html`

## Context

The partner noted that the previously designed entry homepage and upload wizard (`docs/design/entry-homepage-upload.md`, static preview) were designed but **not connected** to the running system: `http://127.0.0.1:8765/` still opened directly into the Partner Command Center for the synthetic engagement and there was no way to register a client or upload files from the app.

## Decision

Implement the connected entry layer (design M1–M4):

- **Routing**: `GET /` and `/home` serve the new entry homepage (`web/home.html`); `GET /workspace` (and `/workspace?id=<id>`) serves the existing Partner Command Center (`web/index.html`). The Command Center sidebar has a `← All engagements` link back to `/`.
- **Homepage**: `GET /api/home` aggregates synthetic engagements from `engagements` (with workpaper / artifact / stage counts and `Open → /workspace?id=<id>`), uploaded real-data engagements from `entry_engagements`, local drafts, and the template pack link. The page shows the DEMO banner, client cards grouped by client name with `[DEMO]` / `[REAL]` tags, search/filter, drafts (Continue / Discard), `+ New engagement`, `Load demo engagement`, `Data request templates (.zip)`, and a `Local · Confidential` privacy drawer.
- **4-step wizard** (`web/home.js`):
  1. **Client & acceptance** — required client name, year end, framework, currency, human partner (default `Malwin T'ng Ming Wei`), three mandatory acceptance/independence confirmations; creates a local draft (`POST /api/entry/drafts`).
  2. **Upload client data** — drag/drop or browse; raw-body upload to `POST /api/entry/drafts/{id}/files` with base64 filename header; CSV/TSV/XLSX parsed as structured data (headers, rows, dataset auto-detection, TB debit/credit check), PDF/DOCX/PPTX/TXT/MD registered as evidence with local text extraction where available, ZIP safely unpacked into individual uploads; macros/executables, unsafe ZIP paths and legacy formats rejected/unsupported; SHA-256 content addressing (`data/uploads/drafts/<draft_id>/<sha256>`); duplicate content skipped; files can be removed.
  3. **Map & validate** — `POST /api/entry/drafts/{id}/validate`: trial balance debit/credit (or signed balance) must balance, empty tables block, no structured data blocks unless **Lightweight mode — evidence only** is explicitly checked; missing GL / evidence-only documents are warnings. Blocking issues prevent Continue.
  4. **Review & start** — summary + three confirmations → `POST /api/entry/drafts/{id}/commit` creates a registered real-data entry engagement (`entry_engagements`), copies the content-addressed files to `data/uploads/entry_<id>/`, and shows the uploaded file register (client, period, partner, files, SHA-256, validation). No synthetic audit pipeline is run on uploaded real data, and the UI says so explicitly ("Analytics not yet available for uploaded data").
- **Storage**: new local tables `entry_drafts`, `entry_uploads`, `entry_engagements` (created lazily with `CREATE TABLE IF NOT EXISTS`); files live under `data/uploads/` (not committed to Git). `GET /api/entry/engagements/{id}` returns the register; `DELETE` supports removing uploads/drafts; `GET /api/entry/templates/pbc-pack` returns a ZIP of PBC CSV templates.
- **Boundary**: real uploaded data stays local to this computer; no cloud, no external AI, no OCR, no telemetry. The synthetic Northstar #10 engagement and Command Center are unchanged except for the back-link and updated meta description.

## Consequences

- "上传 client data" is now a real, connected workflow at `/` before entering the Command Center; the demo path (`Load demo engagement`) still opens `/workspace?id=10`.
- Tests: `test_01` checks `/` (home) and `/workspace` (Command Center); new `HttpApiTests.test_07_home_and_upload_wizard_connected` covers home summary, draft creation, balanced/unbalanced TB validation, evidence text extraction, macro rejection, ZIP traversal rejection, duplicate skip, commit, local file storage, lightweight mode, and delete.
- This completes the M1–M4 entry layer; M5 (adapting the synthetic numeric pipeline to arbitrary uploaded client data) remains out of scope and is disclosed in the UI and README.

## Addendum (review follow-up)

- **Committed-file integrity**: `update_draft`, `delete_upload` and `delete_draft` now raise `EntryConflict` (HTTP **409**) when the draft is committed or the upload belongs to a committed engagement. The intake file register under `data/uploads/entry_<id>/` cannot be emptied through the draft API. The homepage does not list committed drafts, and the register is read-only.
- **Single copy on commit**: `commit_draft` copies the content-addressed files to `data/uploads/entry_<id>/`, repoints `entry_uploads.stored_rel`, then removes the `data/uploads/drafts/<draft_id>/` working copy so the same content is not stored twice.
- **Partner required server-side**: `commit_draft` now rejects an empty `partner_name` (HTTP 400) with no silent fallback to `Malwin T'ng Ming Wei`; `client_name` is also re-validated at commit.
- **Known boundary**: the three Step 4 confirmations are collected in the browser (`confirm: true` is sent to commit); they are not individually re-validated server-side. Step 1 acceptance flags are stored in `entry_drafts.acceptance_json` for the file record.
- **No invented user statement**: the wizard no longer writes `prior_year_available: true` (it was never asked); the `acceptance` payload contains only the three Step 1 confirmations.
- Tests: `HttpApiTests.test_07_home_and_upload_wizard_connected` asserts 409 on committing-draft delete/patch, draft-copy cleanup, and 400 when partner name is missing; total 35 tests at v0.6.0 (38 tests at v0.7.0, see ADR 0014).
