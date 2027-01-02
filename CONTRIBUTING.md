# Contributing to Autonomous Audit Firm

Thanks for your interest. Please open an issue before sending a large pull request so the scope and licensing can be confirmed first.

## Development checks

Before opening a pull request, run the checks that are available in your environment:

```powershell
python -m unittest discover -s tests -t .
node --check web/app.js
node --check web/real.js
node tools/test_real_ui.js
```

Keep real client data, credentials, API keys, `.env` files, local databases and uploaded documents out of commits and issues. Use synthetic data only.

## License of contributions (CLA summary)

The project is source-available under **Business Source License 1.1 (BSL 1.1)** (which converts to **AGPL-3.0-or-later** on its Change Date) and is also available under a separate **commercial license** from the copyright owner. To keep this dual licensing / relicensing structure possible, contributions are accepted only under the following terms. By submitting a pull request, patch, issue attachment intended as a contribution, or other material, you represent and agree that:

1. you are the original author of the contribution or otherwise have the right to submit it, and it does not knowingly infringe third-party rights;
2. you grant the copyright owner a perpetual, worldwide, non-exclusive, royalty-free, irrevocable license to use, reproduce, modify, prepare derivative works of, distribute, publicly perform/display, sublicense and **relicense** your contribution under BSL 1.1, AGPL-3.0-or-later (the Change License) and separate commercial license terms;
3. to the extent permitted by applicable law, you waive any moral rights in the contribution that would prevent the above uses;
4. you will identify any third-party code or content in the contribution, including its license and attribution.

If you do not agree to these terms, please do not submit a contribution. The owner may ask you to sign a more formal Contributor License Agreement (CLA) before merging. This summary is provided for clarity and is not legal advice; the project owner should have a lawyer review the CLA before relying on it for commercial licensing.

## Security and data

Do not open a public issue containing vulnerabilities, client data or personal data; report those privately to the maintainer instead. Never include real audit evidence or personal information in test fixtures, screenshots or example packs.
