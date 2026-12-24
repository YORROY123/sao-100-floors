#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ACE-Core v7.3 — 艾恩葛朗特 60Hz 戰鬥、Boss 與經濟數值母盤
Schema Version: 7.3.0-aincrad-gold-master (with s16_default adapter for sao-100-floors)

License: MIT (code) / CC-BY-SA-4.0 (world-lore & numeric design specs)
AI-assisted: true (reconstructed cleanly from author PDFs & interactive HTML, extended with s16_default profile, verified by unit tests & 12-check self-defined redline regression audit)
Human-reviewed: false

雙 Profile 設計（方案 A — 零衝突對接 sao-100-floors 既有共用系統）：
  - s16_default（預設）：唯讀引用 docs/shared/stats/stats-rules.json（S16 / #315 / #444），
    沿用無自由配點自動 STR/AGI、Lv.135 上限、S16 HP/EXP 公式、400ms 收招下限、Col 幣別、
    一般 +10（特殊 +15）強化上限與 S16 狀態 ID；ACE-Core 專責補齊傷害公式、雙曲線護甲 K(L)、
    跨級免傷、60Hz 劍技連攜圖、仇恨/Switch、Boss Poise、PRD 掉落、防碰瓷 LA 與 Col 漏斗。
  - ace_v7_3_alt（RFC 備選對照）：完整保留原稿 v7.3 實驗公理（20+3L 自由配點、
    Lv.130 上限、260+24L+2.02L^2 HP、8F 收招下限、50 格不可逆錘煉槽與高致死異常數值）。

零第三方相依：僅使用 Python 3.9+ 標準函式庫。
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_S16_RULES_PATH = REPO_ROOT / "docs" / "shared" / "stats" / "stats-rules.json"


def load_s16_rules(path: Optional[Path] = None) -> Dict:
    """Read-only loader for S16 stats-rules.json."""
    target = path or DEFAULT_S16_RULES_PATH
    with open(target, "r", encoding="utf-8") as f:
        return json.load(f)


def s16_hp_max(level: int) -> int:
    """Exact mirror of docs/shared/stats/stats-core.js hpMax(L) (#444)."""
    L = max(1, int(level))
    return round(342 + (L - 1) * 128.356 + ((L - 1) ** 1.52) * 5.8)


def s16_exp_to_next(level: int) -> int:
    """Exact mirror of systems/CORE_MECHANICS_SPEC.md §1 EXP curve."""
    L = max(1, int(level))
    return round(120 * (L ** 1.85))


# =====================================================================
# 模組一：全局第一性原理公理配置 (Single Source of Truth — v7.3 Gold)
# =====================================================================
@dataclass(frozen=True)
class AceCoreAxiomsV73:
    schema_version: str = "7.3.0-aincrad-gold-master"
    profile: str = "s16_default"  # "s16_default" | "ace_v7_3_alt"
    currency_unit: str = "Col"
    fps: int = 60
    max_player_level: int = 135
    free_stat_points_enabled: bool = False
    stat_points_per_level: int = 3
    s16_base_str: int = 10
    s16_base_agi: int = 10
    s16_str_per_level: float = 1.5
    s16_agi_per_level: float = 1.5
    s16_str_req_per_kg_per_act: int = 6

    # 1. 角色生命、雙維成長與跨級動態護甲公理
    #    s16_default 使用 s16_hp_max(L)（Lv.1=342, Lv.78=14,500）
    #    ace_v7_3_alt 使用 hp_base + hp_linear*L + hp_quad*L^2（Lv.78=14,422）
    use_s16_hp_formula: bool = True
    use_s16_exp_formula: bool = True
    use_s16_enhance_cap: bool = True
    hp_base: float = 260.0
    hp_linear: float = 24.0
    hp_quad: float = 2.02
    heavy_passive_hp_bonus: float = 1.12

    atk_base_const: float = 10.0
    atk_str_linear: float = 1.55
    atk_lv_quad: float = 0.042
    wpn_str_base_floor: float = 0.85
    wpn_raw_bare_ratio: float = 1.95
    str_toughness_dr_per_pt: float = 0.00014
    str_toughness_dr_cap: float = 0.08

    agi_crit_base: float = 0.05
    agi_crit_per_pt: float = 0.00072
    agi_crit_cap: float = 0.35
    crit_dmg_mult: float = 1.55
    agi_delay_cut_per_pt: float = 0.00075
    agi_delay_cut_cap: float = 0.28
    agi_evasion_per_pt: float = 0.00068
    agi_evasion_cap: float = 0.26

    k_base: float = 50.0
    k_linear: float = 9.0
    k_quad: float = 0.65
    dr_base_cap: float = 0.75
    dr_overlevel_max_cap: float = 0.96
    dr_overlevel_slope_per_lv: float = 0.006
    dr_agi_rapier: float = 0.26
    dr_bal_swordsman: float = 0.42
    dr_str_guardian: float = 0.62
    dr_mob: float = 0.24
    dr_boss: float = 0.42

    # 2. 戰鬥治療（Battle Healing）被動公理
    battle_healing_unlock_lv: int = 25
    battle_healing_base_hps: float = 8.0
    battle_healing_lv_slope: float = 1.00

    # 3. 鐵匠鋪強化槽與四維強化收益 (S銳利 / Q輕巧 / D堅固 / H重擊)
    up_sharpness_atk_pct: float = 0.022
    up_quickness_spd_pct: float = 0.008
    up_durability_max_pct: float = 0.045
    up_heavy_stagger_pct: float = 0.030
    s16_enhance_level_cap: int = 10
    s16_enhance_level_cap_special: int = 15
    max_normal_weapon_slots: int = 48
    la_bonus_upgrade_slots: int = 2
    max_ingot_slot_restores: int = 5
    catalyst_safe_threshold_slot: int = 30
    forge_decay_rate: float = 0.0115
    forge_min_prob: float = 0.42

    # 4. 60FPS 劍技連攜與體術橋接公理
    just_frame_window_f: int = 8
    same_wpn_connect_cut_ratio: float = 0.40
    cross_bridge_connect_cut_ratio: float = 0.65
    martial_bridge_cd_sec: float = 6.0
    no_roll_cancel_threshold_f: int = 70
    # s16_default 遵循 S16 post_motion_floor_ms = 400ms (24F @ 60Hz)
    min_delay_floor_frames: int = 24

    # 5. 原生 60Hz 道具前搖、仇恨衰減與 Switch 防風箏公理
    potion_uncork_frames: int = 45
    antidote_throw_frames: int = 18
    crystal_cast_frames: int = 0
    potion_drinking_vuln_mult: float = 1.25
    aggro_decay_per_sec: float = 0.97
    potion_fixed_aggro_ratio: float = 0.38
    potion_flash_half_life_sec: float = 1.00
    red_hp_aggro_mult: float = 1.40
    immobilized_aggro_mult: float = 1.55
    switch_base_cloak_sec: float = 2.8
    switch_control_buffer_sec: float = 0.8
    switch_taunt_lead_bonus: float = 1.15
    personal_switch_cd_sec: float = 10.0
    switch_retreat_lock_sec: float = 4.0

    # 6. 異常耐受、頭目動態韌性 Poise、狂暴與死亡遺產公理
    ailment_adapt_step: float = 0.45
    ailment_adapt_cap: float = 2.80
    poise_base: float = 180.0
    poise_lv_slope: float = 4.5
    poise_raid_exp: float = 0.85
    poise_adapt_step: float = 0.35
    poise_adapt_cap: float = 2.50
    poise_exposed_duration_sec: float = 3.5
    poise_decay_per_sec: float = 12.0
    revive_shatter_window_sec: float = 10.0
    boss_enrage_hp_ratio: float = 0.15
    boss_enrage_atk_mult: float = 1.28

    la_combo_lock_window_sec: float = 0.80
    la_min_contrib_ratio: float = 0.65
    la_min_duty_ratio: float = 0.40
    raid_rare_gear_drop_count: int = 2
    unique_echo_power_ratio: float = 0.88
    origin_inactivity_days: int = 7
    legacy_proficiency_retain_ratio: float = 0.60

    midboss_ttk_sec: float = 110.0
    floor_boss_ttk_sec: float = 240.0


def build_axioms_for_profile(
    profile: str = "s16_default",
    s16_rules_path: Optional[Path] = None,
) -> AceCoreAxiomsV73:
    """Create axioms aligned with S16 rules or the original v7.3 alt preset."""
    if profile == "ace_v7_3_alt":
        return AceCoreAxiomsV73(
            profile="ace_v7_3_alt",
            currency_unit="Col",
            max_player_level=130,
            free_stat_points_enabled=True,
            use_s16_hp_formula=False,
            use_s16_exp_formula=False,
            use_s16_enhance_cap=False,
            min_delay_floor_frames=8,
        )
    if profile != "s16_default":
        raise ValueError(f"Unknown profile: {profile!r} (expected 's16_default' or 'ace_v7_3_alt')")

    rules = load_s16_rules(s16_rules_path)
    attrs = rules["attributes"]
    atk_spd = rules["attack_speed"]
    enh = rules["enhance"]
    floor_frames = math.ceil((atk_spd["post_motion_floor_ms"] / 1000.0) * 60)
    return AceCoreAxiomsV73(
        profile="s16_default",
        currency_unit="Col",
        max_player_level=int(attrs["level_cap"]),
        free_stat_points_enabled=False,
        s16_base_str=int(attrs["base_str"]),
        s16_base_agi=int(attrs["base_agi"]),
        s16_str_per_level=float(attrs["str_per_level"]),
        s16_agi_per_level=float(attrs["agi_per_level"]),
        s16_str_req_per_kg_per_act=int(atk_spd["str_req_per_kg_per_act"]),
        use_s16_hp_formula=True,
        use_s16_exp_formula=True,
        use_s16_enhance_cap=True,
        s16_enhance_level_cap=int(enh["level_cap"]),
        s16_enhance_level_cap_special=int(enh["level_cap_special"]),
        min_delay_floor_frames=floor_frames,
    )


# 武器樹力量補正係數與重裝門檻倍率：(中文名, STR 補正係數 gamma, 推薦力量配比門檻)
WEAPON_TREE_SCALING: Dict[str, Tuple[str, float, float]] = {
    "RAPIER": ("細劍", 0.12, 0.25),
    "ONE_HAND_SWORD": ("單手直劍", 0.22, 0.35),
    "DUAL_BLADES": ("二刀流", 0.24, 0.38),
    "POLEARM": ("長柄槍", 0.26, 0.42),
    "MARTIAL_ARTS": ("體術格鬥", 0.28, 0.35),
    "WARHAMMER": ("單手戰錘", 0.36, 0.56),
    "TWO_HAND_AXE": ("雙手巨斧", 0.40, 0.62),
}

# s16_default 代表性武器重量 (kg)，用於對齊 S16 attack_speed.str_req_per_kg_per_act 門檻
WEAPON_TREE_WEIGHT_KG: Dict[str, float] = {
    "RAPIER": 0.9,
    "ONE_HAND_SWORD": 1.45,
    "DUAL_BLADES": 2.5,
    "POLEARM": 2.6,
    "MARTIAL_ARTS": 0.0,
    "WARHAMMER": 2.6,
    "TWO_HAND_AXE": 2.9,
}

# 六大怪物生態：(生態ID, 斬擊乘區, 突刺乘區, 打擊乘區, 常態衝擊重量, 狂暴衝擊重量, 主導異常)
ECOLOGY_TEMPLATES: List[Tuple[str, float, float, float, int, int, str]] = [
    ("BEAST_KOBOLD", 1.30, 1.05, 0.85, 5, 7, "BLEED"),
    ("TAURUS_BRUTE", 1.05, 1.30, 0.90, 8, 9, "STUN"),
    ("INSECT_CHITIN", 0.60, 1.25, 1.30, 6, 7, "PARALYSIS"),
    ("GOLEM_MINERAL", 0.45, 0.50, 1.45, 9, 10, "STUN"),
    ("UNDEAD_REAPER", 0.55, 0.45, 1.40, 7, 9, "DEADLY_POISON"),
    ("DEMON_GENERAL", 1.10, 1.15, 1.05, 9, 10, "BLEED"),
]


# =====================================================================
# 模組二：四維異常狀態表、35 招七流派 60FPS 劍技庫 與 十大獨特技能表
# =====================================================================
@dataclass(frozen=True)
class AilmentSpecV73:
    ailment_id: str
    s16_status_id: str
    name_cn: str
    base_threshold: int
    lv_growth: float
    str_resist_weight: float
    agi_resist_weight: float
    decay_per_sec: float
    active_duration_sec: float
    menu_locked: int
    action_disabled: int
    true_hp_drain_pct_per_sec: float
    incoming_dmg_vuln_mult: float


AILMENTS_DB: Dict[str, AilmentSpecV73] = {
    a.ailment_id: a
    for a in [
        AilmentSpecV73(
            "PARALYSIS", "paralysis", "神經麻痺", 100, 2.4, 0.15, 0.45, 6.0, 5.0,
            menu_locked=1, action_disabled=1, true_hp_drain_pct_per_sec=0.000, incoming_dmg_vuln_mult=1.20,
        ),
        AilmentSpecV73(
            "STUN", "fear_stun", "震盪眩暈", 115, 2.8, 0.50, 0.10, 9.0, 3.5,
            menu_locked=1, action_disabled=1, true_hp_drain_pct_per_sec=0.000, incoming_dmg_vuln_mult=1.25,
        ),
        AilmentSpecV73(
            "DEADLY_POISON", "poison", "腐心猛毒", 120, 2.5, 0.25, 0.35, 5.0, 8.0,
            menu_locked=0, action_disabled=0, true_hp_drain_pct_per_sec=0.035, incoming_dmg_vuln_mult=1.05,
        ),
        AilmentSpecV73(
            "BLEED", "bleed", "動脈出血", 105, 2.3, 0.40, 0.20, 7.0, 6.0,
            menu_locked=0, action_disabled=0, true_hp_drain_pct_per_sec=0.028, incoming_dmg_vuln_mult=1.10,
        ),
    ]
}


@dataclass(frozen=True)
class SwordSkillSpecV73:
    ss_id: str
    weapon_tree: str
    tier: str
    branch_track: str
    name_cn: str
    unlock_floor: int
    unlock_prof: int
    phys_attr: str
    hits: int
    dmg_mult: float
    recast_cd_sec: float
    startup_f: int
    active_f: int
    base_delay_f: int
    start_stance: str
    end_stance: str
    stagger_val: int
    durability_cost: int
    armor_pen_pct: float
    aggro_mult: float
    ailment_type: str
    ailment_buildup: int


