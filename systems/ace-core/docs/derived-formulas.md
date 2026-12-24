---
ai_assisted: true
ai_role: "由作者衍生數值推導手冊 PDF 轉換為純文字 Markdown，並統一對齊母盤公式（修復係數漂移與鍵名錯誤）"
human_reviewed: false
human_curator: "@waterdolphinkiller"
---

# ACE-Core 衍生數值推導手冊

> 所有衍生子表均透過 `generate_derived_tables.py` 直接呼叫母盤 `AceCorePipelineV73` 的公理方法計算，不再手抄係數，避免前後漂移。

## 一、母盤核心錨點公式

1. **裸手攻擊力**：
   `ATK_bare(L, STR) = 10 + 1.55 × STR + 0.042 × L²`（與母盤 `pipe.bare_atk()` 一致；原 PDF 手冊誤植 `1.85 / 0.045` 已統一）
2. **同層白板武器基準面板**：
   `ATK_wpn,raw(L) = max(22, round(ATK_bare(L, STR_bal) × 1.95))`（與母盤 `pipe.wpn_raw_base()` 一致；原 PDF 手冊誤植 `2.125` 已統一）
3. **同級小怪標準秒傷**：
   `DPS_vs_mob(L) = std_master_total_atk × (1 − 0.24) × 1.52 = 1.1552 × std_master_total_atk`
4. **雙曲線護甲換算**：
   `K(L) = 50 + 9L + 0.65L²`、`Armor(L, DR) = round(K(L) × DR / (1 − DR))`

## 二、武器四重乘區

`ATK_wpn,final = ATK_wpn,raw(L) × M_rarity × M_archetype × M_forge(s) × M_STR(STR, L)`

| 品質檔位 | `M_rarity` | 槽位比例 | 說明 |
| :--- | :---: | :---: | :--- |
| `T1_NPC_SHOP` | `1.00×` | `0.65` | 城鎮商店量產白板 |
| `T2_CRAFTED_STD` | `1.06×` | `0.85` | 玩家鐵匠常規鍛造 |
| `T3_LABYRINTH_DROP` | `1.10×` | `1.00` | 迷宮寶箱／精英掉落 |
| `T4_BOSS_RARE` | `1.13×` | `1.00` | 守關頭目稀有掉落 |
| `T5_LA_UNIQUE` | `1.16×` | `min(50, S_std + 2)` | Last Attack 唯一武具 |

七大武器原型係數 `M_archetype`：細劍 `0.88`、短刀 `0.82`、單手直劍 `1.00`、彎刀／太刀 `1.09`、長柄槍 `1.12`、單手戰錘 `1.14`、雙手巨斧／大劍 `1.36`。

四維強化增幅（對接 `S20 forge.js`）：銳利 `+2.2%/點`、輕巧硬直 `-0.8%/點`、堅固耐久 `+4.5%/點`、重擊削韌 `+3.0%/點`。

## 三、四階小怪生態矩陣（440 行）

| 階梯 | 目標 TTK | 血量公式 | 攻擊力公式 | 減傷 DR | 異常負荷 | Col / EXP 倍率 |
| :--- | :---: | :--- | :--- | :---: | :---: | :---: |
| `MOB_T1_SWARM`（群居） | `3.2s` | `round(3.2 × DPS_vs_mob)` | `round(0.22 × boss_atk)` | `16%` | `0` | `0.45×` |
| `MOB_T2_STANDARD`（標準） | `9.5s` | `round(9.5 × DPS_vs_mob)` | `round(0.38 × boss_atk)` | `24%` | `0.25 × B_boss` | `1.00×` |
| `MOB_T3_ELITE`（精英） | `28.0s` | `round(28.0 × DPS_vs_mob)` | `round(0.68 × boss_atk)` | `34%` | `0.55 × B_boss` | `3.20×` |
| `MOB_T4_NAMED`（區域命名） | `110s` (6人) | `midboss_hp_6p` | `round(0.85 × boss_atk)` | `38%` | `0.80 × B_boss` | `12.0×` |

## 四、防具部位拆分、藥水封頂與經驗曲線

- **全身防具護甲拆分**（無盾流派）：胸甲／大衣 `42%`、護腿／戰裙 `28%`、護手＋戰靴 `18%`、披風／飾品 `12%`。
- **重衛塔盾**：`Armor_tower_shield(L) = Armor(L, 0.62) − Armor(L, 0.48)`。
- **藥水防低級濫用與防高級越級**：`Heal_potion(L_item, HP_max) = min(0.48 × HP_max, round(0.45 × HP_striker(L_item)))`（5s 緩回，回放嚴格受總額預算鉗制；表列 `tier_potion_5s_heal_cap` 為標準敏劍基準 `round(0.45 × HP_striker)`；水晶 0F 瞬發 85% HP，價格為同層藥水 `18×`）。
- **經驗曲線與升級怪數**：`s16_default` 直接沿用 `CORE_MECHANICS_SPEC.md` `EXP_to_Next(L) = round(120 × L^1.85)`；`ace_v7_3_alt` 採用 `round(EXP_mob(L) × (65 + 1.35L))`（其中 `EXP_mob(L) = round(25 + 8L + 0.6L²)`）。`std_mobs_to_level_up` 採無條件進位 `ceil()`，確保打滿表列數量一定能升級。
