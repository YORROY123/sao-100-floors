---
ai_assisted: true
ai_role: "整理 ACE-Core 瀏覽器端共用總包與互動調參台接入說明"
human_reviewed: false
human_curator: "@waterdolphinkiller"
---

# ACE-Core 共用資料包與互動調參台（`S39` 草案／可選）

規格與 RFC：[`rfcs/0012-ace-core.md`](../../../rfcs/0012-ace-core.md) · 唯一原始碼：[`systems/ace-core/`](../../../systems/ace-core/README.md)（對齊 `#494` 以 `ms` 為權威時間單位；不覆寫 `#630` RFC-0011；與 `systems/cardinal/`、`#405` 及 `@Cardinal-git` 職責正交且名稱完全區隔；須獨立審查通過後方可轉正式）

## 檔案

| 檔案 | 說明 |
| :--- | :--- |
| `index.html` | **ACE-Core 互動式 60Hz 數值調參終端**（**預設載入 `s16_default`**，可於頁首切換至 `ace_v7_3_alt` 備選對照；支援即時滑塊、12 維自訂紅線回歸檢查、鐵匠鋪 DP、Poise 與 10,800 幀回放；零 `localStorage` 寫入）。**注意：需聯網載入外部 CDN（Tailwind 3.4.17、Chart.js 4.4.1、Lucide 0.460.0、Google Fonts）；頁內「0 告警」僅代表通過本案自訂防改壞紅線，實戰手感仍待樓層實測校調。** |
| `ace-core-bundle.json` | **自動產生，請勿手改**。預設以 `s16_default` Profile 產出（與 `S16 stats-rules.json` 同步），內含 `meta`、`integration`、`audit_alerts`、`audit_note`、`zones`、`sword_skills`、`skill_connect_edges`、`unique_skills`、`ailments`、`loot_prd`、`forge_curve_50`、`pvp_cursor_rules`、`legacy_and_echo_rules` 與 `alt_profile_comparison`（`ace_v7_3_alt`）。 |

## 前端接入範例（對接 S19 / S20 / S26 / S32）

```js
const ace = await (await fetch('../../shared/ace-core/ace-core-bundle.json')).json();

// 1. S19 shop.js：取得某層標準藥水價格與水晶價格倍率
const z75 = ace.zones['75F'];
const potionCol = z75.potion_col_price;
const crystalCol = potionCol * ace.integration.S19_shop.heal_crystal_price_mult;

// 2. S20 forge.js：讀取 +1 ~ +10 強化成功率
const enhanceRates = ace.integration.S20_forge.enhance_rates_1_to_cap;

// 3. S26 status.js：對齊 S16 狀態 ID
const statusId = ace.integration.S26_status.id_map.PARALYSIS; // 'paralysis'

// 4. S32 feel.js：讀取權威 ms 常數（對齊 #494；*_f 僅供 60Hz 換算參考）
const parryWindowMs = ace.integration.S32_feel.just_frame_window_ms; // 133 ms (8F)
```

## 重建與同步檢查

```sh
python3 systems/ace-core/build_ace_core.py          # 重新產生 ace-core-bundle.json
python3 systems/ace-core/build_ace_core.py --check  # 驗證與引擎原始碼、S16 rules 同步
```
