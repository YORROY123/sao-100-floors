#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit & self-defined redline regression tests for ACE-Core v7.3."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ACE_DIR = Path(__file__).resolve().parents[1]
ROOT = ACE_DIR.parents[1]
if str(ACE_DIR) not in sys.path:
    sys.path.insert(0, str(ACE_DIR))

import ace_core_engine as ace  # noqa: E402
import build_ace_core  # noqa: E402
import generate_derived_tables  # noqa: E402


class TestAceCore(unittest.TestCase):
    def test_s16_default_anchors_match_stats_rules(self) -> None:
        rules = ace.load_s16_rules()
        ax = ace.build_axioms_for_profile("s16_default")
        pipe = ace.AceCorePipelineV73(ax)

        self.assertEqual(ax.max_player_level, rules["attributes"]["level_cap"])
        self.assertFalse(ax.free_stat_points_enabled)
        self.assertEqual(pipe.player_hp_for_build(1), 342)
        self.assertEqual(pipe.player_hp_for_build(78), 14500)
        self.assertEqual(pipe.player_hp_for_build(100), 19312)
        self.assertEqual(pipe.default_stats_for_role(1, "striker"), (10, 10))
        self.assertEqual(pipe.default_stats_for_role(1, "guardian"), (10, 10))
        self.assertEqual(pipe.player_exp_to_next(1), 120)
        self.assertEqual(ax.min_delay_floor_frames, 24)
        self.assertEqual(ax.currency_unit, "Col")

    def test_s16_default_12_audit_zero_alerts(self) -> None:
        pipe = ace.AceCorePipelineV73(ace.build_axioms_for_profile("s16_default"))
        bundle, zones, edges, loot, alerts = ace.generate_bundle(pipe)
        self.assertEqual(alerts, [], f"Expected 0 self-defined redline alerts on s16_default, got: {alerts}")
        self.assertEqual(len(zones), 110)
        self.assertGreater(len(edges), 0)
        self.assertEqual(len(bundle["sword_skills"]), 35)
        self.assertEqual(len(bundle["unique_skills"]), 10)
        self.assertIn("potion_col_price", zones[0])
        self.assertIn("wpn_normal_max_slots", zones[0])
        self.assertEqual(bundle["zones"]["B1"]["canon_status"], "project_expansion")
        self.assertEqual(bundle["unique_skills"]["US_01_DUAL_BLADES"]["canon_status"], "canon")
        self.assertEqual(bundle["unique_skills"]["US_03_BATTOUJUTSU"]["canon_status"], "project_expansion")

    def test_alt_profile_preserves_original_v73_benchmarks(self) -> None:
        pipe = ace.AceCorePipelineV73(ace.build_axioms_for_profile("ace_v7_3_alt"))
        _, zones, _, loot, alerts = ace.generate_bundle(pipe)
        self.assertEqual(alerts, [], f"Expected 0 self-defined redline alerts on ace_v7_3_alt, got: {alerts}")
        self.assertEqual(pipe.player_hp_for_build(78), 14422)
        self.assertEqual(pipe.ax.max_player_level, 130)
        self.assertTrue(pipe.ax.free_stat_points_enabled)
        self.assertEqual(pipe.ax.min_delay_floor_frames, 8)
        # Exact Markov DP outputs (matching docs/shared/ace-core/index.html calcForgeDistribution);
        # PDF prose cited 37.85 / 40.07, whereas the engine's exact DP yields 37.81 (k=0) and 39.45 (k=3).
        forge_vals = [pipe.calc_expected_forge_plus(50, k) for k in range(6)]
        self.assertEqual(forge_vals, sorted(set(forge_vals)))
        self.assertAlmostEqual(forge_vals[0], 37.81, delta=0.01)
        self.assertAlmostEqual(forge_vals[3], 39.45, delta=0.01)
        self.assertAlmostEqual(forge_vals[5], 40.52, delta=0.01)
        c12 = [r for r in loot if r["loot_tier_id"] == "LOOT_T3_RARE_BOSS_GEAR"][0]["prd_constant_c"]
        c05 = [r for r in loot if r["loot_tier_id"] == "LOOT_T4_LEGEND_INGOT"][0]["prd_constant_c"]
        self.assertAlmostEqual(c12, 0.020983, delta=5e-4)
        self.assertAlmostEqual(c05, 0.003802, delta=5e-4)
        self.assertEqual(len(zones), 110)

    def test_integration_adapters_present(self) -> None:
        pipe = ace.AceCorePipelineV73(ace.build_axioms_for_profile("s16_default"))
        integ = pipe.build_integration_adapters()
        for key in ("S16_stats", "S19_shop", "S20_forge", "S26_status", "S32_feel"):
            self.assertIn(key, integ)
        self.assertEqual(len(integ["S20_forge"]["enhance_rates_1_to_cap"]), 10)
        self.assertEqual(integ["S20_forge"]["expected_plus_by_slots"]["10"], 9.4)
        self.assertEqual(integ["S20_forge"]["expected_plus_50_slot_alt_ref"], 37.81)
        self.assertEqual(integ["S26_status"]["id_map"]["PARALYSIS"], "paralysis")
        self.assertEqual(integ["S26_status"]["id_map"]["DEADLY_POISON"], "poison")
        self.assertTrue(integ["S26_status"]["matches_s16_durations_and_ticks"])
        self.assertEqual(integ["S32_feel"]["authoritative_time_unit"], "ms")
        self.assertEqual(integ["S32_feel"]["just_frame_window_ms"], 133)
        self.assertEqual(integ["S32_feel"]["poise_exposed_ms"], 3500)
        bundle, _, edges, _, _ = ace.generate_bundle(pipe)
        sk0 = next(iter(bundle["sword_skills"].values()))
        self.assertEqual(sk0["startup_ms"], round(sk0["startup_f"] * 1000 / 60))
        self.assertEqual(edges[0]["effective_delay_ms"], round(edges[0]["effective_delay_f"] * 1000 / 60))
        for e in edges:
            src = bundle["sword_skills"][e["from_ss_id"]]
            self.assertLessEqual(e["effective_delay_f"], src["base_delay_f"])
            self.assertEqual(e["actual_frames_saved"], src["base_delay_f"] - e["effective_delay_f"])
            self.assertGreaterEqual(e["actual_ms_saved"], 0)

    def test_s16_enhance_cap_heavy_gate_and_ailments(self) -> None:
        rules = ace.load_s16_rules()
        s16_status = {s["id"]: s for s in rules["status_effects"]}
        pipe = ace.AceCorePipelineV73(ace.build_axioms_for_profile("s16_default"))
        bundle, zones, _, _, _ = ace.generate_bundle(pipe)

        # S16 +10 / +15 caps enforced across all 110 zones
        for z in zones:
            self.assertLessEqual(z["wpn_normal_max_slots"], 10)
            self.assertLessEqual(z["la_unique_weapon_slots"], 15)
            self.assertLessEqual(z["expected_natural_plus"], 10.0)
            self.assertLessEqual(z["expected_la_ingot_plus"], 15.0)
            eff_floor = min(100, int(z["zone_id"][1:]) * 10 + 5) if z["zone_id"].startswith("B") else int(z["zone_id"][:-1])
            for tree in ("WARHAMMER", "TWO_HAND_AXE"):
                sh = pipe.calc_combatant_sheet(
                    z["rec_clear_lv"], z["striker_str"], z["striker_agi"], 500.0, tree, floor_idx=eff_floor
                )
                self.assertFalse(sh["under_str_penalty"], f"{z['zone_id']} {tree} should be equippable in s16_default")

        # Under-STR heavy weapon check still catches severely under-leveled STR
        low_sh = pipe.calc_combatant_sheet(95, 60, 245, 500.0, "WARHAMMER", floor_idx=75)
        self.assertTrue(low_sh["under_str_penalty"])

        # Ailments match S16 durations & tick drain ratios
        for a in bundle["ailments"].values():
            ref = s16_status[a["s16_status_id"]]
            self.assertEqual(a["active_duration_sec"], float(ref["duration_s"]))
            self.assertAlmostEqual(a["true_hp_drain_pct_per_sec"], abs(float(ref.get("hp_per_tick_ratio", 0.0))), places=6)

        # Forge shatter curve is continuous across step 29 -> 30
        curve = bundle["forge_curve_50"]
        self.assertAlmostEqual(
            curve[29]["raw_weapon_shatter_prob_if_no_catalyst"] - curve[28]["raw_weapon_shatter_prob_if_no_catalyst"],
            0.022,
            places=4,
        )

    def test_derived_tables_no_keyerror(self) -> None:
        for profile in ("s16_default", "ace_v7_3_alt"):
            pipe = ace.AceCorePipelineV73(ace.build_axioms_for_profile(profile))
            tables = generate_derived_tables.generate_derived_tables(pipe)
            self.assertEqual(len(tables["mobs"]), 440)
            self.assertEqual(len(tables["progression"]), 110)
            self.assertGreater(len(tables["weapons"]), 500)
            self.assertIn("col_drop", tables["mobs"][0])
            self.assertIn("potion_col_price", tables["progression"][0])
            # std_mobs_to_level_up * std_mob_exp >= exp_to_next_lv on every zone
            std_exp_by_zone = {m["zone_id"]: m["exp_drop"] for m in tables["mobs"] if m["mob_tier"] == "MOB_T2_STANDARD"}
            for row in tables["progression"]:
                self.assertGreaterEqual(
                    row["std_mobs_to_level_up"] * std_exp_by_zone[row["zone_id"]],
                    row["exp_to_next_lv"],
                    f"{profile} {row['zone_id']} mob count short of leveling up",
                )
            if profile == "s16_default":
                for w in tables["weapons"]:
                    cap = 15 if w["rarity"] == "T5_LA_UNIQUE" else 10
                    self.assertLessEqual(w["max_forge_lifespan_slots"], cap)

    def test_raid_simulation_runs_cleanly(self) -> None:
        pipe = ace.AceCorePipelineV73(ace.build_axioms_for_profile("s16_default"))
        z75 = pipe.build_zone_row(75, False)
        logs, loot = pipe.simulate_tactical_raid_v73(z75, seed=2026, la_mode="MODERN_FAIR", death_rule_mode="IRONMAN_LEGACY_ECHO")
        self.assertGreater(len(logs), 0)
        self.assertEqual(loot["outcome"], "VICTORY")
        self.assertTrue(loot["boss_killed"])
        self.assertEqual(loot["boss_hp_remaining"], 0)
        # Check potion HoT log cap matches min(0.48 * max_hp, round(0.45 * hp_striker))
        import re

        cap_75 = round(z75["hp_striker"] * 0.45)
        for line in logs:
            m = re.search(r"上限 (\d+) HP", line)
            if m:
                self.assertLessEqual(int(m.group(1)), cap_75)
        self.assertIn("la_winner", loot)
        self.assertIn("mvp_player", loot)

    def test_raid_no_loot_on_timeout_or_wipe(self) -> None:
        pipe = ace.AceCorePipelineV73(ace.build_axioms_for_profile("s16_default"))
        # 44F seed 2026 times out before kill -> must not grant LA or rare drops
        z44 = pipe.build_zone_row(44, False)
        _, rep_to = pipe.simulate_tactical_raid_v73(z44, seed=2026, la_mode="MODERN_FAIR")
        self.assertEqual(rep_to["outcome"], "TIMEOUT")
        self.assertFalse(rep_to["boss_killed"])
        self.assertGreater(rep_to["boss_hp_remaining"], 0)
        self.assertIsNone(rep_to["la_winner"])
        self.assertIsNone(rep_to["la_unique_reward"])
        self.assertIsNone(rep_to["mvp_player"])
        self.assertEqual(rep_to["member_settlement"], {})

        # Extreme boss ATK wipes the party -> must not grant LA or rare drops
        z_wipe = dict(z44, boss_atk=z44["boss_atk"] * 20, midboss_hp_6p=z44["midboss_hp_6p"] * 10)
        _, rep_wipe = pipe.simulate_tactical_raid_v73(z_wipe, seed=2026, la_mode="CANON_BEATER")
        self.assertEqual(rep_wipe["outcome"], "PARTY_WIPED")
        self.assertFalse(rep_wipe["boss_killed"])
        self.assertIsNone(rep_wipe["la_winner"])
        self.assertEqual(rep_wipe["member_settlement"], {})

    def test_bundle_file_is_in_sync(self) -> None:
        bundle_path = ROOT / "docs" / "shared" / "ace-core" / "ace-core-bundle.json"
        self.assertTrue(bundle_path.exists(), "ace-core-bundle.json missing; run build_ace_core.py")
        actual = bundle_path.read_text(encoding="utf-8").replace("\r\n", "\n")
        expected = build_ace_core.render_bundle_text()
        self.assertEqual(actual, expected, "ace-core-bundle.json is out of sync with engine source")
        parsed = json.loads(actual)
        self.assertEqual(parsed["audit_alerts"], [])
        self.assertEqual(parsed["_source"]["profile"], "s16_default")
        self.assertEqual(parsed["_source"]["engine"], "systems/ace-core/ace_core_engine.py")
        self.assertEqual(parsed["alt_profile_comparison"]["profile"], "ace_v7_3_alt")

    def test_cli_export_to_temp_dir(self) -> None:
        pipe = ace.AceCorePipelineV73(ace.build_axioms_for_profile("s16_default"))
        bundle, zones, edges, loot, alerts = ace.generate_bundle(pipe)
        self.assertEqual(alerts, [])
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "zones.csv"
            ace.write_csv(str(p), zones)
            self.assertTrue(p.exists())
            raw = p.read_bytes()
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), "CSV must use UTF-8-SIG BOM for Excel compatibility")


if __name__ == "__main__":
    unittest.main(verbosity=2)
