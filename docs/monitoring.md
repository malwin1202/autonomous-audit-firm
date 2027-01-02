# Post-publication monitoring and evidence

This file covers the **automated monitoring** that runs on GitHub after the repository is public. It is a lead-generation and evidence-preservation setup — not legal advice and not a guarantee that every copy will be found. For the evidence checklist, GitHub DMCA form text and compliance notice template, see [`dmca-evidence-takedown-template.md`](dmca-evidence-takedown-template.md). All repository source files also carry `SPDX-License-Identifier: BUSL-1.1` and `Copyright (c) 2027 Malwin T'ng Ming Wei` headers (v2.8.9), which can be used as additional search markers.

## 1. What is already configured in `.github/`

| Workflow | Schedule | What it does | How you are notified |
|---|---|---|---|
| `impersonation-scan.yml` | Daily 07:00 UTC | Runs `markhinderliter/repo-impersonation-monitor@v0.1.0` to find GitHub repositories impersonating this project (name collisions, copied README with stripped source, fake binary releases). | Opens a report **Issue** in this repository; assigned/visible issues trigger GitHub email notifications. Review before filing anything. |
| `copy-watch.yml` | Weekly Monday 06:00 UTC | Runs `.github/scripts/copy_watch.py`: searches GitHub public code for distinctive project markers; skips the home repo and forks. | Opens one **Issue per candidate repository**, assigned to the repository owner (`@<owner>`), so GitHub notifies you. |
| `license-compliance.yml` | On push/PR + weekly Monday 06:00 UTC | Runs `osslili --deep .` to detect declared and embedded third-party licenses (inbound compliance: e.g. accidentally pasted GPL/AGPL code). | Uploads `osslili-license-report` artifact; check the Actions run. Advisory (`continue-on-error`). |

### One-time GitHub setup

1. Push `public-release` to a **public** repository (see README License section).
2. Repository → **Settings → Actions → General**: allow Actions.
3. Repository → **Settings → Features → Issues**: enabled (the workflows open issues as the alert channel).
4. Watch the repository: **Watch → All Activity** (or at least Issues + Actions) so GitHub emails you about new issues and failed workflow runs. Make sure your GitHub notification email is verified under **Settings → Emails**.
5. If the public repository name is not `autonomous-audit-firm`, change `project-name:` in `.github/workflows/impersonation-scan.yml` to match it.
6. Optional: add known-good mirrors/forks to the `allowlist:` block in `impersonation-scan.yml`.

### Tuning the copy-watch markers

Edit `DEFAULT_MARKERS` in `.github/scripts/copy_watch.py` or set a repository variable `COPY_WATCH_MARKERS` (Settings → Secrets and variables → Actions → Variables; one marker per line, max 10). Use **distinctive phrases** from this project (project name, unusual error strings, unique doc phrases). Avoid common words that create false positives.

### How issue alerts work

GitHub opens the issue as the Actions bot and assigns it to the repository owner. GitHub sends notification email according to the owner's notification settings. If you do not receive emails, check **GitHub → Settings → Notifications → Email notifications** and the repository watch level.

## 2. Google Alerts (manual, 2 minutes)

Google Alerts cannot be created from a repository file; create them at <https://www.google.com/alerts> with **Deliver to: your email**:

- `"Autonomous Audit Firm"`
- `"Northstar Precision Industries Ltd"`
- `"Partner Command Center" "Autonomous Audit Firm"`
- `"NPIL - Revenue 2025"`
- your email `malwin1202@gmail.com`

These catch blog posts, LinkedIn posts, copied README pages, forums and other indexed mentions that GitHub code search does not cover.

## 3. Release evidence (manual checklist)

When publishing a public release/tag, preserve evidence that you can use later:

```powershell
git tag -s v0.1.0 -m "v0.1.0"
git push origin v0.1.0
```

- Prefer **signed tags** (`git tag -s`) and signed commits if you have a GPG/SSH signing key configured.
- Create a `SHA256SUMS.txt` for release archives and attach it to the GitHub Release.
- Attach an SBOM (for example, generated with `osslili` CycloneDX or `pip` dependency list) to the release assets.
- Keep the commit hash, release date, LICENSE, NOTICE and commercial-license contact in the release notes.

## 4. Limits and escalation

- GitHub code search only indexes **public** repositories it has indexed; it does not see private repos, internal deployments, closed SaaS or heavily rewritten/translated copies.
- `impersonation-scan` uses conservative multi-signal scoring; false positives and false negatives are possible.
- **An issue from these workflows is a lead, not proof of copying.** Verify the repository, preserve evidence (URL + commit hash + timestamp + screenshot/archive), check whether the use is permitted by BSL 1.1 (non-production use is allowed; production use requires a commercial license), and only then decide whether to contact the owner or file a takedown/legal request. Never file a false DMCA notice.
- Commercial license / legal questions: `malwin1202@gmail.com`. Not legal advice.
