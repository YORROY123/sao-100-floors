---
rfc_id: "RFC-0012" # 2026-12-22 核對：main 已合併 0001–0004、0006、0010；開放 PR 已佔 0005 (#364)、0007 (#405)、0008 (#441)、0009 (#457)、0011 (#630, @jeffery0103)，故採用下一個空號 0012
title: "ACE-Core：對接 S16/S19/S20/S26 的戰鬥、Boss 與經濟數值母盤"
author: "@waterdolphinkiller"
status: "Draft" # Draft | Under Review | Accepted | Rejected | Superseded
created: "2026-12-22"
ai_assisted: true
ai_role: "依據作者原始 v7.3 數值設計 PDF 與互動 HTML 整理為純文字模組、修復已知 Bug、建立 s16_default 雙 Profile 轉接與單元測試，待人工審校"
human_reviewed: false
human_curator: "@waterdolphinkiller"
affects:
  - "systems/ace-core/（新增，預設唯讀引用 S16）"
  - "docs/shared/ace-core/（新增，JSON 總包與互動調參台）"
  - "systems/integration/README.md（新增 S39 草案／可選）"
---

# RFC-0012：ACE-Core — 對接 S16/S19/S20/S26 的戰鬥、Boss 與經濟數值母盤

> **工程全稱**：《艾恩葛朗特全生態幀數級戰鬥與經濟仿真系統》（Aincrad Combat, Economy & Frame-Topology System，統一簡稱 **ACE-Core**）。  
> **架構方針（方案 A）**：**零修改**既有 `S16`（`systems/stats/`、`docs/shared/stats/`）、`S19`、`S20`、`S26`、`S32`、`S36` 與任何樓層；預設 `--profile s16_default` 唯讀讀取 S16 錨點，專責填補本倉目前留空的傷害、護甲、60Hz 連攜、仇恨/Switch、Boss 韌性、四階小怪、PRD 掉落、防碰瓷 LA、`Col` 經濟漏斗與自動化自訂紅線回歸門禁。

## 1. 動機與背景（Motivation）

（註：本提案早期草稿曾以「Project CARDINAL」作為致敬 SAO 原著中樞的暫定代號；為避免與本倉既有 `systems/cardinal/`、`#405` RFC-0007 及 `@Cardinal-git` 混淆，依審查意見現已全案統一命名為 **ACE-Core**。）

倉庫既有執行層模組已相當完整：
- **S16**（`systems/stats/stats-rules.yaml`、`docs/shared/stats/stats-core.js`）：角色屬性、HP、負重、SP、耐久、攻速倍率、Arms Blast 與狀態定義；
- **S19**（`docs/shared/shop/shop.js`）：商店買賣與防套利交易；
- **S20**（`docs/shared/forge/forge.js`）：鍛造、強化擲骰與修理事務；
- **S26**（`docs/shared/status/status.js`）：異常與增益計時器；
- **S32 / S36**：命中頓幀與狀態 HUD。

但上游仍缺一套**「第一性原理單一公理母盤（SSOT）」**來產生並驗證全塔數值：
1. S16 明文將**傷害公式、防禦減傷、部位傷害**留給後續 RFC（`item_stats.atk` 僅預留）；
2. S19、S20、S26 皆為「只管規則、不管數字」的純執行器，各層仍缺統一價格基準、強化曲線與異常抗性閾值；
3. 缺少統一的 **60Hz（1 Frame = 1/60s）** 劍技連攜有向圖、團本 Boss 動態韌性槽（Poise）、防風箏 Switch 保護與防碰瓷 LA 尾刀結算；
4. 缺少自動化回歸護欄——調低 Boss TTK 或提高強化率時，無法立即檢查 1F–100F 是否出現重衛被秒殺、雙維失衡或 `Col` 通膨失控。

## 2. 具體方案（Proposal）

### 2.1 與既有共用系統的互補分工

