# ADR 0087 — v1.9.0：IFRS 15 合同资产 / 合同负债 / 递延收入分类

- `_LIAB_WORDS` 增加 `contract liability / contract liabilities / deferred revenue / unearned revenue / provision for`；名称分支资产关键词增加 `contract asset / contract assets`。空类型列的 `Contract liabilities / Contract liability / Deferred revenue / Unearned revenue` → liability，`Contract assets / Contract asset` → asset（High）。
- `test_20_contract_assets_liabilities_classification`（测试 51 → 52）；版本 1.9.0 / `AAF/1.9`；`ENGINE_VERSION` 51 → 52。
- 边界：只修分类口径；未新增 IFRS 15 合同负债附注/剩余履约义务模型；按 ISA 合理保证口径，未发现已知技术性错误；合成 #10 不变。