SWORD_SKILLS_DB: Dict[str, SwordSkillSpecV73] = {
    s.ss_id: s
    for s in [
        # 1. 單手直劍 (11招)
        SwordSkillSpecV73("SS_1H_01_SLANT", "ONE_HAND_SWORD", "T1", "A_CONNECT", "斜斬", 1, 10, "SLASH", 1, 1.75, 2.5, 8, 14, 18, "RIGHT", "LOW", 12, 1, 0.00, 1.00, "NONE", 0),
        SwordSkillSpecV73("SS_1H_02_VERTICAL", "ONE_HAND_SWORD", "T1", "B_TACTICAL", "垂直斬", 1, 30, "SLASH", 1, 1.90, 3.0, 10, 16, 22, "HIGH", "LOW", 18, 1, 0.00, 1.15, "STUN", 12),
        SwordSkillSpecV73("SS_1H_03_RAGE_SPIKE", "ONE_HAND_SWORD", "T1", "A_CONNECT", "憤怒刺擊", 3, 80, "PIERCE", 1, 2.05, 4.5, 10, 18, 24, "LOW", "THRUST", 14, 1, 0.05, 1.05, "NONE", 0),
        SwordSkillSpecV73("SS_1H_04_VERTICAL_ARC", "ONE_HAND_SWORD", "T2", "A_CONNECT", "垂直弧形斬", 10, 160, "SLASH", 2, 2.45, 5.5, 11, 26, 30, "LOW", "HIGH", 20, 2, 0.00, 1.10, "NONE", 0),
        SwordSkillSpecV73("SS_1H_05_SONIC_LEAP", "ONE_HAND_SWORD", "T2", "B_TACTICAL", "音速衝擊", 15, 240, "SLASH", 1, 2.70, 8.0, 14, 24, 36, "HIGH", "LOW", 32, 2, 0.10, 1.35, "STUN", 18),
        SwordSkillSpecV73("SS_1H_06_SPINNING_SHIELD", "ONE_HAND_SWORD", "T2", "B_TACTICAL", "旋轉盾", 25, 320, "SLASH", 2, 1.60, 12.0, 6, 36, 20, "LEFT", "RIGHT", 25, 3, 0.00, 3.20, "STUN", 15),
        SwordSkillSpecV73("SS_1H_07_SHARP_NAIL", "ONE_HAND_SWORD", "T3", "A_CONNECT", "銳爪", 32, 400, "SLASH", 3, 3.30, 7.5, 12, 42, 42, "RIGHT", "LEFT", 28, 3, 0.00, 1.20, "BLEED", 22),
        SwordSkillSpecV73("SS_1H_08_HORIZ_SQUARE", "ONE_HAND_SWORD", "T3", "C_BURST", "水平四方斬", 42, 520, "SLASH", 4, 3.90, 9.0, 14, 54, 52, "LEFT", "RIGHT", 36, 4, 0.05, 1.25, "NONE", 0),
        SwordSkillSpecV73("SS_1H_09_VORPAL_STRIKE", "ONE_HAND_SWORD", "T4", "B_TACTICAL", "奪命擊", 60, 680, "PIERCE", 1, 5.40, 14.0, 22, 16, 78, "THRUST", "THRUST", 55, 6, 0.25, 1.55, "BLEED", 30),
        SwordSkillSpecV73("SS_1H_10_HOWLING_OCTAVE", "ONE_HAND_SWORD", "T4", "C_BURST", "咆哮八音符", 72, 800, "SLASH", 8, 7.20, 18.0, 16, 96, 88, "LOW", "HIGH", 62, 8, 0.10, 1.50, "BLEED", 35),
        SwordSkillSpecV73("SS_1H_11_NOVA_ASCENSION", "ONE_HAND_SWORD", "T5", "C_BURST", "新星升天", 88, 950, "SLASH", 10, 9.80, 24.0, 18, 120, 105, "HIGH", "THRUST", 85, 10, 0.15, 1.65, "BLEED", 45),
        # 2. 細劍 (10招)
        SwordSkillSpecV73("SS_RP_01_LINEAR", "RAPIER", "T1", "A_CONNECT", "線性攻擊", 1, 10, "PIERCE", 1, 1.70, 2.0, 5, 10, 13, "THRUST", "THRUST", 10, 2, 0.05, 0.90, "NONE", 0),
        SwordSkillSpecV73("SS_RP_02_PARALLEL_STING", "RAPIER", "T1", "A_CONNECT", "平行刺擊", 5, 90, "PIERCE", 2, 2.25, 3.5, 6, 18, 18, "THRUST", "LEFT", 14, 2, 0.08, 0.95, "BLEED", 14),
        SwordSkillSpecV73("SS_RP_03_SWEEP", "RAPIER", "T2", "B_TACTICAL", "流擊斬", 12, 180, "SLASH", 1, 1.95, 7.0, 4, 16, 16, "LEFT", "RIGHT", 28, 3, 0.00, 0.85, "NONE", 0),
        SwordSkillSpecV73("SS_RP_04_SHOOTING_STAR", "RAPIER", "T2", "B_TACTICAL", "流星", 20, 280, "PIERCE", 1, 2.60, 6.5, 8, 16, 26, "RIGHT", "THRUST", 22, 3, 0.10, 1.10, "NONE", 0),
        SwordSkillSpecV73("SS_RP_05_TRIANGULAR", "RAPIER", "T3", "A_CONNECT", "三角刺擊", 35, 420, "PIERCE", 3, 3.20, 6.0, 8, 30, 28, "LEFT", "THRUST", 24, 4, 0.08, 1.05, "BLEED", 20),
        SwordSkillSpecV73("SS_RP_06_QUADRUPLE_PAIN", "RAPIER", "T3", "B_TACTICAL", "四重痛楚", 48, 560, "PIERCE", 4, 4.05, 8.5, 9, 40, 36, "THRUST", "LOW", 40, 5, 0.12, 1.20, "PARALYSIS", 28),
        SwordSkillSpecV73("SS_RP_07_FLASH_PENETRATOR", "RAPIER", "T4", "B_TACTICAL", "閃光穿刺", 62, 700, "PIERCE", 1, 5.10, 13.0, 15, 12, 56, "LOW", "THRUST", 46, 8, 0.30, 1.35, "STUN", 25),
        SwordSkillSpecV73("SS_RP_08_CRUCIFIXION", "RAPIER", "T4", "C_BURST", "十字苦刑", 70, 780, "PIERCE", 6, 6.10, 15.0, 10, 64, 58, "THRUST", "HIGH", 52, 9, 0.15, 1.30, "BLEED", 30),
        SwordSkillSpecV73("SS_RP_09_STAR_SPLASH", "RAPIER", "T4", "C_BURST", "星屑飛濺", 75, 860, "PIERCE", 8, 7.80, 17.0, 11, 78, 64, "HIGH", "THRUST", 60, 12, 0.18, 1.40, "BLEED", 35),
        SwordSkillSpecV73("SS_RP_10_MOTHERS_ROSARIO", "RAPIER", "T5", "C_BURST", "聖母聖詠", 95, 980, "PIERCE", 11, 12.60, 26.0, 12, 116, 80, "THRUST", "HIGH", 92, 18, 0.25, 1.60, "BLEED", 50),
        # 3. 二刀流 (6招)
        SwordSkillSpecV73("SS_DB_01_DOUBLE_CIRCULAR", "DUAL_BLADES", "T3", "A_CONNECT", "雙重扇形斬", 50, 10, "SLASH", 2, 3.10, 5.0, 9, 22, 26, "FLOW", "HIGH", 26, 4, 0.08, 1.25, "BLEED", 18),
        SwordSkillSpecV73("SS_DB_02_CROSS_BLOCK", "DUAL_BLADES", "T3", "B_TACTICAL", "十字格擋", 50, 150, "SLASH", 1, 2.40, 10.0, 3, 30, 20, "FLOW", "LEFT", 42, 6, 0.00, 2.40, "STUN", 25),
        SwordSkillSpecV73("SS_DB_03_END_REVOLVER", "DUAL_BLADES", "T4", "A_CONNECT", "終結迴旋斬", 58, 350, "SLASH", 6, 5.20, 11.0, 12, 52, 54, "LEFT", "FLOW", 45, 8, 0.10, 1.35, "BLEED", 28),
        SwordSkillSpecV73("SS_DB_04_NIGHTMARE_RAIN", "DUAL_BLADES", "T4", "B_TACTICAL", "夢魘落雨斬", 66, 580, "SLASH", 12, 8.90, 16.0, 14, 108, 96, "HIGH", "LOW", 75, 14, 0.15, 1.55, "BLEED", 40),
        SwordSkillSpecV73("SS_DB_05_STARBURST_STREAM", "DUAL_BLADES", "T4", "C_BURST", "星爆氣流斬", 74, 780, "SLASH", 16, 11.80, 22.0, 16, 168, 156, "LOW", "FLOW", 95, 18, 0.18, 1.70, "BLEED", 55),
        SwordSkillSpecV73("SS_DB_06_THE_ECLIPSE", "DUAL_BLADES", "T5", "C_BURST", "日蝕", 85, 960, "SLASH", 27, 14.80, 30.0, 20, 216, 186, "FLOW", "THRUST", 125, 24, 0.22, 1.95, "BLEED", 70),
        # 4. 雙手巨斧 / 戰錘 / 長柄槍 / 體術橋接技 (8招)
        SwordSkillSpecV73("SS_AX_01_WHIRLWIND", "TWO_HAND_AXE", "T2", "A_CONNECT", "巨斧·旋風斬", 10, 120, "SLASH", 2, 2.85, 7.0, 18, 28, 38, "LEFT", "RIGHT", 44, 3, 0.12, 1.40, "BLEED", 20),
        SwordSkillSpecV73("SS_AX_02_GUILLOTINE", "TWO_HAND_AXE", "T4", "B_TACTICAL", "巨斧·斷頭台", 50, 620, "BLUNT", 1, 6.30, 15.0, 26, 20, 82, "HIGH", "LOW", 88, 7, 0.30, 1.75, "STUN", 45),
        SwordSkillSpecV73("SS_HM_01_IRON_CRASH", "WARHAMMER", "T1", "A_CONNECT", "戰錘·碎岩擊", 1, 20, "BLUNT", 1, 2.15, 4.0, 14, 18, 28, "HIGH", "LOW", 36, 2, 0.18, 1.30, "STUN", 25),
        SwordSkillSpecV73("SS_HM_02_METEOR_FALL", "WARHAMMER", "T4", "C_BURST", "戰錘·隕星墜", 60, 700, "BLUNT", 3, 7.60, 17.0, 22, 48, 86, "LOW", "LOW", 98, 8, 0.35, 1.80, "STUN", 55),
        SwordSkillSpecV73("SS_PL_01_SPIRAL_LANCE", "POLEARM", "T2", "A_CONNECT", "長槍·螺旋突", 8, 110, "PIERCE", 2, 2.55, 5.5, 11, 24, 28, "THRUST", "LEFT", 28, 2, 0.15, 1.15, "NONE", 0),
        SwordSkillSpecV73("SS_PL_02_GRAND_CROSS", "POLEARM", "T3", "B_TACTICAL", "長槍·大十字封截", 38, 450, "SLASH", 2, 3.65, 9.5, 13, 34, 40, "LEFT", "RIGHT", 48, 4, 0.12, 1.65, "STUN", 30),
        SwordSkillSpecV73("SS_MA_01_FLASH_KICK", "MARTIAL_ARTS", "T1", "A_CONNECT", "體術·閃踢橋接", 2, 50, "BLUNT", 1, 1.45, 6.0, 5, 10, 8, "LOW", "RIGHT", 22, 0, 0.10, 1.05, "STUN", 20),
        SwordSkillSpecV73("SS_MA_02_METEOR_BREAK", "MARTIAL_ARTS", "T3", "B_TACTICAL", "體術·流星碎破", 30, 380, "BLUNT", 3, 3.40, 9.0, 8, 28, 22, "LEFT", "LOW", 45, 0, 0.25, 1.25, "STUN", 35),
    ]
}


@dataclass(frozen=True)
class UniqueSkillSpecV73:
    skill_id: str
    name_cn: str
    canon_status: str  # "canon" | "project_expansion"
    min_floor: int
    origin_holder_cap: int
    echo_trial_unlockable: int
    trigger_telemetry_rule: str
    weapon_weight_class: int
    phys_attr: str
    main_wpn_scale: float
    off_wpn_scale: float
    bare_scale: float
    armor_pen_pct: float
    base_dr: float
    dr_cap: float
    evasion_pct: float
    ult_mult: float
    ult_window_sec: float
    durability_burn_mult: float
    aggro_role_mult: float


UNIQUE_SKILLS_DB: Dict[str, UniqueSkillSpecV73] = {
    u.skill_id: u
    for u in [
        UniqueSkillSpecV73("US_01_DUAL_BLADES", "二刀流", "canon", 50, 1, 1, "MAX_REACTION_SPEED_AND_JUST_PARRY_RANK_1", 5, "SLASH", 1.00, 0.28, 1.05, 0.08, 0.24, 0.75, 0.22, 14.8, 6.7, 2.10, 1.45),
        UniqueSkillSpecV73("US_02_HOLY_SWORD", "神聖劍", "canon", 50, 1, 1, "MAX_RAID_MITIGATED_DAMAGE_AND_ZERO_DEATH_LEAD", 9, "HYBRID", 0.95, 0.42, 1.08, 0.10, 0.68, 0.82, 0.05, 9.2, 3.5, 0.85, 2.60),
        UniqueSkillSpecV73("US_03_BATTOUJUTSU", "拔刀術", "project_expansion", 55, 1, 1, "FIRST_FRAME_COUNTER_SLASH_STREAK_100", 4, "SLASH", 1.12, 0.00, 1.05, 0.25, 0.28, 0.75, 0.18, 13.2, 3.6, 1.65, 1.30),
        UniqueSkillSpecV73("US_04_INFINITE_SPEAR", "無限槍", "project_expansion", 60, 1, 1, "MULTI_TARGET_ZONE_CONTROL_RANK_1", 6, "PIERCE", 1.06, 0.00, 1.02, 0.15, 0.40, 0.75, 0.32, 11.4, 4.9, 1.20, 1.15),
        UniqueSkillSpecV73("US_05_SHURIKENJUTSU", "手裡劍術", "project_expansion", 60, 1, 1, "LONG_RANGE_WEAKSPOT_INTERCEPT_RANK_1", 2, "PIERCE", 0.92, 0.15, 1.04, 0.05, 0.22, 0.75, 0.58, 10.2, 3.35, 1.80, 0.80),
        UniqueSkillSpecV73("US_06_DARKNESS_BLADE", "暗黑劍", "project_expansion", 55, 1, 1, "LOW_HP_BERSERK_UPTIME_AND_SOLO_ELITE_KILLS", 3, "PIERCE", 1.05, 0.18, 1.08, 0.28, 0.20, 0.65, 0.26, 13.5, 4.6, 1.50, 1.65),
        UniqueSkillSpecV73("US_07_KAISHINGEKI", "會心擊", "project_expansion", 65, 1, 1, "MAX_SINGLE_HIT_ARMOR_SHATTER_RANK_1", 8, "BLUNT", 1.15, 0.00, 1.06, 0.35, 0.44, 0.75, 0.10, 13.0, 5.7, 1.40, 1.35),
        UniqueSkillSpecV73("US_08_FLASH_RAPIER", "電光細劍", "project_expansion", 70, 1, 1, "HIGHEST_APM_THRUST_ACCURACY_RANK_1", 2, "PIERCE", 1.02, 0.00, 1.06, 0.18, 0.25, 0.75, 0.30, 12.6, 3.3, 2.35, 1.25),
        UniqueSkillSpecV73("US_09_TITAN_GREATSWORD", "巨神剛劍", "project_expansion", 75, 1, 1, "HEAVY_WEAPON_BOSS_CLASH_WINS_RANK_1", 9, "HYBRID", 1.22, 0.00, 1.08, 0.22, 0.52, 0.75, 0.00, 13.8, 6.3, 1.15, 1.55),
        UniqueSkillSpecV73("US_10_MARTIAL_GOD", "鬥神體術", "project_expansion", 70, 1, 1, "UNARMED_MEDITATION_1000_SOLO_TRIAL", 10, "BLUNT", 0.00, 0.00, 3.15, 0.40, 0.36, 0.75, 0.28, 11.8, 3.7, 0.00, 1.20),
    ]
}