| 模組 | 職責（維持不變） | 與 ACE-Core 的對接方式 |
| :--- | :--- | :--- |
| **S16 `stats-core.js`** | HP／EXP／自動 STR&AGI（Lv.135）、負重 5 檔、SP／力竭／破防、飽食休息、基礎耐久磨蝕、Arms Blast | ACE-Core 唯讀載入 `docs/shared/stats/stats-rules.json` 當底層錨點，不重造角色屬性與體力 |
| **S19 `shop.js`** | NPC 買賣、庫存補貨、防套利交易 | 讀取 `zones[zone_id].potion_col_price` 與 `integration.S19_shop` 餵給 `basePrice(id)` |
| **S20 `forge.js`** | 配方、裝備實例、強化擲骰、修理事務 | 讀取 `integration.S20_forge.enhance_rates_1_to_cap` 與期望值 |
| **S26 `status.js`** | 異常與增益計時器（支援 `spareLastPoint: false`） | 透過 `integration.S26_status.id_map` 對齊 S16 狀態 ID；積蓄槽為可選觸發層 |
| **S32 `feel.js` / S36 `status-hud/`** | 頓幀、震動、傷害與狀態條顯示 | 直接消費 `integration.S32_feel` 與結算數值 |

### 2.2 雙 Profile 衝突隔離設計

預設 **`s16_default`** 完全遵從 `#315` 與 `#444` 定案；原稿 v7.3 實驗設定隔離於 **`ace_v7_3_alt`** 供本 RFC 討論：

| 衝突項 | `s16_default`（預設） | `ace_v7_3_alt`（RFC 備選） |
| :--- | :--- | :--- |
| 幣別 | `Col`（柯爾） | `Col`（原稿曾寫 `Cor`） |
| 等級上限／配點 | Lv.1–135，無自由配點，自動 `10 + floor(1.5 × (L−1))` | Lv.1–130，`20 + 3L` 自由配點 |
| HP 曲線 | `round(342 + (L−1)×128.356 + (L−1)^1.52×5.8)`（Lv.1=342, Lv.78=14,500） | `round(260 + 24L + 2.02L²)`（Lv.78=14,422；重衛 `×1.12`） |
| EXP 曲線 | `round(120 × L^1.85)` | `round(EXP_mob × (65 + 1.35L))` |
| 收招硬直下限 | `400 ms`（`24F` @ 60Hz，對齊 S16 `post_motion_floor_ms`） | `8F`（`133 ms`） |
| 強化槽上限 | 對接 S16 一般 `+10`／特殊 `+15`（`calc_expected_forge_plus` 在 `s16_default` 強制封頂；LA 神裝上限 `12`，`10` 槽期望 `+9.40`） | 50 格不可逆錘煉槽（致敬《Material Edition 01》；50 槽期望 `+37.81`） |
| 異常狀態 | `s16_default` 直接讀取 `stats-rules.json` 的持續時間與每跳扣血（`paralysis` 10s、`fear_stun` 1.2s、`poison` 30s / 0.5%/s、`bleed` 20s / 0.4%/s） | 4 類高致死數值（麻痺 5s、眩暈 3.5s、猛毒 8s / −3.5%/s、出血 6s / −2.8%/s） |

### 2.3 核心數學方法與公式

1. **雙曲線護甲與跨級免傷上限**：
   - `K(L) = 50 + 9L + 0.65L²`
   - `Armor(L, DR) = round(K(L) × DR / (1 − DR))`
   - `Mitigation = min(cap, Armor / (Armor + K(L_atk)))`（同級 `0.75`，盾衛 `0.82`；防守方高出攻擊方時每級 `+0.6%` 解鎖至 `0.96`）
2. **雙維戰力、STR 武器補正與 CPI（綜合戰力指數）**：
   - `ATK_bare = 10 + 1.55 × STR + 0.042 × L²`
   - `ATK_eff = ATK_bare + Wpn_crafted × (0.85 + γ_STR × STR / (80 + 1.45L))`
   - `CPI = ATK_eff × (1 + Crit × 0.55) / (0.5 + 0.5(1 − DelayCut)) / ((1 − DR_eff)(1 − Evasion))`
