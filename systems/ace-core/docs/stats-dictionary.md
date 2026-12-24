---
ai_assisted: true
ai_role: "由作者原始 Gold_Master PDF 轉換為純文字 Markdown 字典，並對齊 s16_default 欄位命名"
human_reviewed: false
human_curator: "@waterdolphinkiller"
---

# ACE-Core 全量數值統計字典與實戰指南

> 來源：`ace_core_engine.py`（`7.3.0-aincrad-gold-master`）。預設 `--profile s16_default` 唯讀引用 S16（`docs/shared/stats/stats-rules.json`），所有貨幣統一標記為 **`Col`**。

## 一、導出的 9 張工程 CSV（UTF-8-SIG，Excel 直開不亂碼）

### 1. `ace_core_zones_110.csv`（110 行：地上 `1F–100F` + 擴寫地下 `B1–B10`）

| 分類 | 核心欄位 | 說明 |
| :--- | :--- | :--- |
| 關卡與禁區 | `zone_id`, `zone_type`, `canon_status`, `rec_clear_lv`, `crystal_invalid_zone` | 地上標為 `canon_floor_band`、地下標為 `project_expansion`；反水晶禁區（`25F`, `50F`, `74F–100F`, `B5–B10`）禁用瞬發水晶 |
| 物理克制與重量 | `ecology_id`, `dmg_mult_slash`, `dmg_mult_pierce`, `dmg_mult_blunt`, `boss_impact_weight`, `boss_enrage_impact_weight` | 6 大生態對斬／突／打的傷害乘區，以及 Boss 常態／狂暴衝擊重量級 |
| 生命與戰鬥治療 | `hp_striker`, `hp_guardian`, `battle_healing_hps` | `s16_default` 直接呼叫 `s16_hp_max(L)`（Lv.1=342、Lv.78=14,500）；Lv.25 解鎖 Battle Healing |
| 雙維與力量門檻 | `striker_str/agi`, `guardian_str/agi`, `heavy_wpn_min_str_req`, `striker_evasion_pct`, `striker_crit_pct`, `striker_delay_cut_pct`, `std_master_total_atk` | `s16_default` 為自動雙屬性（無自由配點）；重武門檻未達標攻擊 `×0.55` 且閃避歸零 |
| 異常抗性線 | `boss_primary_ailment`, `boss_ailment_buildup_hit`, `striker_paralysis_threshold`, `guardian_stun_threshold` | 校準為無防備連續吃 3 記重擊觸發強控 |
| 拼刀碎劍統計 | `rapier_parries_to_break_enrage`, `sword_parries_to_break_enrage`, `shield_parries_to_break_enrage` | 狂暴重刀下細劍／直劍／塔盾可硬接刀數 |
| 多人 Boss 與韌性 | `solo_midboss_hp`, `midboss_hp_6p`, `raid_players`, `floor_boss_hp_raid`, `raid_boss_initial_poise` | 獨行 `28%` 縮放、團本 `24/36/48` 人、`(p/6)^0.85` 韌性縮放 |
| 傷害壓迫感審計 | `mob_atk`, `boss_atk`, `boss_armor`, `boss_dmg_guardian_ult_blocked` | 審計全 110 區重衛完美舉盾硬吃狂暴必殺 `< 78% HP` |
| Col 經濟漏斗 | `mob_col_drop`, `potion_col_price`, `gross_hourly_col`, `hourly_total_col_sink`, `economy_sink_ratio` | 按每小時 90 隻怪計算毛收入與修理＋藥水＋鍛造回收比（健康區間 `[0.45, 0.88]`） |

### 2. 其餘 8 張專項配表

