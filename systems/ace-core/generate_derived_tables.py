#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ACE-Core v7.3 衍生配表擴展生成器（已修復 KeyError 與公式漂移）

修復事項：
  1. 改讀母盤實際欄位 `wpn_normal_max_slots`（原稿誤寫 `wpn_std_max_slots`）。
  2. 改讀母盤新增匯出的 `potion_col_price`（原稿缺少回傳欄位）。
  3. 武器白值與裸手攻擊直接呼叫 `pipe.bare_atk()` / `pipe.wpn_raw_base()`，
     與 `ace_core_engine.py` 單一公理源完全一致，消除手冊公式漂移。
  4. `s16_default` profile 直接對齊 `EXP_to_Next(L) = round(120 * L^1.85)` 與 `Col`。
"""

from __future__ import annotations

import argparse
import math
import os
from typing import Dict, List

from ace_core_engine import (
    AceCorePipelineV73,
    build_axioms_for_profile,
    write_csv,
)

RARITY_TIERS = [
    ("T1_NPC_SHOP", 1.00, 0.65),
    ("T2_CRAFTED_STD", 1.06, 0.85),
    ("T3_LABYRINTH_DROP", 1.10, 1.00),
    ("T4_BOSS_RARE", 1.13, 1.00),
    ("T5_LA_UNIQUE", 1.16, 1.00),
]

WEAPON_ARCHETYPES = [
    ("RAPIER", "細劍", 0.88, 0.12, 2, 420),
    ("DAGGER", "短刀", 0.82, 0.10, 2, 380),
    ("ONE_HAND_SWORD", "單手直劍", 1.00, 0.24, 5, 650),
    ("KATANA", "彎刀／太刀", 1.09, 0.26, 4, 500),
    ("POLEARM", "長柄槍", 1.12, 0.28, 6, 720),
    ("MACE", "單手戰錘", 1.14, 0.32, 8, 880),
    ("TWO_HAND_HEAVY", "雙手巨斧／大劍", 1.36, 0.40, 9, 1020),
]


def generate_derived_tables(
    pipeline: AceCorePipelineV73,
    all_milestones: bool = False,
) -> Dict[str, List[Dict]]:
    zones = [pipeline.build_zone_row(i, False) for i in range(1, 101)] + [
        pipeline.build_zone_row(b, True) for b in range(1, 11)
    ]

    if all_milestones:
        milestone_ids = {z["zone_id"] for z in zones}
    else:
        milestone_ids = {f"{i}F" for i in range(1, 101) if i == 1 or i % 5 == 0 or i == 74} | {"B1", "B5", "B10"}

    weapon_rows: List[Dict] = []
    mob_rows: List[Dict] = []
    prog_rows: List[Dict] = []

    mob_tiers = [
        ("MOB_T1_SWARM", "群居小型怪", 3.2, 0.22, 0.16, 0.00, 0.45),
        ("MOB_T2_STANDARD", "迷宮標準怪", 9.5, 0.38, 0.24, 0.25, 1.00),
        ("MOB_T3_ELITE", "迷宮守門精英", 28.0, 0.68, 0.34, 0.55, 3.20),
        ("MOB_T4_NAMED", "區域命名中頭目", 0.0, 0.85, 0.38, 0.80, 12.00),
    ]

    for z in zones:
        zid = z["zone_id"]
        lv = z["rec_clear_lv"]
        b_str, _ = pipeline.default_stats_for_role(lv, "balanced")
        wpn_raw = pipeline.wpn_raw_base(lv, b_str)
        std_slots = z["wpn_normal_max_slots"]

        if zid in milestone_ids:
            for arch_id, arch_cn, m_arch, str_scale, w_cls, dur_base in WEAPON_ARCHETYPES:
                for rar_id, m_rar, slot_ratio in RARITY_TIERS:
                    max_slots = (
                        z["la_unique_weapon_slots"]
                        if rar_id == "T5_LA_UNIQUE"
                        else max(4, round(std_slots * slot_ratio))
                    )
                    exp_plus = pipeline.calc_expected_forge_plus(max_slots, is_special=(rar_id == "T5_LA_UNIQUE"))
                    sharp_pts = round(exp_plus * 0.65)
                    atk_plus0 = round(wpn_raw * m_rar * m_arch)
                    atk_forged = round(atk_plus0 * (1.0 + sharp_pts * pipeline.ax.up_sharpness_atk_pct))
                    dur_scaled = round(dur_base * (1.0 + 0.018 * lv) * (1.12 if rar_id in ("T4_BOSS_RARE", "T5_LA_UNIQUE") else 1.0))
                    weapon_rows.append({
                        "zone_id": zid,
                        "req_lv": lv,
                        "archetype": arch_id,
                        "archetype_cn": arch_cn,
                        "rarity": rar_id,
                        "base_atk_plus0": atk_plus0,
                        "max_forge_lifespan_slots": max_slots,
                        "expected_sharpness_lv": sharp_pts,
                        "forged_atk_expected": atk_forged,
                        "atk_amp_pct": round((atk_forged / max(1, atk_plus0) - 1.0) * 100, 1),
                        "str_scaling_coeff": str_scale,
                        "weight_class": w_cls,
                        "max_durability": dur_scaled,
                    })

        # 小怪基準 DPS（不含暴擊期望與硬直修正的簡化常係數 1.52，區別於頭目戰公式 1.36×crit/(1−0.35×delay_cut)）
        dps_vs_mob = z["std_master_total_atk"] * (1.0 - pipeline.ax.dr_mob) * 1.52
        exp_std = round(25 + 8.0 * lv + 0.60 * (lv ** 2))
        exp_to_next = pipeline.player_exp_to_next(lv)

        for mt_id, mt_cn, ttk_s, atk_r, dr_m, ail_r, reward_m in mob_tiers:
            m_hp = z["midboss_hp_6p"] if mt_id == "MOB_T4_NAMED" else max(80, round(dps_vs_mob * ttk_s, -1))
            mob_rows.append({
                "zone_id": zid,
                "mob_lv": lv,
                "ecology_id": z["ecology_id"],
                "mob_tier": mt_id,
                "mob_tier_cn": mt_cn,
                "hp": int(m_hp),
                "atk": max(12, round(z["boss_atk"] * atk_r)),
                "armor": pipeline.armor_for_dr(lv, dr_m),
                "ailment_type": z["boss_primary_ailment"] if ail_r > 0 else "NONE",
                "ailment_buildup_hit": round(z["boss_ailment_buildup_hit"] * ail_r),
                "col_drop": max(5, round(z["mob_col_drop"] * reward_m)),
                "exp_drop": max(10, round(exp_std * reward_m)),
            })

        arm_agi = pipeline.armor_for_dr(lv, pipeline.ax.dr_agi_rapier)
        arm_bal = pipeline.armor_for_dr(lv, pipeline.ax.dr_bal_swordsman)
        arm_str_body = pipeline.armor_for_dr(lv, 0.48)
        arm_tower_shield = pipeline.armor_for_dr(lv, pipeline.ax.dr_str_guardian) - arm_str_body
        prog_rows.append({
            "zone_id": zid,
            "rec_lv": lv,
            "exp_to_next_lv": exp_to_next,
            # 無條件進位，確保擊殺表列數量一定能累積滿升級所需經驗
            "std_mobs_to_level_up": max(1, math.ceil(exp_to_next / max(1, exp_std))),
            "light_coat_armor_42pct": round(arm_agi * 0.42),
            "medium_breastplate_42pct": round(arm_bal * 0.42),
            "heavy_fullplate_total": arm_str_body,
            "tower_shield_bonus_armor": arm_tower_shield,
            "tier_potion_5s_heal_cap": round(z["hp_striker"] * 0.45),
            "potion_col_price": z["potion_col_price"],
            "heal_crystal_col_price": z["potion_col_price"] * 18,
        })

    return {
        "weapons": weapon_rows,
        "mobs": mob_rows,
        "progression": prog_rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="ACE-Core v7.3 衍生配表擴展生成器")
    parser.add_argument("--profile", choices=["s16_default", "ace_v7_3_alt"], default="s16_default")
    parser.add_argument("--out-dir", default="./ace_core_v7_3_derived_tables")
    parser.add_argument("--all-floors", action="store_true", help="為全部 110 區產生武器目錄（預設僅里程碑層）")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    pipeline = AceCorePipelineV73(build_axioms_for_profile(args.profile))
    tables = generate_derived_tables(pipeline, all_milestones=args.all_floors)

    write_csv(os.path.join(args.out_dir, "ace_core_derived_weapons.csv"), tables["weapons"])
    write_csv(os.path.join(args.out_dir, "ace_core_derived_mobs_440.csv"), tables["mobs"])
    write_csv(os.path.join(args.out_dir, "ace_core_derived_progression.csv"), tables["progression"])
    print(
        f"衍生配表導出完畢 [profile={args.profile}]："
        f"武器 {len(tables['weapons'])} 行、小怪 {len(tables['mobs'])} 行、防具與成長 {len(tables['progression'])} 行"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