def build_ailments_for_profile(
    profile: str,
    s16_rules_path: Optional[Path] = None,
) -> Dict[str, AilmentSpecV73]:
    """Return active ailment specs: S16 durations/tick rates for s16_default, v7.3 alt specs otherwise."""
    if profile != "s16_default":
        return dict(AILMENTS_DB)
    rules = load_s16_rules(s16_rules_path)
    s16_map = {eff["id"]: eff for eff in rules.get("status_effects", [])}
    out: Dict[str, AilmentSpecV73] = {}
    for aid, spec in AILMENTS_DB.items():
        s16_eff = s16_map.get(spec.s16_status_id)
        if not s16_eff:
            out[aid] = spec
            continue
        dur = float(s16_eff["duration_s"]) if s16_eff.get("duration_s") is not None else spec.active_duration_sec
        drain = abs(float(s16_eff.get("hp_per_tick_ratio", 0.0)))
        out[aid] = AilmentSpecV73(
            ailment_id=spec.ailment_id,
            s16_status_id=spec.s16_status_id,
            name_cn=spec.name_cn,
            base_threshold=spec.base_threshold,
            lv_growth=spec.lv_growth,
            str_resist_weight=spec.str_resist_weight,
            agi_resist_weight=spec.agi_resist_weight,
            decay_per_sec=spec.decay_per_sec,
            active_duration_sec=dur,
            menu_locked=spec.menu_locked,
            action_disabled=spec.action_disabled,
            true_hp_drain_pct_per_sec=drain,
            incoming_dmg_vuln_mult=spec.incoming_dmg_vuln_mult,
        )
    return out


# =====================================================================
# 模組三：60Hz 核芯控制器（仇恨 Switch + Boss Poise + 異常/10s 聖晶石 + PRD/LA）
# =====================================================================
class DynamicAggroSwitchEngineV73:
    """尺度不變喝藥嘲諷半衰期 + 10s Switch 冷卻 + 4s 退後重整鎖（防四角輪換溜怪環）。"""

    def __init__(self, ax: AceCoreAxiomsV73):
        self.ax = ax
        self.raw_hate: Dict[str, float] = {}
        self.cloak_timer: Dict[str, float] = {}
        self.potion_threat_flash: Dict[str, float] = {}
        self.personal_switch_cd: Dict[str, float] = {}
        self.retreat_reentry_lock: Dict[str, float] = {}

    def register_combatant(self, actor_id: str, initial_hate: float = 10.0) -> None:
        self.raw_hate[actor_id] = initial_hate
        self.cloak_timer[actor_id] = 0.0
        self.potion_threat_flash[actor_id] = 0.0
        self.personal_switch_cd[actor_id] = 0.0
        self.retreat_reentry_lock[actor_id] = 0.0

    def step_time(self, dt_sec: float) -> None:
        decay = self.ax.aggro_decay_per_sec ** dt_sec
        flash_decay = 0.5 ** (dt_sec / self.ax.potion_flash_half_life_sec)
        for aid in self.raw_hate:
            self.raw_hate[aid] *= decay
            self.cloak_timer[aid] = max(0.0, self.cloak_timer[aid] - dt_sec)
            self.potion_threat_flash[aid] *= flash_decay
            if self.potion_threat_flash[aid] < 1.0:
                self.potion_threat_flash[aid] = 0.0
            self.personal_switch_cd[aid] = max(0.0, self.personal_switch_cd[aid] - dt_sec)
            self.retreat_reentry_lock[aid] = max(0.0, self.retreat_reentry_lock[aid] - dt_sec)

    def add_skill_aggro(self, actor_id: str, actual_dmg: float, skill_aggro_mult: float, role_mult: float = 1.0) -> None:
        self.raw_hate[actor_id] = self.raw_hate.get(actor_id, 0.0) + actual_dmg * skill_aggro_mult * role_mult

    def add_potion_aggro(self, actor_id: str, max_hp: int) -> None:
        spike = max_hp * self.ax.potion_fixed_aggro_ratio
        self.raw_hate[actor_id] = self.raw_hate.get(actor_id, 0.0) + spike * 0.50
        self.potion_threat_flash[actor_id] = self.potion_threat_flash.get(actor_id, 0.0) + spike * 0.50

    def select_boss_target(self, party_states: Dict[str, Dict]) -> Tuple[Optional[str], float, str]:
        alive_ids = [
            pid for pid, st in party_states.items()
            if st["hp"] > 0 and st.get("life_state", "ALIVE") == "ALIVE"
        ]
        if not alive_ids:
            return None, 0.0, "PARTY_WIPED"

        uncloaked_alive = [pid for pid in alive_ids if self.cloak_timer.get(pid, 0.0) <= 0.0]
        candidates = uncloaked_alive if uncloaked_alive else alive_ids

        best_id = candidates[0]
        best_score = -1.0
        best_reason = "TOP_AGGRO"

        for pid in candidates:
            st = party_states[pid]
            base_h = self.raw_hate.get(pid, 0.0) + self.potion_threat_flash.get(pid, 0.0)
            mult = 1.0
            tags = []
            if st["hp"] / st["max_hp"] < 0.20:
                mult *= self.ax.red_hp_aggro_mult
                tags.append(f"RED_HP_{self.ax.red_hp_aggro_mult:.2f}x")
            if st.get("menu_locked", False):
                mult *= self.ax.immobilized_aggro_mult
                tags.append(f"IMMOBILIZED_{self.ax.immobilized_aggro_mult:.2f}x")
            if st.get("potion_cast_f", 0) > 0:
                mult *= 1.20
                tags.append("UNCORKING_1.20x")
            score = base_h * mult
            if score > best_score:
                best_score = score
                best_id = pid
                best_reason = "+".join(tags) if tags else "TOP_AGGRO"

        return best_id, round(best_score, 1), best_reason

    def execute_switch(
        self,
        vanguard_rescuer: str,
        retreating_ally: str,
        party_states: Dict[str, Dict],
    ) -> Tuple[bool, str]:
        if vanguard_rescuer == retreating_ally:
            return False, "Switch 不可指定自身"

        r_st = party_states.get(vanguard_rescuer)
        a_st = party_states.get(retreating_ally)
        if not r_st or not a_st:
            return False, "目標角色不存在"
        if r_st["hp"] <= 0 or r_st.get("life_state", "ALIVE") != "ALIVE":
            return False, f"[{vanguard_rescuer}] 已倒地，無法發起 Switch"
        if a_st["hp"] <= 0 or a_st.get("life_state", "ALIVE") != "ALIVE":
            return False, f"[{retreating_ally}] 已倒地，需使用還魂聖晶石而非 Switch"
        if r_st.get("action_disabled", False):
            return False, f"[{vanguard_rescuer}] 處於麻痺／眩暈強控中，無法突進救援"
        if r_st.get("locked_delay_f", 0) >= self.ax.no_roll_cancel_threshold_f:
            return False, f"[{vanguard_rescuer}] 處於 >=70F 奧義重硬直鎖死中，無法發起 Switch"

        cd_left = self.personal_switch_cd.get(vanguard_rescuer, 0.0)
        if cd_left > 0.0:
            return False, f"[{vanguard_rescuer}] 個人 Switch 冷卻中 ({cd_left:.1f}s)"

        reentry_left = self.retreat_reentry_lock.get(vanguard_rescuer, 0.0)
        if reentry_left > 0.0:
            return False, f"[{vanguard_rescuer}] 剛退下火線喘息未定 ({reentry_left:.1f}s)，禁止輪轉風箏溜怪"

        max_current = max(self.raw_hate.values()) if self.raw_hate else 100.0
        old_rescuer_h = self.raw_hate.get(vanguard_rescuer, 0.0)
        self.raw_hate[vanguard_rescuer] = max(
            max_current * self.ax.switch_taunt_lead_bonus,
            self.raw_hate.get(retreating_ally, 0.0) * 1.15,
        )
        self.raw_hate[retreating_ally] = min(old_rescuer_h, max_current * 0.45)

        timers = a_st.get("ailment_timers", {})
        rem_ctrl = max(timers.get("PARALYSIS", 0.0), timers.get("STUN", 0.0))
        eff_cloak = max(self.ax.switch_base_cloak_sec, rem_ctrl + self.ax.switch_control_buffer_sec)

        self.cloak_timer[retreating_ally] = eff_cloak
        self.potion_threat_flash[retreating_ally] = 0.0
        self.personal_switch_cd[vanguard_rescuer] = self.ax.personal_switch_cd_sec
        self.retreat_reentry_lock[retreating_ally] = self.ax.switch_retreat_lock_sec

        return (
            True,
            f"[{vanguard_rescuer}] 突進接管頭目仇恨！[{retreating_ally}] 獲 {eff_cloak:.1f}s 仇恨屏蔽罩 (附{self.ax.switch_retreat_lock_sec:.1f}s重整鎖)",
        )


class BossPoiseGaugeEngineV73:
    """隨參戰人數縮放的頭目動態韌性槽 (Poise) 與崩防暴露狀態機。"""

    def __init__(self, ax: AceCoreAxiomsV73, boss_lv: int, party_size: int):
        self.ax = ax
        self.boss_lv = boss_lv
        self.party_size = max(1, party_size)
        self.break_count: int = 0
        self.current_poise_dmg: float = 0.0
        self.exposed_timer_sec: float = 0.0

    def max_poise(self) -> float:
        base = self.ax.poise_base + self.ax.poise_lv_slope * self.boss_lv
        raid_scale = (max(1.0, self.party_size / 6.0)) ** self.ax.poise_raid_exp
        adapt = min(self.ax.poise_adapt_cap, 1.0 + self.break_count * self.ax.poise_adapt_step)
        return round(base * raid_scale * adapt, 1)

    def step_and_apply_stagger(self, added_stagger: float, dt_sec: float) -> Tuple[bool, bool]:
        just_broken = False
        if self.exposed_timer_sec > 0.0:
            self.exposed_timer_sec = max(0.0, self.exposed_timer_sec - dt_sec)
            return (self.exposed_timer_sec > 0.0), False

        if added_stagger > 0.0:
            self.current_poise_dmg += added_stagger
            if self.current_poise_dmg >= self.max_poise():
                self.current_poise_dmg = 0.0
                self.break_count += 1
                self.exposed_timer_sec = self.ax.poise_exposed_duration_sec
                just_broken = True
        else:
            self.current_poise_dmg = max(0.0, self.current_poise_dmg - self.ax.poise_decay_per_sec * dt_sec)

        return (self.exposed_timer_sec > 0.0), just_broken


class StatusAndMortalitySystemV73:
    """四維異常積蓄、真實致死毒傷、10 秒多邊形破碎復活窗與黑鐵宮遺志碑繼承控制器。"""

    def __init__(self, ax: AceCoreAxiomsV73, ailments: Optional[Dict[str, AilmentSpecV73]] = None):
        self.ax = ax
        self.ailments = ailments if ailments is not None else build_ailments_for_profile(ax.profile)

    def calc_max_threshold(self, ailment_id: str, level: int, str_pt: int, agi_pt: int, proc_count: int = 0) -> int:
        spec = self.ailments[ailment_id]
        raw = (
            spec.base_threshold
            + spec.lv_growth * level
            + spec.str_resist_weight * str_pt
            + spec.agi_resist_weight * agi_pt
        )
        adapt_mult = min(self.ax.ailment_adapt_cap, 1.0 + proc_count * self.ax.ailment_adapt_step)
        return round(raw * adapt_mult)

    def mark_downed_if_zero(self, unit_state: Dict, death_rule_mode: str = "IRONMAN_LEGACY_ECHO") -> Optional[str]:
        if unit_state["hp"] <= 0.0 and unit_state.get("life_state", "ALIVE") == "ALIVE":
            unit_state["hp"] = 0.0
            unit_state["potion_cast_f"] = 0
            unit_state["hot_remaining_sec"] = 0.0
            unit_state["hot_budget"] = 0.0
            unit_state["life_state"] = "DOWNED_REVIVABLE"
            unit_state["shatter_timer_sec"] = self.ax.revive_shatter_window_sec
            unit_state["death_rule_mode"] = death_rule_mode
            return f"HP 歸零倒地！進入 {self.ax.revive_shatter_window_sec:.0f}s 多邊形破碎倒數（需立即使用【還魂聖晶石】）"
        return None

    def try_use_revive_item(
        self,
        rescuer_state: Dict,
        target_state: Dict,
        is_crystal_invalid_zone: bool,
    ) -> Tuple[bool, str]:
        if is_crystal_invalid_zone:
            return False, "反水晶無效化禁區生效！【還魂聖晶石】無法啟動！"
        if rescuer_state["hp"] <= 0 or rescuer_state.get("menu_locked", False):
            return False, "救援者倒地或被鎖死選單，無法取出聖晶石"
        if target_state.get("life_state") != "DOWNED_REVIVABLE":
            return False, "目標不處於 10 秒可復活窗口內（已徹底化作多邊形碎片）"
        target_state["life_state"] = "ALIVE"
        target_state["hp"] = round(target_state["max_hp"] * 0.50, 1)
        target_state["shatter_timer_sec"] = 0.0
        for k in target_state.get("ailment_timers", {}):
            target_state["ailment_timers"][k] = 0.0
        target_state["menu_locked"] = False
        target_state["action_disabled"] = False
        return True, "【還魂聖晶石】於 10 秒內發動成功！靈魂重塑恢復 50% HP！"

    def throw_cleansing_bottle(self, thrower_state: Dict, target_state: Dict, cure_type: str) -> Tuple[bool, str]:
        if thrower_state["hp"] <= 0 or thrower_state.get("action_disabled", False):
            return False, "投擲者無法行動"
        timers = target_state.get("ailment_timers", {})
        if timers.get(cure_type, 0.0) <= 0.0:
            return False, "目標未處於該異常發作狀態"
        timers[cure_type] = 0.0
        target_state["menu_locked"] = any(
            timers.get(k, 0.0) > 0.0 and self.ailments[k].menu_locked for k in self.ailments
        )
        target_state["action_disabled"] = any(
            timers.get(k, 0.0) > 0.0 and self.ailments[k].action_disabled for k in self.ailments
        )
        return True, f"物理投擲解藥命中（耗時 {self.ax.antidote_throw_frames}F）！立即解除 [{self.ailments[cure_type].name_cn}]"

    def apply_buildup_and_tick(
        self,
        unit_state: Dict,
        ailment_id: Optional[str],
        added_buildup: float,
        dt_sec: float,
        death_rule_mode: str = "IRONMAN_LEGACY_ECHO",
    ) -> Optional[str]:
        life_st = unit_state.get("life_state", "ALIVE")
        if life_st == "PERMADEATH":
            return None
        if life_st == "DOWNED_REVIVABLE":
            unit_state["shatter_timer_sec"] = max(0.0, unit_state.get("shatter_timer_sec", 0.0) - dt_sec)
            if unit_state["shatter_timer_sec"] <= 0.0:
                unit_state["life_state"] = "PERMADEATH"
                if death_rule_mode == "IRONMAN_LEGACY_ECHO":
                    unit_state["legacy_vault_ready"] = True
                    return "10 秒破碎期結束，肉體永久消散！名字刻入黑鐵宮生命碑（遺物佩劍與 60% 熟練度封存待繼承）"
                return "10 秒破碎期結束，角色多邊形徹底碎裂（絕對永久死亡）！"
            return None

        gauges = unit_state.setdefault("ailment_gauges", {k: 0.0 for k in self.ailments})
        timers = unit_state.setdefault("ailment_timers", {k: 0.0 for k in self.ailments})
        procs = unit_state.setdefault("ailment_procs", {k: 0 for k in self.ailments})

        triggered_msg = None
        if ailment_id and ailment_id in self.ailments and timers[ailment_id] <= 0.0 and added_buildup > 0.0:
            gauges[ailment_id] += added_buildup
            th = self.calc_max_threshold(
                ailment_id, unit_state["level"], unit_state["str"], unit_state["agi"], procs[ailment_id]
            )
            if gauges[ailment_id] >= th:
                spec = self.ailments[ailment_id]
                gauges[ailment_id] = 0.0
                timers[ailment_id] = spec.active_duration_sec
                procs[ailment_id] += 1
                if spec.menu_locked and unit_state.get("potion_cast_f", 0) > 0:
                    unit_state["potion_cast_f"] = 0
                triggered_msg = (
                    f"【{spec.name_cn}發作】持續 {spec.active_duration_sec}s"
                    + (" [選單與水晶鎖死]" if spec.menu_locked else " [持續無視護甲扣血]")
                )

        menu_lock_flag = False
        action_disable_flag = False
        vuln_mult = 1.0

        for aid, spec in self.ailments.items():
            if timers[aid] > 0.0:
                timers[aid] = max(0.0, timers[aid] - dt_sec)
                if spec.true_hp_drain_pct_per_sec > 0.0 and dt_sec > 0.0:
                    drain = unit_state["max_hp"] * spec.true_hp_drain_pct_per_sec * dt_sec
                    unit_state["hp"] = max(0.0, unit_state["hp"] - drain)
                if spec.menu_locked:
                    menu_lock_flag = True
                if spec.action_disabled:
                    action_disable_flag = True
                vuln_mult = max(vuln_mult, spec.incoming_dmg_vuln_mult)
            elif dt_sec > 0.0:
                gauges[aid] = max(0.0, gauges[aid] - spec.decay_per_sec * dt_sec)

        unit_state["menu_locked"] = menu_lock_flag
        unit_state["action_disabled"] = action_disable_flag
        unit_state["ailment_vuln_mult"] = vuln_mult

        down_msg = self.mark_downed_if_zero(unit_state, death_rule_mode)
        return down_msg if down_msg else triggered_msg