3. **劍技連攜有向圖（對齊 `#494` 時間單位標準）**：權威時間單位統一為 **`ms`（毫秒）**（輸出 `startup_ms`、`active_ms`、`base_delay_ms`、`just_frame_window_ms`、`effective_delay_ms`、`actual_ms_saved`、`clamped_by_floor`）；`*_f` 僅為內部 60Hz（`16.667 ms`）確定性模擬步長的衍生換算值。8F（`133 ms`）藍光窗；同武架勢匹配截斷 `40%`、二刀／下盤體術橋接 `65%`（體術限 `LOW/LEFT/RIGHT`）；`C_BURST` 或 `base_delay_f ≥ 70` 禁翻滾與連攜取消；`s16_default` 輸出受 `24F`（`400 ms`）鉗制且不慢於原招的 `effective_delay_ms`（`min(base_delay_f, max(floor, base_delay_f - raw_saved_f))`）。`recast_cd_sec`、體術橋接 `6.0s` CD 與 Switch `10.0s` CD 屬可選系統節流開關，不覆寫 `#494` 劍技「全塔預設無冷卻」決議。
4. **動態仇恨、防風箏 Switch 與團本 Poise**：
   - 喝藥固定脈衝 `0.38 × HP_max`（半常規 + 半瞬時半衰期 `1.0s`）；`45F` 拔塞打斷、`18F` 投擲解藥；
   - Switch 屏蔽 `max(2.8s, 剩餘強控 + 0.8s)` + 個人 CD `10.0s` + 退後重整鎖 `4.0s`；
   - `Poise_max(L, p, k_break) = (180 + 4.5L) × (max(1, p/6))^0.85 × min(2.50, 1 + 0.35 × k_break)`（破韌 `210F / 3.5s`）。
5. **馬爾可夫精確求解器**：
   - 鍛造 DP：`P_succ(k) = max(0.42, 0.99 − 0.0115 × (k − 1))`；
   - PRD 掉落：`P(n) = min(1.0, n × C)`，32 輪二分求解 `1 / E[N] = p`；
   - LA 貢獻：`0.45 × 傷害佔比 + 0.30 × 有效減傷佔比 + 0.25 × 削韌／Switch 佔比`（`MODERN_FAIR` 需綜合 ≥ 均值 `65%`、核心職責 ≥ `40%` 且狂暴期活躍）。
6. **`Col` 經濟漏斗（每小時 90 隻怪）**：
   - `mob_col = round(15 + 5L + 0.38L²)`、`potion_col_price = round(mob_col × 2.4)`；
   - `sink_ratio = (round(mob_col × 8.5) + potion_col_price × 9 + round(mob_col × (24 + 14 × progress))) / (mob_col × 90)`（紅線區間 `[0.45, 0.88]`）。
7. **12 維自動化自訂紅線回歸門禁**：`run_ace_core_audit_v7_3()` 在 `s16_default` 與 `ace_v7_3_alt` 皆要求對自訂紅線達 `0` 告警。**註：「0 告警」僅表示數值通過本案自訂之防改壞回歸紅線（不出現重衛秒殺、雙維失衡、連攜規則違規或經濟漏斗跑偏），並不等於已驗證實戰好玩度**；後續待實際有一兩層接入開打測試後，再依體感回饋回調紅線閾值。

### 2.4 檔案結構與格式

- `systems/ace-core/`：Python 3.9+ 零依賴母盤引擎（`ace_core_engine.py`）、衍生配表腳本、總包建置器（`build_ace_core.py --check`）、Markdown 字典與公式手冊、單元測試。
- `docs/shared/ace-core/`：自動生成的 `ace-core-bundle.json`（UTF-8 JSON）與互動調參頁 `index.html`（單檔 HTML，外鏈 CDN，零 `localStorage` 寫入；**預設載入 `s16_default`，並附切換鍵對照 `ace_v7_3_alt`**）。
- 原 3 份 PDF（共 ~10 MB）不入庫。

### 2.5 原著錨點與專案擴寫邊界

以下內容在輸出資料中皆標註 `canon_status: "project_expansion"`，非原著正史：
- 黑鐵宮地下 `B1–B10`
- 十大獨特技能中除 `US_01_DUAL_BLADES`（二刀流）與 `US_02_HOLY_SWORD`（神聖劍）外的 8 項
- 【劍技殘響 88%】與冠位 7 天不活躍流轉規則
- `GRAY_BEATER_STIGMA` 封弊者灰標（24h 溢價 +15%／獨行暴擊 +5%）
- `IRONMAN_LEGACY_ECHO` 黑鐵宮生命碑遺物與 60% 熟練度繼承

### 2.6 對既有貢獻者與並行提案的尊重與邊界

為避免重複造輪子、不覆寫既有作者成果，本 RFC 明確畫出職責邊界並邀請各模組原作者獨立審閱：

