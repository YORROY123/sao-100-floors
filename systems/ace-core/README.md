---
ai_assisted: true
ai_role: "依據作者原始 v7.3 數值設計 PDF 與互動 HTML 整理為純文字模組、修復已知鍵名與公式不一致、新增 s16_default Profile 與單元測試"
human_reviewed: false
human_curator: "@waterdolphinkiller"
status: "draft"
---

# ACE-Core — 戰鬥、Boss 與經濟數值母盤

> **狀態：草案／可選實驗模組（`S39` · [RFC-0012](../../rfcs/0012-ace-core.md)）**  
> **工程全稱**：《艾恩葛朗特全生態幀數級戰鬥與經濟仿真系統》（Aincrad Combat, Economy & Frame-Topology System，統一簡稱 **ACE-Core**）。  
> **時間單位與獨立審查**：對齊 `#494`，以 **`ms`（毫秒）** 為權威時間單位（`*_f` 為 60Hz 模擬步長換算）；避開 `#630` 已佔用的 `RFC-0011`；與 `systems/cardinal/`、`#405` 及 `@Cardinal-git` 職責正交且名稱完全區隔。須經獨立於發起者的維護者／模組作者審批，發起者不自審自合。

本模組採 **「方案 A」無衝突分層架構**：**零修改**既有 `systems/stats/`、`docs/shared/stats/`（S16）、`S19`、`S20`、`S26`、`S32`、`S36` 與任何樓層；預設 `--profile s16_default` 唯讀引用 `docs/shared/stats/stats-rules.json`，專責補齊本倉目前留空的 **傷害公式、雙曲線護甲 `K(L)`、跨級免傷、60Hz 劍技連攜圖、動態仇恨／Switch、團本 Boss 韌性槽 Poise、四階小怪、PRD 掉落、防碰瓷 LA、`Col` 經濟漏斗與 12 維自動化自訂紅線回歸門禁**。

> **關於「0 告警」**：12 維門禁係對照本案**自訂的數理／防改壞紅線**作回歸檢查（擋住調參改壞），並不代表已驗證實戰好玩度；後續待一兩層實際接入對戰測試後，再依實戰體感回調紅線閾值。

## 檔案總覽

| 檔案 | 用途 |
| :--- | :--- |
| `ace_core_engine.py` | 核心母盤引擎（Python 3.9+ 零第三方相依）：9 張 CSV + JSON 總包 + 60Hz 10,800 幀回放 + 12 維自訂紅線門禁 |
| `generate_derived_tables.py` | 衍生配表生成器（七系五品質武器、440 行四階小怪、防具拆分／藥水／EXP 表） |
| `build_ace_core.py` | 驗證 12 維自訂紅線 0 告警並產生 `docs/shared/ace-core/ace-core-bundle.json`（支援 `--check`） |
| `docs/stats-dictionary.md` | 全量 9 表 + JSON 總包欄位字典與 5 大實戰用法 |
| `docs/derived-formulas.md` | 武器／小怪／防具／藥水／EXP 衍生推導公式手冊 |
| `tests/test_ace_core.py` | 雙 Profile 單元測試、S16 錨點驗證、衍生表與 JSON 同步測試 |

互動視覺化調參台位於 [`docs/shared/ace-core/index.html`](../../docs/shared/ace-core/index.html)（預設載入 `s16_default`，支援一鍵切換 `ace_v7_3_alt` 對照；合併後由 GitHub Pages 部署於 `.../shared/ace-core/`）。

## 快速上手（Python 3.9+ 零依賴）

```bash
# 1. 產生或檢查瀏覽器／引擎直讀總包（預設 s16_default）
python3 systems/ace-core/build_ace_core.py
python3 systems/ace-core/build_ace_core.py --check

# 2. 導出 9 張 UTF-8-SIG CSV + JSON 並跑 60Hz 實戰回放
python3 systems/ace-core/ace_core_engine.py --profile s16_default --floor 75
python3 systems/ace-core/ace_core_engine.py --profile s16_default --floor 100 --la-mode MODERN_FAIR
python3 systems/ace-core/ace_core_engine.py --profile ace_v7_3_alt --floor 1 --death-mode ABSOLUTE_WIPE

# 3. 導出 3 張衍生配表
python3 systems/ace-core/generate_derived_tables.py --profile s16_default

# 4. 執行單元測試
python3 systems/ace-core/tests/test_ace_core.py
```

## 與既有共用系統的互補關係

| 模組 | 職責（維持不變） | ACE-Core 對接鍵（見 `ace-core-bundle.json` `integration`） |
| :--- | :--- | :--- |
| **S16 `stats-core.js`** | HP／EXP／自動 STR&AGI（Lv.135）、負重、SP、飽食、基礎耐久、Arms Blast | 唯讀引用 `docs/shared/stats/stats-rules.json`；`integration.S16_stats` |
| **S19 `shop.js`** | 商店買賣、庫存、防套利交易 | `zones[zone_id].potion_col_price`、`integration.S19_shop` |
| **S20 `forge.js`** | 配方、裝備實例、強化擲骰、修理 | `integration.S20_forge`（`enhance_rates_1_to_cap`、`expected_plus_by_slots`） |
| **S26 `status.js`** | 異常與增益計時器 | `integration.S26_status.id_map`（對應 S16 狀態 ID） |
| **S32 `feel.js` / S36 `status-hud/`** | 頓幀、震動、傷害與狀態條顯示 | `integration.S32_feel` |

## 已知差異與擴寫邊界（`canon_status`）

- 預設 **`s16_default`** 完全遵守 `#315`／`#444` 定案（無自由配點、Lv.135 上限、S16 HP／EXP、`400 ms`／`24F` 收招下限、`+10` 一般／`+15` 特殊強化上限、`Col` 幣別）。
- 原稿差異項（`20 + 3L` 自由配點、Lv.130、`Lv.78 = 14,422` HP、`8F` 硬直下限、50 槽不可逆錘煉）保留於 **`--profile ace_v7_3_alt`** 供 RFC-0012 討論，未經社群共識不改寫任何既有規範。
- 地下黑鐵宮 `B1–B10`、十大獨特技能中除【二刀流】【神聖劍】外的 8 項、【劍技殘響 88%】、【封弊者灰標】與【黑鐵宮遺志碑繼承】皆明確標記為 `canon_status: "project_expansion"`（非原著正史）。

## 已修復的原始手冊問題

1. `generate_derived_tables.py` 原誤讀 `wpn_std_max_slots`（已修正為 `wpn_normal_max_slots`）。
2. 母盤 `build_zone_row()` 原未匯出 `potion_price`（已補出 `potion_col_price`）。
3. 統一母盤與衍生腳本的 `bare_atk()`／`wpn_raw_base()` 呼叫，消除公式係數漂移。
4. 修正 `simulate_tactical_raid_v73()` 解麻痺投擲排程（`504F` 投出、`+18F = 522F` 命中生效）。
5. 修正原 PDF 轉檔截斷的原始碼長行，並以原始互動 HTML 完整常數核對補齊。