class LootAndLastAttackEngineV73:
    """馬爾可夫精確 PRD 求解器 + 全團固定 2 件稀有裝加權池 + 雙模式防碰瓷 LA 結算器。"""

    def __init__(self, ax: AceCoreAxiomsV73):
        self.ax = ax
        self._c_cache: Dict[float, float] = {}

    def solve_prd_constant_c(self, target_prob: float) -> float:
        target_prob = round(max(0.005, min(0.99, target_prob)), 4)
        if target_prob in self._c_cache:
            return self._c_cache[target_prob]

        low, high = 0.0001, 1.0
        for _ in range(32):
            mid = (low + high) * 0.5
            survive = 1.0
            expected_n = 0.0
            n = 1
            while survive > 1e-9 and n <= 2000:
                p_n = min(1.0, n * mid)
                expected_n += n * survive * p_n
                survive *= (1.0 - p_n)
                n += 1
            if (1.0 / expected_n) < target_prob:
                low = mid
            else:
                high = mid

        c_val = round((low + high) * 0.5, 6)
        self._c_cache[target_prob] = c_val
        return c_val

    def export_loot_tiers_table(self) -> List[Dict]:
        tiers = [
            ("LOOT_T1_MATERIAL", "迷宮鍛造晶石", 0.45, "PERSONAL_PURE_PRD"),
            ("LOOT_T2_LABYRINTH_GEAR", "精良迷宮武具", 0.22, "PERSONAL_PURE_PRD"),
            ("LOOT_T3_RARE_BOSS_GEAR", "頭目稀有裝備（全團固定 2 件按貢獻加權抽取）", 0.12, "RAID_FIXED_2_WEIGHTED_ROLL"),
            ("LOOT_T4_LEGEND_INGOT", "神聖結晶礦石（可修復 1 格不可逆廢槽）", 0.05, "PERSONAL_PURE_PRD"),
            ("LOOT_LA_UNIQUE_COAT_WPN", "LA 最後一擊唯一神裝（+2 強化槽上限）", 1.00, "LAST_ATTACK_DUAL_MODE"),
        ]
        rows = []
        for tid, name, p, pool_type in tiers:
            c_val = 1.0 if p >= 1.0 else self.solve_prd_constant_c(p)
            hard_pity = 1 if c_val >= 1.0 else int((1.0 / c_val) + 0.999)
            rows.append({
                "loot_tier_id": tid,
                "tier_name_cn": name,
                "nominal_drop_rate": p,
                "prd_constant_c": c_val,
                "hard_pity_max_kills": hard_pity,
                "allocation_rule": pool_type,
            })
        return rows

    def settle_boss_raid_loot(
        self,
        floor_id: str,
        base_normal_slots: int,
        boss_max_hp: float,
        telemetry: Dict[str, Dict[str, float]],
        la_attacker_id: str,
        prd_ingot_counters: Dict[str, int],
        rng: random.Random,
        la_mode: str = "CANON_BEATER",
    ) -> Dict:
        n_players = max(1, len(telemetry))
        avg_share = 1.0 / n_players
        tot_dmg = max(boss_max_hp * 0.10, sum(v["dmg"] for v in telemetry.values()))
        tot_mit = max(boss_max_hp * 0.08, sum(v["eff_mitigated"] for v in telemetry.values()))
        tot_tact = max(80.0 * n_players, sum(v["stagger_and_switch"] for v in telemetry.values()))

        scores: Dict[str, float] = {}
        max_duty_share: Dict[str, float] = {}
        for pid, v in telemetry.items():
            d_s = v["dmg"] / tot_dmg
            m_s = v["eff_mitigated"] / tot_mit
            t_s = v["stagger_and_switch"] / tot_tact
            scores[pid] = round(0.45 * d_s + 0.30 * m_s + 0.25 * t_s, 4)
            max_duty_share[pid] = max(d_s, m_s, t_s)

        raw_sum = sum(scores.values())
        norm_scores = {pid: (sc / raw_sum if raw_sum > 0 else avg_share) for pid, sc in scores.items()}
        mvp_id = max(norm_scores, key=norm_scores.get)

        cand_sc = norm_scores.get(la_attacker_id, 0.0)
        cand_duty = max_duty_share.get(la_attacker_id, 0.0)
        cand_enrage_active = telemetry.get(la_attacker_id, {}).get("enrage_phase_actions", 0.0) >= 1.0
        passes_fair_gate = (
            cand_sc >= avg_share * self.ax.la_min_contrib_ratio
            and cand_duty >= avg_share * self.ax.la_min_duty_ratio
            and cand_enrage_active
        )

        beater_stigma_applied = False
        if la_mode == "CANON_BEATER":
            la_winner = la_attacker_id
            if passes_fair_gate:
                la_note = f"[原著模式] [{la_attacker_id}] 堂堂正正斬獲 LA 唯一神裝（綜合貢獻 {cand_sc * 100:.1f}%）"
            else:
                beater_stigma_applied = True
                la_note = (
                    f"[原著封弊者模式] [{la_attacker_id}] 低貢獻／留刀強搶尾刀，LA 神裝仍入背包，"
                    "並附加 24h【GRAY_BEATER_STIGMA 封弊者灰標】(主城藥水 +15% 溢價 / 獨行暴擊 +5%)"
                )
        else:
            if passes_fair_gate:
                la_winner = la_attacker_id
                la_note = f"[公平模式] [{la_attacker_id}] 通過雙門禁與狂暴期活躍校驗，奪得 LA 神裝"
            else:
                la_winner = mvp_id
                la_note = f"[公平防碰瓷攔截] [{la_attacker_id}] 未通過活躍／職責門禁，LA 神裝移交戰術 MVP [{mvp_id}]"

        pool_pids = list(norm_scores.keys())
        rare_winners = set()
        for _ in range(min(self.ax.raid_rare_gear_drop_count, len(pool_pids))):
            rem = [p for p in pool_pids if p not in rare_winners]
            w_sum = sum(norm_scores[p] for p in rem)
            r_pick = rng.random() * w_sum
            acc = 0.0
            picked = rem[-1]
            for p in rem:
                acc += norm_scores[p]
                if r_pick <= acc:
                    picked = p
                    break
            rare_winners.add(picked)

        c_ingot = self.solve_prd_constant_c(0.05)
        member_drops = {}
        for pid, sc in norm_scores.items():
            streak = prd_ingot_counters.get(pid, 1)
            ingot_prob = min(1.0, streak * c_ingot)
            got_ingot = rng.random() <= ingot_prob
            prd_ingot_counters[pid] = 1 if got_ingot else (streak + 1)
            rank = "S" if sc >= avg_share * 1.15 else ("A" if sc >= avg_share * 0.85 else "B")
            member_drops[pid] = {
                "tactical_rank": rank,
                "contrib_pct": round(sc * 100, 1),
                "enrage_active": bool(telemetry[pid].get("enrage_phase_actions", 0.0) >= 1.0),
                "got_raid_rare_gear": (pid in rare_winners),
                "pure_prd_ingot_prob_pct": round(ingot_prob * 100, 2),
                "got_sacred_ingot": got_ingot,
                "next_ingot_pity": prd_ingot_counters[pid],
            }

        la_cap = self.ax.s16_enhance_level_cap_special if self.ax.use_s16_enhance_cap else 50
        la_slots = min(la_cap, base_normal_slots + self.ax.la_bonus_upgrade_slots)
        return {
            "outcome": "VICTORY",
            "boss_killed": True,
            "boss_hp_remaining": 0,
            "la_mode": la_mode,
            "la_winner": la_winner,
            "beater_stigma_applied": beater_stigma_applied,
            "la_unique_reward": f"{floor_id}_LA唯一神裝（強化槽上限 {la_slots}）",
            "la_audit_note": la_note,
            "mvp_player": mvp_id,
            "member_settlement": member_drops,
        }