| 貢獻者 | 既有模組／提案 | ACE-Core 的相容邊界（零改動、零搶標準） |
| :--- | :--- | :--- |
| **`@jeffery0103`** | `S16`（`#315`/`#595`）、`RFC-0011` 主程式統一掛載（`#630`）、`aincrad-save`（`#787`） | 讓號避開 `RFC-0011` 改用 **`RFC-0012`**；唯讀讀取 `S16 stats-rules.json`；不碰 `#787` 存檔格式；未來若 `#630` 主程式架構通過，本總包可作為可選數值資料源由主程式掛載，**不要求任何樓層自行改碼** |
| **`@tas287`** | `S19` shop、`S20` forge、`S26` status、`S32` feel、`S36` status-hud | 完整保留各純規則執行器與 UI 模組的所有權與 API；`integration.*` 僅輸出可選參考負載，是否對接由原作者與維護者共同拍板 |
| **`@YiShan8787`、`@james941022`** | 自訂技能規格與平衡流程（`#494`） | 完全沿用 `#494` 已拍板的 **`ms` 唯一權威時間單位**、預設無冷卻、一般攻擊 `1.0` 倍率基準與按鍵解耦原則；`*_f` 僅供 60Hz 換算參考 |
| **`@HentaiP`** | `RFC-0002`、`RFC-0006`、`#405 RFC-0007`（Cardinal Agent） | 依審查意見全案統一命名為 **`ACE-Core`**（不使用 Cardinal 命名），與 `systems/cardinal/`（The Seed 轉換層）、`#405` 及 `@Cardinal-git` 職責正交且名稱完全區隔 |

## 3. 影響範圍（Impact）

- **完全向下相容、零破壞性變更**：不修改 `systems/stats/`、`docs/shared/stats/`、`systems/progression-curve.yaml`、`S19`–`S38` 或任何樓層／Demo。
- `systems/integration/README.md` 新增 `S39`（標記「草案／可選」），待社群共識後再評估是否升格為正式推薦。
- 未經確認不修改 `systems/cardinal/`（The Seed 轉換層保持獨立職責）。

## 4. 替代方案（Alternatives Considered）

1. **直接覆寫 `systems/stats/stats-rules.yaml`**：會與已定案的 `#315`／`#444` 與 F015 實裝正面衝突，故不採用。
2. **只提交 3 份 PDF**：二進位大檔無法 diff、長行遭截斷且 CI 無法驗證，故改為純文字 `.py` + `.md` + `.json` + `.html`。
3. **另開獨立倉庫**：未來若發展為大型無頭模擬平台或去除 SAO IP 提回 `The Seed`，可再抽離；目前先在世界包內以雙 Profile 試行，符合 RFC-0010 §3 既有經驗。

## 5. 開放問題（Open Questions）

1. 收招硬直下限要維持全塔 `400 ms`（`24F`），還是改為依武器／招式分級（目前 `systems/skills/sword-skills/` 內亦有 5 招低於 `0.4s`）？
2. 異常狀態是否要在 `S26 status.js` 上加掛可選的「積蓄槽／耐受遞增」觸發層？
3. 鍛造強化要維持 `#315` 的 `+10`（特殊 `+15`），還是另開賽季／硬核規則支援 50 格不可逆錘煉槽？
4. ~~是否將互動調參台 `docs/shared/ace-core/index.html` 同步增加 `s16_default` 預設切換鍵？~~（**已依 `@HentaiP` 建議採行**：預設顯示 `s16_default`，並於頁首提供切換鍵切至 `ace_v7_3_alt` 對照。）
5. 地下黑鐵宮 `B1–B10` 是否保留為獨立可選擴寫區域，或移至專屬世界事件文件？
6. 依 `CONTRIBUTING.md` Tier 4 規則，本 RFC 開放公開討論至少 72 小時。

## 6. 審查與利益迴避原則（長期沿用標準）

1. **發起者禁止自審自合**：凡涉及 Tier 4 全塔規範或新增共用系統（如本案 `S39`）之 PR，**發起者本人（即使具倉庫 Owner／維護者權限）一律利益迴避，不得自審、不得自行合併**；AI 代理亦絕不代簽核或代勾選授權／AI 聲明。
2. **獨立雙審門檻**：須維持 `Draft` 狀態與 `human_reviewed: false`、公示討論至少 **72 小時**，並至少取得 **2 位獨立貢獻者／維護者**（不含發起者本人）審批通過後方可合併。建議優先邀請受對接影響的核心模組作者（`@jeffery0103`、`@tas287`、`@YiShan8787`、`@HentaiP`、`@Lun8211`）獨立評估。
3. **定案前非強制**：在 `RFC-0012` 達成共識並獲批准前，`S39` 僅標記為「`草案`／唯讀可選參考」，不進入 `validate_floors.py` 或 `validate_demos.py` 強制檢查。