| 檔名 | 行數 | 內容 |
| :--- | :---: | :--- |
| `ace_core_sword_skills_35.csv` | 35 | 七大流派權威毫秒欄位 `startup_ms` / `active_ms` / `base_delay_ms`（對齊 `#494`）與 60Hz 換算 `*_f`、架勢、段數、倍率、破韌、耐久、破甲、仇恨與異常負荷（`recast_cd_sec` 為可選節流欄位） |
| `ace_core_skill_connect_edges.csv` | 動態 | 合法連攜有向邊表：同武架勢 `40%`、二刀／下盤體術橋接 `65%`（體術限 `LOW/LEFT/RIGHT`；`bridge_internal_cd_sec` 為可選節流開關）、`C_BURST`／`≥70F` 禁取消；輸出權威 `just_frame_window_ms`／`effective_delay_ms`／`actual_ms_saved`／`clamped_by_floor`（`s16_default` 鉗制於 `400 ms`／`24F` 且保證不慢於原招）與 `raw_frames_saved`／`actual_frames_saved` |
| `ace_core_unique_skills_10.csv` | 10 | 原初冠位 `Cap=1`（`canon`：二刀流／神聖劍；其餘 8 項標 `project_expansion`）＋ 個人高難試煉【劍技殘響 88%】 |
| `ace_core_forge_curve_50.csv` | 50 | `1–50` 階成功率（`99%` → 第 50 階 `42.65%`、第 51 階起觸底保底 `42%`）、無觸媒裸砸碎劍率（`29→30` 階連續過渡 `0.168 → 0.190`）、`≥30` 階觸媒 `2.2×`、神聖礦石修槽標記 |
| `ace_core_ailment_matrix_4.csv` | 4 | 麻痺（`s16_status_id: paralysis`）、眩暈（`fear_stun`）、猛毒（`poison`）、出血（`bleed`）；`s16_default` 持續時間與每跳扣血直接同步 `stats-rules.json`，`ace_v7_3_alt` 保留原稿高致死設定 |
| `ace_core_loot_prd_tiers.csv` | 5 | 32 輪二分反演馬爾可夫 PRD 常數 $C$ 與硬保底上限（例：12% `C=0.020983` / 48 次；5% `C=0.003802` / 264 次） |
| `ace_core_pvp_cursor_rules.csv` | 4 | 綠／封弊灰（`project_expansion`）／橙／紅名游標規則 |
| `ace_core_legacy_and_echo_rules.csv` | 3 | 原初冠位 7 天失活流轉、劍技殘響 88%、黑鐵宮生命碑遺物繼承（均標 `project_expansion`） |

## 二、JSON 引擎總包：`docs/shared/ace-core/ace-core-bundle.json`

頂層鍵：
- `_source`：引擎與 `stats-rules.json` SHA-256 雜湊、目前 `profile`
- `meta`：完整 `AceCoreAxiomsV73` 公理物件
- `integration`：`S16_stats`、`S19_shop`、`S20_forge`、`S26_status`、`S32_feel` 直接對接負載
- `audit_alerts` / `audit_note`：12 維自動化**自訂防改壞數理紅線**回歸檢查結果（空陣列 `[]` 僅表示通過本案自訂紅線，不代表已驗證實戰好玩度，待樓層實測後回調紅線）
- `zones` / `unique_skills` / `sword_skills` / `skill_connect_edges` / `ailments` / `loot_prd` / `forge_curve_50` / `pvp_cursor_rules` / `legacy_and_echo_rules`
- `alt_profile_comparison`：`ace_v7_3_alt` 的對照快照，僅供 RFC-0012 討論

## 三、五大用法速查

1. **CLI 一鍵導表與回放**：`python3 systems/ace-core/ace_core_engine.py --profile s16_default --floor 75`
2. **Python SDK**：`from ace_core_engine import AceCorePipelineV73, build_axioms_for_profile`
3. **安全調參 + 12 維自訂紅線門禁**：以 `AceCoreAxiomsV73(...)` 建立變體後重跑 `run_ace_core_audit_v7_3()`
4. **Excel 審查**：對 `dmg_mult_slash/pierce/blunt` 上色階、對 `rapier_parries_to_break_enrage` 定 UI 碎劍預警
5. **引擎與共用模組對接**：前端直接 `fetch('../../shared/ace-core/ace-core-bundle.json')` 餵給 `S19`／`S20`／`S26`／`S32`／`S36`