# =====================================================================
# 模組四：ACE-Core v7.3 總控管線與原生 60Hz 幀精確沙盒
# =====================================================================
class AceCorePipelineV73:
    def __init__(self, ax: Optional[AceCoreAxiomsV73] = None):
        self.ax = ax if ax is not None else build_axioms_for_profile("s16_default")
        self.status_sys = StatusAndMortalitySystemV73(self.ax, build_ailments_for_profile(self.ax.profile))
        self.loot_sys = LootAndLastAttackEngineV73(self.ax)
        self._forge_dp_cache: Dict[Tuple[int, int, int], float] = {}

    def player_hp_for_build(self, lv: int, is_guardian: bool = False) -> int:
        if self.ax.use_s16_hp_formula:
            base = s16_hp_max(lv)
        else:
            base = round(self.ax.hp_base + self.ax.hp_linear * lv + self.ax.hp_quad * (lv ** 2))
        return round(base * self.ax.heavy_passive_hp_bonus) if is_guardian else base

    def player_exp_to_next(self, lv: int) -> int:
        if self.ax.use_s16_exp_formula:
            return s16_exp_to_next(lv)
        exp_mob = round(25 + 8.0 * lv + 0.60 * (lv ** 2))
        return round(exp_mob * (65 + 1.35 * lv))

    def total_stat_points(self, lv: int) -> int:
        if self.ax.free_stat_points_enabled:
            return 20 + lv * self.ax.stat_points_per_level
        s_auto = self.ax.s16_base_str + math.floor(self.ax.s16_str_per_level * max(0, lv - 1))
        a_auto = self.ax.s16_base_agi + math.floor(self.ax.s16_agi_per_level * max(0, lv - 1))
        return s_auto + a_auto

    def default_stats_for_role(self, lv: int, role: str = "balanced") -> Tuple[int, int]:
        if not self.ax.free_stat_points_enabled:
            s_auto = self.ax.s16_base_str + math.floor(self.ax.s16_str_per_level * max(0, lv - 1))
            a_auto = self.ax.s16_base_agi + math.floor(self.ax.s16_agi_per_level * max(0, lv - 1))
            return s_auto, a_auto
        pts = 20 + lv * self.ax.stat_points_per_level
        if role == "striker":
            s = round(pts * 0.36)
        elif role == "guardian":
            s = round(pts * 0.78)
        else:
            s = round(pts * 0.50)
        return s, pts - s

    def bare_atk(self, lv: int, str_pt: int) -> float:
        a = self.ax
        return a.atk_base_const + a.atk_str_linear * str_pt + a.atk_lv_quad * (lv ** 2)

    def wpn_raw_base(self, lv: int, ref_str: int) -> int:
        return max(22, round(self.bare_atk(lv, ref_str) * self.ax.wpn_raw_bare_ratio))

    def recommended_level(self, idx: int, is_under: bool = False) -> int:
        lv = round(24 + 11.55 * (idx - 1)) if is_under else round(8 + 1.17 * (idx - 1))
        return min(self.ax.max_player_level, lv)

    def battle_healing_hps(self, lv: int) -> float:
        if lv < self.ax.battle_healing_unlock_lv:
            return 0.0
        return round(
            self.ax.battle_healing_base_hps
            + (lv - self.ax.battle_healing_unlock_lv) * self.ax.battle_healing_lv_slope,
            2,
        )

    def armor_k(self, lv: int) -> float:
        return self.ax.k_base + self.ax.k_linear * lv + self.ax.k_quad * (lv ** 2)

    def armor_for_dr(self, lv: int, dr: float) -> int:
        return round(self.armor_k(lv) * dr / (1.0 - dr))

    def mitigation(
        self,
        armor: int,
        attacker_lv: int,
        defender_lv: Optional[int] = None,
        base_cap: Optional[float] = None,
    ) -> float:
        if armor <= 0:
            return 0.0
        cap = self.ax.dr_base_cap if base_cap is None else base_cap
        if defender_lv is not None and defender_lv > attacker_lv:
            lv_adv = defender_lv - attacker_lv
            cap = min(self.ax.dr_overlevel_max_cap, cap + lv_adv * self.ax.dr_overlevel_slope_per_lv)
        return min(cap, armor / (armor + self.armor_k(attacker_lv)))

    def heavy_weapon_min_str_req(
        self,
        lv: int,
        weapon_tree: str = "WARHAMMER",
        floor_idx: Optional[int] = None,
        weapon_weight_kg: Optional[float] = None,
    ) -> int:
        _, _, req_share = WEAPON_TREE_SCALING.get(weapon_tree, ("單手直劍", 0.22, 0.35))
        if req_share < 0.50:
            return 0
        if self.ax.free_stat_points_enabled:
            return round(self.total_stat_points(lv) * req_share)
        # s16_default：對齊 S16 attack_speed.str_req_per_kg_per_act（按幕次與武器重量計算）
        w_kg = WEAPON_TREE_WEIGHT_KG.get(weapon_tree, 2.6) if weapon_weight_kg is None else weapon_weight_kg
        if floor_idx is not None:
            act = min(10, max(1, math.ceil(max(1, floor_idx) / 10.0)))
        else:
            act = min(10, max(1, math.ceil(max(1, lv - 7) / 12.0)))
        return round(self.ax.s16_str_req_per_kg_per_act * act * w_kg)

    def calc_combatant_sheet(
        self,
        lv: int,
        str_pt: int,
        agi_pt: int,
        wpn_crafted_base: float,
        weapon_tree: str = "ONE_HAND_SWORD",
        base_armor_dr: float = 0.42,
        q_slots: int = 0,
        floor_idx: Optional[int] = None,
        weapon_weight_kg: Optional[float] = None,
    ) -> Dict[str, float]:
        a = self.ax
        _, str_gamma, _ = WEAPON_TREE_SCALING.get(weapon_tree, ("單手直劍", 0.22, 0.35))
        min_str_req = self.heavy_weapon_min_str_req(lv, weapon_tree, floor_idx=floor_idx, weapon_weight_kg=weapon_weight_kg)
        under_str_penalty = min_str_req > 0 and str_pt < min_str_req

        b_atk = self.bare_atk(lv, str_pt)
        str_wpn_mult = a.wpn_str_base_floor + str_gamma * (str_pt / (80.0 + lv * 1.45))
        total_atk = b_atk + wpn_crafted_base * str_wpn_mult
        if under_str_penalty:
            total_atk *= 0.55

        str_dr_bonus = min(a.str_toughness_dr_cap, str_pt * a.str_toughness_dr_per_pt)
        eff_dr = min(a.dr_base_cap, base_armor_dr + str_dr_bonus)

        crit_rate = min(a.agi_crit_cap, a.agi_crit_base + agi_pt * a.agi_crit_per_pt)
        delay_cut = min(a.agi_delay_cut_cap, agi_pt * a.agi_delay_cut_per_pt + q_slots * a.up_quickness_spd_pct)
        evasion = 0.0 if under_str_penalty else min(a.agi_evasion_cap, agi_pt * a.agi_evasion_per_pt)

        crit_mult = 1.0 + crit_rate * (a.crit_dmg_mult - 1.0)
        cycle_mult = 1.0 / (0.50 + 0.50 * (1.0 - delay_cut))
        ehp_mult = 1.0 / max(0.10, (1.0 - eff_dr) * (1.0 - evasion))
        cpi = total_atk * crit_mult * cycle_mult * ehp_mult

        return {
            "total_atk": round(total_atk, 2),
            "eff_dr": round(eff_dr, 4),
            "crit_rate": round(crit_rate, 4),
            "delay_cut": round(delay_cut, 4),
            "evasion": round(evasion, 4),
            "min_str_req": min_str_req,
            "under_str_penalty": under_str_penalty,
            "cpi": cpi,
        }

    def forge_step_success_prob(self, target_plus: int) -> float:
        return round(max(self.ax.forge_min_prob, 0.99 - self.ax.forge_decay_rate * (target_plus - 1)), 4)

    def calc_expected_forge_plus(
        self,
        total_attempt_slots: int,
        extra_ingot_restores: int = 0,
        max_plus_cap: Optional[int] = None,
        is_special: bool = False,
    ) -> float:
        if max_plus_cap is None:
            if self.ax.use_s16_enhance_cap:
                cap_limit = self.ax.s16_enhance_level_cap_special if is_special else self.ax.s16_enhance_level_cap
            else:
                cap_limit = 50
        else:
            cap_limit = max_plus_cap
        max_cap = max(1, min(total_attempt_slots, cap_limit))
        key = (total_attempt_slots, extra_ingot_restores, max_cap)
        if key in self._forge_dp_cache:
            return self._forge_dp_cache[key]

        total_rolls = total_attempt_slots + min(self.ax.max_ingot_slot_restores, extra_ingot_restores)
        dp = [0.0] * (max_cap + 1)
        dp[0] = 1.0
        for _ in range(total_rolls):
            nxt = [0.0] * (max_cap + 1)
            for k in range(max_cap):
                if dp[k] <= 0.0:
                    continue
                p_succ = self.forge_step_success_prob(k + 1)
                nxt[k + 1] += dp[k] * p_succ
                nxt[k] += dp[k] * (1.0 - p_succ)
            nxt[max_cap] += dp[max_cap]
            dp = nxt

        exp_val = round(sum(k * dp[k] for k in range(max_cap + 1)), 2)
        self._forge_dp_cache[key] = exp_val
        return exp_val

    def scale_boss_hp_for_party(self, base_6p_hp: int, party_size: int) -> int:
        p = max(1, min(48, party_size))
        if p == 1:
            scale = 0.28
        elif p <= 6:
            scale = 0.28 + (p - 1) * (0.72 / 5.0)
        else:
            scale = 1.0 + (p - 6) * 0.115
        return int(round(base_6p_hp * scale, -2))

    def calc_parries_to_break(self, wpn_durability: int, wpn_weight: int, boss_impact_weight: int) -> int:
        weight_gap = max(0, boss_impact_weight - wpn_weight)
        loss_per_parry = round(14.0 * (1.0 + 0.42 * (weight_gap ** 1.35)))
        return max(1, wpn_durability // max(1, loss_per_parry))

    def build_zone_row(self, idx: int, is_under: bool = False) -> Dict:
        a = self.ax
        zone_id = f"B{idx}" if is_under else f"{idx}F"
        rec_lv = self.recommended_level(idx, is_under)
        eff_floor = min(100, idx * 10 + 5) if is_under else idx

        hp_striker = self.player_hp_for_build(rec_lv, is_guardian=False)
        hp_guardian = self.player_hp_for_build(rec_lv, is_guardian=True)
        b_str, b_agi = self.default_stats_for_role(rec_lv, "balanced")
        s_str, s_agi = self.default_stats_for_role(rec_lv, "striker")
        g_str, g_agi = self.default_stats_for_role(rec_lv, "guardian")
        heavy_min_str_req = self.heavy_weapon_min_str_req(rec_lv, "WARHAMMER", floor_idx=eff_floor)

        normal_cap = a.s16_enhance_level_cap if a.use_s16_enhance_cap else a.max_normal_weapon_slots
        special_cap = a.s16_enhance_level_cap_special if a.use_s16_enhance_cap else 50
        slots_normal = min(normal_cap, round(6 + 0.425 * (eff_floor - 1)))
        slots_la_unique = min(special_cap, slots_normal + a.la_bonus_upgrade_slots)

        exp_plus_normal = self.calc_expected_forge_plus(slots_normal, extra_ingot_restores=0, is_special=False)
        exp_plus_la_ingot = self.calc_expected_forge_plus(slots_la_unique, extra_ingot_restores=3, is_special=True)
        s_slots = round(exp_plus_normal * 0.55)
        q_slots = round(exp_plus_normal * 0.25)
        d_slots = max(0, round(exp_plus_normal) - s_slots - q_slots)

        w_raw = self.wpn_raw_base(rec_lv, b_str)
        wpn_crafted = w_raw * 1.12 * (1.0 + s_slots * a.up_sharpness_atk_pct)
        bal_sheet = self.calc_combatant_sheet(
            rec_lv, b_str, b_agi, wpn_crafted, "ONE_HAND_SWORD", a.dr_bal_swordsman, q_slots, floor_idx=eff_floor
        )
        std_atk = round(bal_sheet["total_atk"])

        if is_under and idx == 10:
            eco = ECOLOGY_TEMPLATES[4]
        elif not is_under and idx == 75:
            eco = ECOLOGY_TEMPLATES[4]
        elif not is_under and idx in (25, 50, 74, 100):
            eco = ECOLOGY_TEMPLATES[5]
        else:
            eco = ECOLOGY_TEMPLATES[(idx - 1) % len(ECOLOGY_TEMPLATES)]
        eco_id, m_slash, m_pierce, m_blunt, impact_w, enrage_impact_w, boss_ailment = eco

        boss_armor = self.armor_for_dr(rec_lv, a.dr_boss)
        eff_dr_boss = self.mitigation(round(boss_armor * 0.92), rec_lv, rec_lv)
        crit_factor = 1.0 + bal_sheet["crit_rate"] * (a.crit_dmg_mult - 1.0)
        single_dps = std_atk * (1.0 - eff_dr_boss) * 1.36 * crit_factor / (1.0 - bal_sheet["delay_cut"] * 0.35)

        midboss_hp_6p = max(16000, int(round(single_dps * 5.20 * a.midboss_ttk_sec, -2)))
        solo_midboss_hp = self.scale_boss_hp_for_party(midboss_hp_6p, 1)

        raid_players = 24 if rec_lv < 30 else (36 if rec_lv < 80 else 48)
        is_gate = (not is_under and idx in (25, 50, 75, 100)) or (is_under and idx == 10)
        floor_boss_hp_raid = max(
            65000,
            int(round(self.scale_boss_hp_for_party(midboss_hp_6p, raid_players) * (a.floor_boss_ttk_sec / a.midboss_ttk_sec), -2)),
        )
        raid_poise_init = BossPoiseGaugeEngineV73(a, rec_lv, raid_players).max_poise()

        progress = min(1.0, max(0.0, (rec_lv - 8) / 120.0))
        boss_hit_ratio = (0.18 + 0.12 * (progress ** 0.85)) * (1.12 if is_gate else 1.0)
        boss_atk = round((hp_striker * boss_hit_ratio) / (1.0 - a.dr_agi_rapier))
        mob_atk = round(boss_atk * 0.34)
        boss_guardian_ult_blocked = round(boss_atk * a.boss_enrage_atk_mult * (1.0 - a.dr_str_guardian) * 3.60 * 0.52)

        base_dur = 320 + eff_floor * 12
        rapier_dur = round(base_dur * 0.72)
        sword_dur = round(base_dur * (1.0 + d_slots * a.up_durability_max_pct))
        shield_dur = round(base_dur * 2.10 * (1.0 + d_slots * a.up_durability_max_pct))

        para_res_striker = self.status_sys.calc_max_threshold("PARALYSIS", rec_lv, s_str, s_agi)
        stun_res_guardian = self.status_sys.calc_max_threshold("STUN", rec_lv, g_str, g_agi)
        boss_ailment_per_hit = round(para_res_striker * 0.42)

        mob_col = round(15 + 5.0 * rec_lv + 0.38 * (rec_lv ** 2))
        gross_hourly_col = mob_col * 90
        potion_col_price = round(mob_col * 2.4)
        hourly_repair = round(mob_col * 8.5)
        hourly_forge_sink = round(mob_col * (24.0 + 14.0 * progress))
        total_hourly_sink = hourly_repair + potion_col_price * 9 + hourly_forge_sink

        return {
            "zone_id": zone_id,
            "zone_type": "UNDERGROUND" if is_under else "GROUND",
            "canon_status": "project_expansion" if is_under else "canon_floor_band",
            "rec_clear_lv": rec_lv,
            "ecology_id": eco_id,
            "boss_primary_ailment": boss_ailment,
            "boss_ailment_buildup_hit": boss_ailment_per_hit,
            "dmg_mult_slash": m_slash,
            "dmg_mult_pierce": m_pierce,
            "dmg_mult_blunt": m_blunt,
            "boss_impact_weight": impact_w,
            "boss_enrage_impact_weight": enrage_impact_w,
            "crystal_invalid_zone": 1 if ((not is_under and (idx >= 74 or idx in (25, 50))) or (is_under and idx >= 5)) else 0,
            "hp_striker": hp_striker,
            "hp_guardian": hp_guardian,
            "battle_healing_hps": self.battle_healing_hps(rec_lv),
            "striker_str": s_str,
            "striker_agi": s_agi,
            "guardian_str": g_str,
            "guardian_agi": g_agi,
            "heavy_wpn_min_str_req": heavy_min_str_req,
            "striker_evasion_pct": round(min(a.agi_evasion_cap, s_agi * a.agi_evasion_per_pt) * 100, 1),
            "striker_crit_pct": round(min(a.agi_crit_cap, a.agi_crit_base + s_agi * a.agi_crit_per_pt) * 100, 1),
            "striker_delay_cut_pct": round(min(a.agi_delay_cut_cap, s_agi * a.agi_delay_cut_per_pt + q_slots * a.up_quickness_spd_pct) * 100, 1),
            "striker_paralysis_threshold": para_res_striker,
            "guardian_stun_threshold": stun_res_guardian,
            "std_master_total_atk": std_atk,
            "wpn_normal_max_slots": slots_normal,
            "la_unique_weapon_slots": slots_la_unique,
            "expected_natural_plus": exp_plus_normal,
            "expected_la_ingot_plus": exp_plus_la_ingot,
            "rapier_parries_to_break_enrage": self.calc_parries_to_break(rapier_dur, 2, enrage_impact_w),
            "sword_parries_to_break_enrage": self.calc_parries_to_break(sword_dur, 5, enrage_impact_w),
            "shield_parries_to_break_enrage": self.calc_parries_to_break(shield_dur, 9, enrage_impact_w),
            "solo_midboss_hp": solo_midboss_hp,
            "midboss_hp_6p": midboss_hp_6p,
            "raid_players": raid_players,
            "floor_boss_hp_raid": floor_boss_hp_raid,
            "raid_boss_initial_poise": raid_poise_init,
            "mob_atk": mob_atk,
            "boss_atk": boss_atk,
            "boss_armor": boss_armor,
            "boss_dmg_guardian_ult_blocked": boss_guardian_ult_blocked,
            "mob_col_drop": mob_col,
            "potion_col_price": potion_col_price,
            "gross_hourly_col": gross_hourly_col,
            "hourly_total_col_sink": total_hourly_sink,
            "economy_sink_ratio": round(total_hourly_sink / max(1, gross_hourly_col), 3),
        }

    def build_connect_edges(self) -> List[Dict]:
        edges = []
        skills = list(SWORD_SKILLS_DB.values())
        grounded_stances = {"LOW", "LEFT", "RIGHT"}

        for s1 in skills:
            if s1.branch_track == "C_BURST" or s1.base_delay_f >= self.ax.no_roll_cancel_threshold_f:
                continue
            for s2 in skills:
                if s1.ss_id == s2.ss_id:
                    continue
                same_tree = s1.weapon_tree == s2.weapon_tree
                is_dual_bridge = (
                    "DUAL_BLADES" in (s1.weapon_tree, s2.weapon_tree)
                    and {s1.weapon_tree, s2.weapon_tree} <= {"ONE_HAND_SWORD", "DUAL_BLADES"}
                )
                is_martial_bridge = (s1.weapon_tree == "MARTIAL_ARTS") ^ (s2.weapon_tree == "MARTIAL_ARTS")
                if not (same_tree or is_dual_bridge or is_martial_bridge):
                    continue

                if is_dual_bridge:
                    stance_ok = (
                        s1.end_stance == s2.start_stance
                        or "FLOW" in (s1.end_stance, s2.start_stance)
                        or (s1.weapon_tree == "ONE_HAND_SWORD" and s2.weapon_tree == "DUAL_BLADES")
                    )
                    if not stance_ok:
                        continue
                    cut_ratio = self.ax.cross_bridge_connect_cut_ratio
                    conn_type = "DUAL_ALTERNATING_65PCT"
                    cd_gate = 0.0
                elif is_martial_bridge:
                    if not ((s1.end_stance in grounded_stances) and (s2.start_stance in grounded_stances)):
                        continue
                    cut_ratio = self.ax.cross_bridge_connect_cut_ratio
                    conn_type = "MARTIAL_GROUNDED_BRIDGE_65PCT"
                    cd_gate = self.ax.martial_bridge_cd_sec
                else:
                    if s1.end_stance != s2.start_stance:
                        continue
                    cut_ratio = self.ax.same_wpn_connect_cut_ratio
                    conn_type = "SAME_WEAPON_STANCE_40PCT"
                    cd_gate = 0.0

                raw_saved_f = round(s1.base_delay_f * cut_ratio)
                # 連攜後硬直不可高於起手技原始硬直（避免 400 ms 下限鉗制造成「連攜反而變慢」）
                effective_delay_f = min(
                    s1.base_delay_f,
                    max(self.ax.min_delay_floor_frames, s1.base_delay_f - raw_saved_f),
                )
                actual_saved_f = s1.base_delay_f - effective_delay_f
                clamped_by_floor = (s1.base_delay_f - raw_saved_f) < self.ax.min_delay_floor_frames
                base_delay_ms = round(s1.base_delay_f * 1000 / self.ax.fps)
                effective_delay_ms = round(effective_delay_f * 1000 / self.ax.fps)
                edges.append({
                    "from_ss_id": s1.ss_id,
                    "to_ss_id": s2.ss_id,
                    "connect_type": conn_type,
                    "just_frame_window_ms": round(self.ax.just_frame_window_f * 1000 / self.ax.fps),
                    "just_frame_window_f": self.ax.just_frame_window_f,
                    "delay_cut_ratio": cut_ratio,
                    "bridge_internal_cd_sec": cd_gate,
                    "raw_frames_saved": raw_saved_f,
                    "base_frames_saved": actual_saved_f,
                    "actual_frames_saved": actual_saved_f,
                    "actual_ms_saved": max(0, base_delay_ms - effective_delay_ms),
                    "clamped_by_floor": clamped_by_floor,
                    "effective_delay_ms": effective_delay_ms,
                    "effective_delay_f": effective_delay_f,
                    "min_unlock_floor": max(s1.unlock_floor, s2.unlock_floor),
                })
        return edges

    def build_forge_curve_50(self) -> List[Dict]:
        """導出 1~50 次強化階梯成功率、裸砸碎劍率與防碎觸媒 Col 乘數表。"""
        rows = []
        for step in range(1, 51):
            succ_p = self.forge_step_success_prob(step)
            if step <= 15:
                destroy_raw = 0.00
            elif step < self.ax.catalyst_safe_threshold_slot:
                destroy_raw = round((step - 15) * 0.012, 4)
            else:
                # 接續第 29 階 (14 * 0.012 = 0.168)，避免 29→30 階出現不連續跳躍
                destroy_raw = round(0.168 + (step - 29) * 0.022, 4)
            col_mult = round(1.0 + 0.08 * (step ** 1.48), 2)
            cat_mult = 2.20 if step >= self.ax.catalyst_safe_threshold_slot else 1.00
            rows.append({
                "attempt_slot_index": step,
                "success_prob": succ_p,
                "consumes_irreversible_attempt": 1,
                "raw_weapon_shatter_prob_if_no_catalyst": destroy_raw,
                "catalyst_prevents_shatter_only": 1 if step >= self.ax.catalyst_safe_threshold_slot else 0,
                "col_fee_mult_of_mob": col_mult,
                "anti_shatter_catalyst_cost_mult": cat_mult,
                "sacred_ingot_can_restore_failed_slot": 1,
            })
        return rows

    def build_pvp_cursor_rules(self) -> List[Dict]:
        return [
            {
                "cursor_state": "GREEN_INNOCENT",
                "canon_status": "canon",
                "trigger_condition": "遵守圈內安全區法則與正常迷宮攻略玩家",
                "town_guard_aggro": 0,
                "pvp_counter_crime_free": 1,
                "special_combat_modifier": "被橙／紅名先手攻擊時享受正當防衛免罪權",
            },
            {
                "cursor_state": "GRAY_BEATER_STIGMA",
                "canon_status": "project_expansion",
                "trigger_condition": "CANON_BEATER 模式下狂暴期划水或跨門禁強搶頭目 LA 唯一神裝（持續 24h）",
                "town_guard_aggro": 0,
                "pvp_counter_crime_free": 1,
                "special_combat_modifier": "NPC 藥水與鐵匠鋪手續費 +15%；獨行無組隊時暴擊率 +5%（封弊者孤高補正）",
            },
            {
                "cursor_state": "ORANGE_CRIMINAL",
                "canon_status": "canon",
                "trigger_condition": "圈外惡意先手攻擊綠名玩家、偷竊或強迫交易",
                "town_guard_aggro": 1,
                "pvp_counter_crime_free": 0,
                "special_combat_modifier": "嚴禁進入主城圈內（衛兵仇恨無限大）；需完成迷宮贖罪任務洗白",
            },
            {
                "cursor_state": "RED_PK_MURDERER",
                "canon_status": "canon",
                "trigger_condition": "親手或藉麻痺毒擊殺綠名玩家使其多邊形徹底破碎",
                "town_guard_aggro": 1,
                "pvp_counter_crime_free": 0,
                "special_combat_modifier": "地圖近距暴露紅名信號；對麻痺鎖選單目標背刺暴傷 +25%，被討伐陣亡必爆主武器",
            },
        ]

    def build_legacy_and_echo_rules(self) -> List[Dict]:
        return [
            {
                "subsystem": "UNIQUE_SKILL_ORIGIN_HOLDER",
                "canon_status": "project_expansion",
                "mode_key": "ORIGIN_AND_ECHO",
                "power_multiplier": 1.00,
                "population_cap": "全服唯一 (Cap=1)",
                "retention_and_transfer_rule": f"獨享金色原初稱號與 100% 被動；連續 {self.ax.origin_inactivity_days} 天未參與前線頭目戰自動流轉稱號",
            },
            {
                "subsystem": "UNIQUE_SKILL_ECHO_MASTERY",
                "canon_status": "project_expansion",
                "mode_key": "ORIGIN_AND_ECHO",
                "power_multiplier": self.ax.unique_echo_power_ratio,
                "population_cap": "個人高難試煉解鎖（不限名額）",
                "retention_and_transfer_rule": "通關 50F 並達成無傷單刷迷宮中頭目 + 500 次 Just Parry 後解鎖完整動作模組與 88% 冠位被動強度",
            },
            {
                "subsystem": "BLACK_IRON_PALACE_MONUMENT_LEGACY",
                "canon_status": "project_expansion",
                "mode_key": "IRONMAN_LEGACY_ECHO",
                "power_multiplier": self.ax.legacy_proficiency_retain_ratio,
                "population_cap": "一命鐵人賽季服陣亡角色專屬",
                "retention_and_transfer_rule": "角色肉體永久消散且名字刻入黑鐵宮生命碑橫線；後繼角色可領回 1 件綁定遺物佩劍與 60% 熟練度",
            },
        ]

    def build_integration_adapters(self) -> Dict:
        """Integration payloads for S16, S19, S20, S26, S32 shared modules."""
        s16_enh_cap = self.ax.s16_enhance_level_cap
        return {
            "S16_stats": {
                "profile": self.ax.profile,
                "uses_s16_hp_formula": self.ax.use_s16_hp_formula,
                "uses_s16_exp_formula": self.ax.use_s16_exp_formula,
                "free_stat_points_enabled": self.ax.free_stat_points_enabled,
                "level_cap": self.ax.max_player_level,
                "post_motion_floor_ms": round(self.ax.min_delay_floor_frames * 1000 / self.ax.fps),
            },
            "S19_shop": {
                "currency": self.ax.currency_unit,
                "price_source": "zones[zone_id].potion_col_price",
                "heal_crystal_price_mult": 18,
                "default_sell_ratio": 0.5,
                "beater_stigma_markup_mult": 1.15,
            },
            "S20_forge": {
                "s16_enhance_cap": s16_enh_cap,
                "s16_enhance_cap_special": self.ax.s16_enhance_level_cap_special,
                "enhance_rates_1_to_cap": [self.forge_step_success_prob(i) for i in range(1, s16_enh_cap + 1)],
                "expected_plus_by_slots": (
                    {
                        **{str(n): self.calc_expected_forge_plus(n, 0, is_special=False) for n in (4, 6, 8, 10)},
                        "12": self.calc_expected_forge_plus(12, 0, is_special=True),
                        "15": self.calc_expected_forge_plus(15, 0, is_special=True),
                    }
                    if self.ax.use_s16_enhance_cap
                    else {str(n): self.calc_expected_forge_plus(n, 0) for n in (4, 6, 8, 10, 12, 50)}
                ),
                "expected_plus_50_slot_alt_ref": self.calc_expected_forge_plus(50, 0, max_plus_cap=50),
                "on_fail_explore": "keep",
                "on_fail_ironman": "shatter",
                "ironman_shatter_starts_at_step": 16,
            },
            "S26_status": {
                "id_map": {a.ailment_id: a.s16_status_id for a in self.status_sys.ailments.values()},
                "matches_s16_durations_and_ticks": self.ax.profile == "s16_default",
                "buildup_layer_optional": True,
                "spare_last_point_for_lethal_mode": False,
            },
            "S32_feel": {
                "authoritative_time_unit": "ms",
                "just_frame_window_ms": round(self.ax.just_frame_window_f * 1000 / self.ax.fps),
                "poise_exposed_ms": round(self.ax.poise_exposed_duration_sec * 1000),
                "potion_uncork_ms": round(self.ax.potion_uncork_frames * 1000 / self.ax.fps),
                "antidote_throw_ms": round(self.ax.antidote_throw_frames * 1000 / self.ax.fps),
                "just_frame_window_f": self.ax.just_frame_window_f,
                "poise_exposed_frames": round(self.ax.poise_exposed_duration_sec * self.ax.fps),
                "potion_uncork_frames": self.ax.potion_uncork_frames,
                "antidote_throw_frames": self.ax.antidote_throw_frames,
            },
        }

    def simulate_tactical_raid_v73(
        self,
        zone: Dict,
        seed: int = 2026,
        la_mode: str = "CANON_BEATER",
        death_rule_mode: str = "IRONMAN_LEGACY_ECHO",
    ) -> Tuple[List[str], Dict]:
        """以原生 60FPS 整數幀時鐘 (1 Frame = 1/60s) 推進 4 人小隊實戰回放（最長 10,800 幀 / 180s）。"""
        rng = random.Random(seed)
        a = self.ax
        dt = 1.0 / a.fps
        aggro = DynamicAggroSwitchEngineV73(a)
        lv = zone["rec_clear_lv"]
        is_no_crystal = bool(zone["crystal_invalid_zone"])
        bh_hps = zone["battle_healing_hps"]

        party = {
            "希茲克利夫(神聖劍盾衛)": {
                "hp": float(zone["hp_guardian"]), "max_hp": zone["hp_guardian"],
                "atk": round(zone["std_master_total_atk"] * 0.94), "armor": self.armor_for_dr(lv, 0.65),
                "evasion": 0.04, "crit": 0.12, "role_aggro": 2.50, "phys": "BLUNT",
                "level": lv, "str": zone["guardian_str"], "agi": zone["guardian_agi"],
                "menu_locked": False, "action_disabled": False, "ailment_vuln_mult": 1.0,
                "potion_cast_f": 0, "hot_remaining_sec": 0.0, "locked_delay_f": 0,
                "next_action_f": 0, "life_state": "ALIVE",
            },
            "桐人(二刀流冠位)": {
                "hp": float(zone["hp_striker"]), "max_hp": zone["hp_striker"],
                "atk": round(zone["std_master_total_atk"] * 1.18), "armor": self.armor_for_dr(lv, 0.28),
                "evasion": zone["striker_evasion_pct"] / 100.0, "crit": zone["striker_crit_pct"] / 100.0,
                "role_aggro": 1.35, "phys": "SLASH",
                "level": lv, "str": zone["striker_str"], "agi": zone["striker_agi"],
                "menu_locked": False, "action_disabled": False, "ailment_vuln_mult": 1.0,
                "potion_cast_f": 0, "hot_remaining_sec": 0.0, "locked_delay_f": 0,
                "next_action_f": 0, "life_state": "ALIVE",
            },
            "亞絲娜(電光細劍)": {
                "hp": float(zone["hp_striker"]), "max_hp": zone["hp_striker"],
                "atk": round(zone["std_master_total_atk"] * 1.12), "armor": self.armor_for_dr(lv, 0.26),
                "evasion": min(0.26, zone["striker_evasion_pct"] / 100.0 + 0.03),
                "crit": zone["striker_crit_pct"] / 100.0, "role_aggro": 1.10, "phys": "PIERCE",
                "level": lv, "str": zone["striker_str"], "agi": zone["striker_agi"],
                "menu_locked": False, "action_disabled": False, "ailment_vuln_mult": 1.0,
                "potion_cast_f": 0, "hot_remaining_sec": 0.0, "locked_delay_f": 0,
                "next_action_f": 0, "life_state": "ALIVE",
            },
            "莉茲貝特(大師戰錘)": {
                "hp": float(round(zone["hp_striker"] * 1.06)), "max_hp": round(zone["hp_striker"] * 1.06),
                "atk": round(zone["std_master_total_atk"] * 1.10), "armor": self.armor_for_dr(lv, 0.46),
                "evasion": 0.10, "crit": 0.15, "role_aggro": 1.20, "phys": "BLUNT",
                "level": lv, "str": zone["guardian_str"], "agi": zone["striker_agi"],
                "menu_locked": False, "action_disabled": False, "ailment_vuln_mult": 1.0,
                "potion_cast_f": 0, "hot_remaining_sec": 0.0, "locked_delay_f": 0,
                "next_action_f": 0, "life_state": "ALIVE",
            },
        }
        telemetry = {
            pid: {"dmg": 0.0, "eff_mitigated": 0.0, "stagger_and_switch": 0.0, "enrage_phase_actions": 0.0}
            for pid in party
        }
        for pid in party:
            aggro.register_combatant(pid, initial_hate=420.0 if "盾衛" in pid else 60.0)

        boss_hp = float(self.scale_boss_hp_for_party(zone["midboss_hp_6p"], len(party)))
        boss_max_hp = boss_hp
        poise_eng = BossPoiseGaugeEngineV73(a, lv, len(party))
        boss_enraged = False
        combo_lock_holder: Optional[str] = None
        combo_lock_frames: int = 0
        la_attacker: Optional[str] = None
        outcome: str = "TIMEOUT"
        pending_cleanse_frame: Optional[int] = None
        potion_heal_cap_base = round(zone["hp_striker"] * 0.45)
        para_dur = self.status_sys.ailments["PARALYSIS"].active_duration_sec

        combat_logs: List[str] = []
        phys_map = {"SLASH": zone["dmg_mult_slash"], "PIERCE": zone["dmg_mult_pierce"], "BLUNT": zone["dmg_mult_blunt"]}
        max_frames = 180 * a.fps

        for frame in range(1, max_frames + 1):
            t_sec = frame / a.fps
            aggro.step_time(dt)
            if combo_lock_frames > 0:
                combo_lock_frames -= 1

            if not boss_enraged and (boss_hp / boss_max_hp) <= a.boss_enrage_hp_ratio:
                boss_enraged = True
                combat_logs.append(
                    f"[{t_sec:>5.2f}s | F{frame:>4d}] 頭目跌入最後 {round(a.boss_enrage_hp_ratio * 100)}% 血線！進入【狂暴模式】(ATK x{a.boss_enrage_atk_mult:.2f})"
                )

            for pid, st in party.items():
                evt = self.status_sys.apply_buildup_and_tick(st, None, 0.0, dt, death_rule_mode)
                if evt and len(combat_logs) < 16:
                    combat_logs.append(f"[{t_sec:>5.2f}s | F{frame:>4d}] {pid}: {evt}")
                if st["life_state"] != "ALIVE":
                    continue
                st["locked_delay_f"] = max(0, st["locked_delay_f"] - 1)
                if bh_hps > 0.0 and st["hp"] < st["max_hp"]:
                    st["hp"] = min(float(st["max_hp"]), st["hp"] + bh_hps * dt)
                if st["potion_cast_f"] > 0:
                    st["potion_cast_f"] -= 1
                    if st["potion_cast_f"] == 0:
                        total_heal = float(min(round(st["max_hp"] * 0.48), potion_heal_cap_base))
                        st["hot_remaining_sec"] = 5.0
                        st["hot_budget"] = total_heal
                        st["hot_hps"] = total_heal / 5.0
                        if frame <= 600:
                            combat_logs.append(
                                f"[{t_sec:>5.2f}s | F{frame:>4d}] {pid} 完成 {a.potion_uncork_frames}F ({a.potion_uncork_frames / a.fps:.2f}s) 拔塞飲用，開啟 5 秒藥水緩回（上限 {round(total_heal)} HP）"
                            )
                if st["hot_remaining_sec"] > 0.0:
                    rem_budget = st.get("hot_budget", 0.0)
                    tick_heal = min(rem_budget, st.get("hot_hps", 0.0) * dt)
                    st["hp"] = min(float(st["max_hp"]), st["hp"] + tick_heal)
                    st["hot_budget"] = max(0.0, rem_budget - tick_heal)
                    st["hot_remaining_sec"] = max(0.0, st["hot_remaining_sec"] - dt)
                    if st["hot_budget"] <= 0.0:
                        st["hot_remaining_sec"] = 0.0
                if (
                    st["hp"] < st["max_hp"] * 0.48
                    and st["hot_remaining_sec"] <= 0.0
                    and st["potion_cast_f"] == 0
                    and not st["menu_locked"]
                    and not st["action_disabled"]
                ):
                    if not is_no_crystal and st["hp"] < st["max_hp"] * 0.25:
                        st["hp"] = float(st["max_hp"])
                    else:
                        st["potion_cast_f"] = a.potion_uncork_frames
                        aggro.add_potion_aggro(pid, st["max_hp"])

            # 實際排程投擲解麻痺藥瓶：504F 投出 → +antidote_throw_frames(18F) = 522F 命中生效
            if frame == 504 and party["亞絲娜(電光細劍)"]["menu_locked"]:
                pending_cleanse_frame = frame + a.antidote_throw_frames
            if pending_cleanse_frame is not None and frame == pending_cleanse_frame:
                pending_cleanse_frame = None
                if party["亞絲娜(電光細劍)"]["menu_locked"]:
                    ok_c, c_msg = self.status_sys.throw_cleansing_bottle(
                        party["莉茲貝特(大師戰錘)"], party["亞絲娜(電光細劍)"], "PARALYSIS"
                    )
                    if ok_c:
                        telemetry["莉茲貝特(大師戰錘)"]["stagger_and_switch"] += 65.0
                        combat_logs.append(f"[{t_sec:>5.2f}s | F{frame:>4d}] [莉茲貝特(大師戰錘)] {c_msg}")

            boss_exposed, _ = poise_eng.step_and_apply_stagger(0.0, dt)
            for pid, st in party.items():
                if st["life_state"] != "ALIVE" or st["action_disabled"] or st["potion_cast_f"] > 0:
                    continue
                if frame < st["next_action_f"]:
                    continue

                p_mult = phys_map[st["phys"]]
                eff_boss_armor = round(zone["boss_armor"] * (0.55 if boss_exposed else 0.90))
                dr_b = self.mitigation(eff_boss_armor, lv, lv)
                exp_mult = 1.35 if boss_exposed else 1.00
                crit_m = a.crit_dmg_mult if rng.random() < st["crit"] else 1.0

                if boss_enraged and "二刀流" in pid and st["locked_delay_f"] == 0:
                    ss = SWORD_SKILLS_DB["SS_DB_05_STARBURST_STREAM"]
                    dmg = st["atk"] * (1.0 - dr_b) * p_mult * exp_mult * (ss.dmg_mult * 0.42) * crit_m
                    st["locked_delay_f"] = ss.base_delay_f
                    st["next_action_f"] = frame + ss.startup_f + ss.active_f + round(ss.base_delay_f * 0.80)
                    combo_lock_holder = pid
                    combo_lock_frames = round(a.la_combo_lock_window_sec * a.fps)
                    aggro.add_skill_aggro(pid, dmg, ss.aggro_mult, st["role_aggro"])
                    stagger_add = ss.stagger_val
                    if not any("星爆氣流斬" in lg for lg in combat_logs):
                        combat_logs.append(
                            f"[{t_sec:>5.2f}s | F{frame:>4d}] {pid} 強開 16 連擊【{ss.name_cn}】(鎖死 {ss.base_delay_f}F，啟動 {combo_lock_frames}F 尾刀保護窗)"
                        )
                else:
                    dmg = st["atk"] * (1.0 - dr_b) * p_mult * exp_mult * rng.uniform(1.18, 1.48) * crit_m
                    s_aggro = 2.6 if ("盾衛" in pid and frame % 240 == 0) else 1.05
                    aggro.add_skill_aggro(pid, dmg, s_aggro, st["role_aggro"])
                    stagger_add = 26.0 if "戰錘" in pid else 16.0
                    st["next_action_f"] = frame + (54 if "細劍" in pid else (60 if "二刀流" in pid else 68))

                telemetry[pid]["stagger_and_switch"] += stagger_add
                _, just_broke = poise_eng.step_and_apply_stagger(stagger_add, 0.0)
                if just_broke and len(combat_logs) < 16:
                    combat_logs.append(
                        f"[{t_sec:>5.2f}s | F{frame:>4d}] 頭目韌性槽擊穿！進入 {a.poise_exposed_duration_sec}s ({round(a.poise_exposed_duration_sec * a.fps)}F) 崩防窗口"
                    )

                if boss_enraged:
                    telemetry[pid]["enrage_phase_actions"] += 1.0

                prev_hp = boss_hp
                boss_hp = max(0.0, boss_hp - dmg)
                telemetry[pid]["dmg"] += min(prev_hp, dmg)
                if prev_hp > 0.0 and boss_hp <= 0.0:
                    if combo_lock_frames > 0 and combo_lock_holder and party[combo_lock_holder]["life_state"] == "ALIVE":
                        la_attacker = combo_lock_holder
                    else:
                        la_attacker = pid
                    combat_logs.append(
                        f"[{t_sec:>5.2f}s | F{frame:>4d}] 決勝一擊！[{la_attacker}] 斬空頭目最後 1 點 HP，鎖定【Last Attack】"
                    )
                    break

            if boss_hp <= 0.0:
                outcome = "VICTORY"
                break

            if poise_eng.exposed_timer_sec <= 0.0 and frame % 90 == 0:
                target_id, h_score, reason = aggro.select_boss_target(party)
                if not target_id:
                    outcome = "PARTY_WIPED"
                    break
                if frame == 360 and party["桐人(二刀流冠位)"]["life_state"] == "ALIVE":
                    b_victim = "桐人(二刀流冠位)"
                    bst = party[b_victim]
                    bst["potion_cast_f"] = max(1, a.potion_uncork_frames - 15)
                    raw_unmit = zone["boss_atk"] * a.potion_drinking_vuln_mult
                    p_dr = self.mitigation(bst["armor"], lv, lv)
                    actual_hit = raw_unmit * (1.0 - p_dr)
                    bst["hp"] = max(120.0, bst["hp"] - actual_hit)
                    bst["potion_cast_f"] = 0
                    combat_logs.append(
                        f"[{t_sec:>5.2f}s | F{frame:>4d}] 拔塞打斷！{b_victim} 無 Switch 掩護強喝藥水被劈碎藥瓶（-{round(actual_hit)} HP）"
                    )
                elif frame == 450 and party["亞絲娜(電光細劍)"]["life_state"] == "ALIVE":
                    victim = "亞絲娜(電光細劍)"
                    vst = party[victim]
                    p_dr = self.mitigation(vst["armor"], lv, lv)
                    hit_dmg = zone["boss_atk"] * (1.0 - p_dr) * 2.15
                    vst["hp"] = max(float(round(vst["max_hp"] * 0.14)), vst["hp"] - hit_dmg)
                    self.status_sys.apply_buildup_and_tick(vst, "PARALYSIS", 999.0, 0.0, death_rule_mode)
                    combat_logs.append(
                        f"[{t_sec:>5.2f}s | F{frame:>4d}] 頭目麻痺毒針命中 {victim} 跌入紅血（{int(vst['hp'])} HP）+ {para_dur:.1f}s 麻痹鎖選單"
                    )
                    new_t, new_s, new_r = aggro.select_boss_target(party)
                    combat_logs.append(
                        f"[{t_sec:>5.2f}s | F{frame:>4d}] 頭目處決 AI 鎖定 [{new_t}]（仇恨 {new_s} | {new_r}）"
                    )
                    ok, sw_msg = aggro.execute_switch("希茲克利夫(神聖劍盾衛)", victim, party)
                    if ok:
                        telemetry["希茲克利夫(神聖劍盾衛)"]["stagger_and_switch"] += 135.0
                        combat_logs.append(f"[{t_sec:>5.2f}s | F{frame:>4d}] Switch 換手成功！{sw_msg}")
                else:
                    tst = party[target_id]
                    if rng.random() < tst["evasion"] and not tst["action_disabled"] and tst["potion_cast_f"] == 0:
                        telemetry[target_id]["stagger_and_switch"] += 15.0
                        continue
                    enrage_m = a.boss_enrage_atk_mult if boss_enraged else 1.0
                    cast_vuln = a.potion_drinking_vuln_mult if tst["potion_cast_f"] > 0 else 1.0
                    unmitigated = zone["boss_atk"] * enrage_m * tst["ailment_vuln_mult"] * cast_vuln
                    p_dr = self.mitigation(tst["armor"], lv, lv, base_cap=0.82 if "盾衛" in target_id else a.dr_base_cap)
                    shield_mult = 0.52 if "盾衛" in target_id else 1.0
                    actual_dmg = unmitigated * (1.0 - p_dr) * shield_mult
                    mitigated_credit = max(0.0, unmitigated - actual_dmg)
                    if tst["potion_cast_f"] > 0:
                        tst["potion_cast_f"] = 0
                    tst["hp"] = max(0.0, tst["hp"] - actual_dmg)
                    telemetry[target_id]["eff_mitigated"] += mitigated_credit
                    if boss_enraged and mitigated_credit > 0:
                        telemetry[target_id]["enrage_phase_actions"] += 1.0
                    d_msg = self.status_sys.mark_downed_if_zero(tst, death_rule_mode)
                    if d_msg:
                        combat_logs.append(f"[{t_sec:>5.2f}s | F{frame:>4d}] {target_id}: {d_msg}")
                    else:
                        buildup_factor = 0.22 if "盾衛" in target_id else 0.48
                        self.status_sys.apply_buildup_and_tick(
                            tst, zone["boss_primary_ailment"], zone["boss_ailment_buildup_hit"] * buildup_factor, 0.0, death_rule_mode
                        )

        if outcome != "VICTORY" or la_attacker is None:
            if outcome == "PARTY_WIPED":
                note = "[全滅撤退] 小隊全體倒地／陣亡，未擊殺頭目，不發放 LA 唯一神裝與稀有掉落"
                combat_logs.append(f"[END   | F{max_frames:>4d}] {note}")
            else:
                note = f"[超時未擊殺] 180s 時限屆滿，頭目仍剩 {round(boss_hp):,} HP，不發放 LA 唯一神裝與稀有掉落"
                combat_logs.append(f"[END   | F{max_frames:>4d}] {note}")
            return combat_logs, {
                "outcome": outcome,
                "boss_killed": False,
                "boss_hp_remaining": round(boss_hp),
                "la_mode": la_mode,
                "la_winner": None,
                "beater_stigma_applied": False,
                "la_unique_reward": None,
                "la_audit_note": note,
                "mvp_player": None,
                "member_settlement": {},
            }

        pity_ingots = {pid: i + 3 for i, pid in enumerate(party)}
        loot_report = self.loot_sys.settle_boss_raid_loot(
            zone["zone_id"], zone["wpn_normal_max_slots"], boss_max_hp, telemetry, la_attacker, pity_ingots, rng, la_mode=la_mode
        )
        return combat_logs, loot_report


# =====================================================================
# 模組五：12 維自動化自訂數理紅線回歸門禁套件 (v7.3)
# 註：「0 告警」僅表示通過本方案自訂之防改壞數理紅線，不代表已驗證實戰好玩度；
# 　　後續待實際樓層對戰實測後，再依體感回饋調整紅線閾值。
# =====================================================================
def run_ace_core_audit_v7_3(
    pipeline: AceCorePipelineV73,
    zones: List[Dict],
    edges: List[Dict],
    loot_rows: List[Dict],
) -> List[str]:
    alerts: List[str] = []
    ax = pipeline.ax

    # 1. Lv.78 敏劍生命錨點校驗（S16: 14,500 / v7.3 alt: 14,422）
    hp_lv78 = pipeline.player_hp_for_build(78, is_guardian=False)
    if abs(hp_lv78 - 14500) > 150:
        alerts.append(f"[錨點偏離] Lv.78 敏劍生命值為 {hp_lv78}，偏離 14,500 ±150 基準！")

    # 2. [M-1] 75F (Lv.95) +100 STR vs +100 AGI 邊際戰力比必須在 [0.95, 1.05] 內
    lv95 = 95
    b_str, b_agi = pipeline.default_stats_for_role(lv95, "balanced")
    wpn_ref = 1760.0
    base_sh = pipeline.calc_combatant_sheet(lv95, b_str, b_agi, wpn_ref, "ONE_HAND_SWORD", ax.dr_bal_swordsman)
    str_sh = pipeline.calc_combatant_sheet(lv95, b_str + 100, b_agi, wpn_ref, "ONE_HAND_SWORD", ax.dr_bal_swordsman)
    agi_sh = pipeline.calc_combatant_sheet(lv95, b_str, b_agi + 100, wpn_ref, "ONE_HAND_SWORD", ax.dr_bal_swordsman)
    str_gain = str_sh["cpi"] / base_sh["cpi"]
    agi_gain = agi_sh["cpi"] / base_sh["cpi"]
    marginal_ratio = str_gain / agi_gain
    if not (0.95 <= marginal_ratio <= 1.05):
        alerts.append(f"[雙維失衡 M-1] 75F +100 STR 與 +100 AGI 戰力增益比為 {marginal_ratio:.4f}，超出均衡區間 [0.95, 1.05]！")

    low_str_hammer = pipeline.calc_combatant_sheet(lv95, 60, 245, wpn_ref, "WARHAMMER", ax.dr_bal_swordsman)
    if not low_str_hammer["under_str_penalty"]:
        alerts.append("[力量門檻失效] 低力量角色拿起重型戰錘未觸發力量不足懲罰！")

    # 3. 跨級絕對防禦與【戰鬥治療】名場面校驗（Lv.78 回 4F 站樁淨回血 > 0）
    z4 = zones[3]
    kirito_armor = pipeline.armor_for_dr(78, ax.dr_bal_swordsman)
    dr_vs_4f = pipeline.mitigation(kirito_armor, z4["rec_clear_lv"], defender_lv=78)
    mob_dps_4f = (z4["mob_atk"] * (1.0 - dr_vs_4f)) / 2.0
    bh_78 = pipeline.battle_healing_hps(78)
    if dr_vs_4f < 0.88 or bh_78 * 10.0 < 500.0 or bh_78 <= mob_dps_4f * 3.0:
        alerts.append(f"[跨級防禦失敗] Lv.78 回 4F 免傷({dr_vs_4f:.2f})/戰鬥治療({bh_78}HP/s)未能壓制低級怪！")

    # 4. [M-2] 嚴禁 C_BURST / >=70F 重硬直向下取消，嚴禁體術半空(HIGH/THRUST)踢腿，且連攜不可慢於原招
    grounded = {"LOW", "LEFT", "RIGHT"}
    if not edges:
        alerts.append("[連攜拓撲空表] 合法連攜邊數為 0！")
    for e in edges:
        s_from = SWORD_SKILLS_DB[e["from_ss_id"]]
        s_to = SWORD_SKILLS_DB[e["to_ss_id"]]
        if s_from.branch_track == "C_BURST" or s_from.base_delay_f >= ax.no_roll_cancel_threshold_f:
            alerts.append(f"[連攜漏洞] 重硬直／奧義 {s_from.ss_id} 違規向下派生連攜！")
            break
        if e["effective_delay_f"] > s_from.base_delay_f or e["actual_frames_saved"] < 0:
            alerts.append(f"[連攜倒退] {s_from.ss_id}->{s_to.ss_id} 鉗制後硬直({e['effective_delay_f']}F)高於原招({s_from.base_delay_f}F)！")
            break
        if (s_from.weapon_tree == "MARTIAL_ARTS") ^ (s_to.weapon_tree == "MARTIAL_ARTS"):
            if s_from.end_stance not in grounded or s_to.start_stance not in grounded or e["bridge_internal_cd_sec"] < 3.0:
                alerts.append(f"[體術漏洞 M-2] {s_from.ss_id}->{s_to.ss_id} 繞過下盤架勢或冷卻限制！")
                break

    # 5. [M-3a] 四人風箏溜怪環攔截單測
    ag = DynamicAggroSwitchEngineV73(ax)
    for p in ("A", "B", "C"):
        ag.register_combatant(p, 300.0)
    mock_p = {
        "A": {"hp": 15000, "max_hp": 18000, "menu_locked": False, "action_disabled": False, "locked_delay_f": 0, "ailment_timers": {}},
        "B": {"hp": 2500, "max_hp": 15000, "menu_locked": True, "action_disabled": True, "locked_delay_f": 0, "ailment_timers": {"PARALYSIS": 5.0}},
        "C": {"hp": 14000, "max_hp": 15000, "menu_locked": False, "action_disabled": False, "locked_delay_f": 0, "ailment_timers": {}},
    }
    ok_ab, _ = ag.execute_switch("A", "B", mock_p)
    ag.step_time(2.0)
    mock_p["B"]["menu_locked"] = False
    mock_p["B"]["action_disabled"] = False
    ok_bc_kite, _ = ag.execute_switch("B", "C", mock_p)
    if not ok_ab or ok_bc_kite:
        alerts.append("[風箏漏洞 M-3a] 剛退下火線的隊員 B 在 2.0s 時違規發起二次輪轉 Switch！")

    # 6. 麻痺全週期屏蔽覆蓋校驗（S16=10.0s / alt=5.0s；3.2s 時仍不可被處決轉火）
    para_dur = pipeline.status_sys.ailments["PARALYSIS"].active_duration_sec
    ag2 = DynamicAggroSwitchEngineV73(ax)
    ag2.register_combatant("TANK", 200.0)
    ag2.register_combatant("ASUNA", 900.0)
    mp2 = {
        "TANK": {"hp": 16000, "max_hp": 20000, "menu_locked": False, "action_disabled": False, "locked_delay_f": 0, "ailment_timers": {}},
        "ASUNA": {"hp": 1800, "max_hp": 15000, "menu_locked": True, "action_disabled": True, "locked_delay_f": 0, "ailment_timers": {"PARALYSIS": para_dur}},
    }
    ag2.execute_switch("TANK", "ASUNA", mp2)
    ag2.step_time(max(3.2, para_dur * 0.64))
    picked_mid, _, _ = ag2.select_boss_target(mp2)
    if picked_mid != "TANK":
        alerts.append(f"[Switch斷層] 麻痺({para_dur:.1f}s)尚未結束但仇恨屏蔽罩提前失效！")

    # 7. [M-3b] 團本頭目動態韌性縮放校驗（48 人 / 6 人 >= 5.5x）
    p6 = BossPoiseGaugeEngineV73(ax, 95, 6).max_poise()
    p48 = BossPoiseGaugeEngineV73(ax, 95, 48).max_poise()
    if p48 / p6 < 5.5:
        alerts.append(f"[團本削韌崩潰 M-3b] 48 人團頭目韌性倍率({p48 / p6:.2f}x)過低！")

    # 8. 尺度不變喝藥嘲諷衰減校驗（1F 與 100F 半衰期恆定一致）
    ag_scale = DynamicAggroSwitchEngineV73(ax)
    ag_scale.register_combatant("P_1F", 0.0)
    ag_scale.register_combatant("P_100F", 0.0)
    ag_scale.add_potion_aggro("P_1F", zones[0]["hp_striker"])
    ag_scale.add_potion_aggro("P_100F", zones[99]["hp_striker"])
    ag_scale.step_time(2.0)
    r1 = ag_scale.potion_threat_flash["P_1F"] / zones[0]["hp_striker"]
    r100 = ag_scale.potion_threat_flash["P_100F"] / zones[99]["hp_striker"]
    if abs(r1 - r100) > 1e-4:
        alerts.append("[尺度失真] 1F 與 100F 喝藥瞬時嘲諷衰減速率不一致！")

    # 9. 真傷致死、10s 還魂聖晶石與黑鐵宮遺產封存單測（相容 S16 0.5%/s 與 alt 3.5%/s 毒傷）
    dummy = {"hp": 40.0, "max_hp": 10000, "level": 75, "str": 150, "agi": 150, "life_state": "ALIVE"}
    pipeline.status_sys.apply_buildup_and_tick(dummy, "DEADLY_POISON", 9999.0, 1.0, "IRONMAN_LEGACY_ECHO")
    if dummy["life_state"] != "DOWNED_REVIVABLE":
        alerts.append("[不死鎖血漏洞] 猛毒真傷未能將殘血單位擊倒進入 10s 破碎窗！")
    pipeline.status_sys.apply_buildup_and_tick(dummy, None, 0.0, 10.5, "IRONMAN_LEGACY_ECHO")
    if dummy["life_state"] != "PERMADEATH" or not dummy.get("legacy_vault_ready", False):
        alerts.append("[遺產封存異常] 10s 超時後未正確進入 PERMADEATH 及遺物待繼承態！")

    # 10. [M-4a] 不可逆 50 槽鍛造 DP 參考基準（[36.0, 41.0]）與 S16 +10/+15 封頂校驗
    exp_50 = pipeline.calc_expected_forge_plus(50, extra_ingot_restores=0, max_plus_cap=50)
    if not (36.0 <= exp_50 <= 41.0):
        alerts.append(f"[鍛造膨脹異常 M-4a] 50 槽不可逆錘煉自然期望為 +{exp_50}，偏離 [36.0, 41.0]！")
    if ax.use_s16_enhance_cap:
        for z in zones:
            if z["expected_natural_plus"] > ax.s16_enhance_level_cap or z["expected_la_ingot_plus"] > ax.s16_enhance_level_cap_special:
                alerts.append(
                    f"[S16 強化越界] {z['zone_id']} 自然 +{z['expected_natural_plus']} / LA +{z['expected_la_ingot_plus']} 超出 S16 +{ax.s16_enhance_level_cap}/+{ax.s16_enhance_level_cap_special} 上限！"
                )
                break

    # 11. 防碰瓷搶 LA 門禁與 PRD 常數校驗
    fake_tel = {
        "TANK": {"dmg": 80000.0, "eff_mitigated": 55000.0, "stagger_and_switch": 260.0, "enrage_phase_actions": 4.0},
        "LEECH": {"dmg": 200.0, "eff_mitigated": 0.0, "stagger_and_switch": 0.0, "enrage_phase_actions": 1.0},
    }
    res_fair = pipeline.loot_sys.settle_boss_raid_loot(
        "75F", 38, 150000.0, fake_tel, "LEECH", {"TANK": 1, "LEECH": 1}, random.Random(7), la_mode="MODERN_FAIR"
    )
    if res_fair["la_winner"] == "LEECH":
        alerts.append("[LA碰瓷漏洞] 零減傷掛機尾刀者在 MODERN_FAIR 模式下違規獲得 LA 神裝！")
    ingot_row = [r for r in loot_rows if r["loot_tier_id"] == "LOOT_T4_LEGEND_INGOT"][0]
    if not (150 <= ingot_row["hard_pity_max_kills"] <= 300):
        alerts.append("[PRD保底異常] 5% 神聖礦石硬保底次數偏離理論區間 [150, 300]！")

    # 12. 全量 110 區域重衛防秒殺與 Col 經濟健康度巡檢
    for z in zones:
        if z["boss_dmg_guardian_ult_blocked"] >= z["hp_guardian"] * 0.78:
            alerts.append(f"[生存紅線] {z['zone_id']} 重衛完美舉盾吃狂暴大招扣血 >= 78% HP！")
            break
        if not (0.45 <= z["economy_sink_ratio"] <= 0.88):
            alerts.append(f"[經濟失衡] {z['zone_id']} Col 每小時消耗佔比為 {z['economy_sink_ratio']}，偏離 [0.45, 0.88]！")
            break
        if z["la_unique_weapon_slots"] > 50:
            alerts.append(f"[強化槽溢出] {z['zone_id']} LA 神裝槽位超出 50 槽封頂！")
            break

    return alerts


def write_csv(filepath: str, rows: List[Dict]) -> None:
    if not rows:
        return
    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def generate_bundle(pipeline: AceCorePipelineV73) -> Tuple[Dict, List[Dict], List[Dict], List[Dict], List[str]]:
    ground_zones = [pipeline.build_zone_row(i, False) for i in range(1, 101)]
    under_zones = [pipeline.build_zone_row(b, True) for b in range(1, 11)]
    all_zones = ground_zones + under_zones

    unique_rows = [asdict(u) for u in UNIQUE_SKILLS_DB.values()]
    fps = pipeline.ax.fps
    ss_rows = []
    for s in SWORD_SKILLS_DB.values():
        row = asdict(s)
        # Authoritative time unit aligns with Issue #494 (ms); *_f fields are 60Hz simulation conversions.
        row["startup_ms"] = round(s.startup_f * 1000 / fps)
        row["active_ms"] = round(s.active_f * 1000 / fps)
        row["base_delay_ms"] = round(s.base_delay_f * 1000 / fps)
        ss_rows.append(row)
    connect_edges = pipeline.build_connect_edges()
    ailment_rows = [asdict(a) for a in pipeline.status_sys.ailments.values()]
    loot_prd_rows = pipeline.loot_sys.export_loot_tiers_table()
    forge_rows = pipeline.build_forge_curve_50()
    pvp_rows = pipeline.build_pvp_cursor_rules()
    legacy_echo_rows = pipeline.build_legacy_and_echo_rules()

    alerts = run_ace_core_audit_v7_3(pipeline, all_zones, connect_edges, loot_prd_rows)
    bundle = {
        "meta": asdict(pipeline.ax),
        "integration": pipeline.build_integration_adapters(),
        "audit_alerts": alerts,
        "audit_note": "12 項自訂防改壞數理紅線回歸檢查結果；0 告警僅表示未違反本案自訂紅線，不代表已驗證實戰好玩度，待樓層實戰測試後再行校調。",
        "zones": {z["zone_id"]: z for z in all_zones},
        "unique_skills": {u["skill_id"]: u for u in unique_rows},
        "sword_skills": {s["ss_id"]: s for s in ss_rows},
        "skill_connect_edges": connect_edges,
        "ailments": {a["ailment_id"]: a for a in ailment_rows},
        "loot_prd": loot_prd_rows,
        "forge_curve_50": forge_rows,
        "pvp_cursor_rules": pvp_rows,
        "legacy_and_echo_rules": legacy_echo_rows,
    }
    return bundle, all_zones, connect_edges, loot_prd_rows, alerts


def main() -> int:
    parser = argparse.ArgumentParser(description="ACE-Core v7.3 — 艾恩葛朗特戰鬥、Boss 與經濟數值母盤")
    parser.add_argument("--profile", choices=["s16_default", "ace_v7_3_alt"], default="s16_default", help="數值公理 Profile（預設對齊 S16）")
    parser.add_argument("--out-dir", default="./ace_core_v7_3_tables", help="配表導出目錄")
    parser.add_argument("--floor", type=int, default=75, help="60Hz 幀精確回放目標地上樓層 (1~100)")
    parser.add_argument("--la-mode", choices=["CANON_BEATER", "MODERN_FAIR"], default="CANON_BEATER", help="LA 尾刀歸屬結算模式")
    parser.add_argument("--death-mode", choices=["IRONMAN_LEGACY_ECHO", "ABSOLUTE_WIPE"], default="IRONMAN_LEGACY_ECHO", help="死亡模式")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    ax = build_axioms_for_profile(args.profile)
    pipeline = AceCorePipelineV73(ax)
    bundle, all_zones, connect_edges, loot_prd_rows, alerts = generate_bundle(pipeline)

    write_csv(os.path.join(args.out_dir, "ace_core_zones_110.csv"), all_zones)
    write_csv(os.path.join(args.out_dir, "ace_core_unique_skills_10.csv"), list(bundle["unique_skills"].values()))
    write_csv(os.path.join(args.out_dir, "ace_core_sword_skills_35.csv"), list(bundle["sword_skills"].values()))
    write_csv(os.path.join(args.out_dir, "ace_core_skill_connect_edges.csv"), connect_edges)
    write_csv(os.path.join(args.out_dir, "ace_core_ailment_matrix_4.csv"), list(bundle["ailments"].values()))
    write_csv(os.path.join(args.out_dir, "ace_core_loot_prd_tiers.csv"), loot_prd_rows)
    write_csv(os.path.join(args.out_dir, "ace_core_forge_curve_50.csv"), bundle["forge_curve_50"])
    write_csv(os.path.join(args.out_dir, "ace_core_pvp_cursor_rules.csv"), bundle["pvp_cursor_rules"])
    write_csv(os.path.join(args.out_dir, "ace_core_legacy_and_echo_rules.csv"), bundle["legacy_and_echo_rules"])

    with open(os.path.join(args.out_dir, "ace_core_v7_3_bundle.json"), "w", encoding="utf-8") as jf:
        json.dump(bundle, jf, ensure_ascii=False, indent=2)

    ground_zones = [z for z in all_zones if z["zone_type"] == "GROUND"]
    target_z = ground_zones[max(1, min(100, args.floor)) - 1]
    logs, loot_res = pipeline.simulate_tactical_raid_v73(target_z, la_mode=args.la_mode, death_rule_mode=args.death_mode)

    print("=" * 108)
    print(f"ACE-Core {pipeline.ax.schema_version} [profile={pipeline.ax.profile}] -> {os.path.abspath(args.out_dir)}")
    print(f"  9 CSVs + ace_core_v7_3_bundle.json | 合法連攜邊數: {len(connect_edges)}")
    print(f"  12 維自訂數理紅線回歸檢查：告警 {len(alerts)} 條（僅防改壞，實戰手感待樓層實測校調）")
    for al in alerts:
        print("  [ALERT]", al)
    print("=" * 108)
    print(
        f"\n[60Hz 回放] {target_z['zone_id']} (Lv.{target_z['rec_clear_lv']} | 禁水晶:{bool(target_z['crystal_invalid_zone'])} | LA:{args.la_mode})"
    )
    for line in logs:
        print(" ", line)
    print(f"\n[結算] {loot_res['la_audit_note']}")
    if loot_res["boss_killed"]:
        print(f"  LA 掉落：{loot_res['la_unique_reward']} | MVP：{loot_res['mvp_player']}")
    else:
        print(f"  結果：{loot_res['outcome']} | 頭目剩餘 HP：{loot_res['boss_hp_remaining']:,} | 無掉落")
    return 1 if alerts else 0


if __name__ == "__main__":
    raise SystemExit(main())
