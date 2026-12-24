#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build & check docs/shared/ace-core/ace-core-bundle.json from systems/ace-core/
(Mirrors scripts/build_stats_rules.py pattern — zero third-party dependencies.)

Usage:
  python systems/ace-core/build_ace_core.py          # write ace-core-bundle.json
  python systems/ace-core/build_ace_core.py --check  # exit 1 if missing or stale
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ENGINE_FILE = HERE / "project_cardinal_v7_3_gold.py"
S16_RULES_FILE = ROOT / "docs" / "shared" / "stats" / "stats-rules.json"
OUT_FILE = ROOT / "docs" / "shared" / "ace-core" / "ace-core-bundle.json"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from project_cardinal_v7_3_gold import (  # noqa: E402
    CardinalMasterPipelineV73,
    build_axioms_for_profile,
    generate_bundle,
)


def sha256_lf(path: Path) -> str:
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def render_bundle_text() -> str:
    pipe_default = CardinalMasterPipelineV73(build_axioms_for_profile("s16_default", S16_RULES_FILE))
    bundle, _, _, _, alerts = generate_bundle(pipe_default)
    if alerts:
        raise RuntimeError(f"ACE-Core s16_default audit failed with {len(alerts)} alerts: {alerts}")

    # Compact comparison snapshot for RFC discussion (cardinal_v7_3_alt)
    pipe_alt = CardinalMasterPipelineV73(build_axioms_for_profile("cardinal_v7_3_alt"))
    alt_z75 = pipe_alt.build_zone_row(75, False)
    payload = {
        "_source": {
            "generated_by": "systems/ace-core/build_ace_core.py",
            "engine": "systems/ace-core/project_cardinal_v7_3_gold.py",
            "engine_sha256": sha256_lf(ENGINE_FILE),
            "s16_rules": "docs/shared/stats/stats-rules.json",
            "s16_rules_sha256": sha256_lf(S16_RULES_FILE),
            "profile": "s16_default",
            "note": "Generated file. Edit systems/ace-core/project_cardinal_v7_3_gold.py, then run: python systems/ace-core/build_ace_core.py",
        },
        **bundle,
        "alt_profile_comparison": {
            "profile": "cardinal_v7_3_alt",
            "status": "rfc_discussion_only",
            "max_player_level": pipe_alt.ax.max_player_level,
            "free_stat_points_enabled": pipe_alt.ax.free_stat_points_enabled,
            "hp_lv1": pipe_alt.player_hp_for_build(1),
            "hp_lv78": pipe_alt.player_hp_for_build(78),
            "hp_lv100": pipe_alt.player_hp_for_build(100),
            "min_delay_floor_frames": pipe_alt.ax.min_delay_floor_frames,
            "expected_50_slot_natural": pipe_alt.calc_expected_forge_plus(50, 0),
            "sample_75f": {
                "rec_clear_lv": alt_z75["rec_clear_lv"],
                "hp_striker": alt_z75["hp_striker"],
                "std_master_total_atk": alt_z75["std_master_total_atk"],
                "economy_sink_ratio": alt_z75["economy_sink_ratio"],
            },
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build or check docs/shared/ace-core/ace-core-bundle.json")
    parser.add_argument("--check", action="store_true", help="Exit 1 if bundle is missing or out of date")
    args = parser.parse_args()

    expected = render_bundle_text()
    if args.check:
        if not OUT_FILE.exists():
            print(f"MISSING: {OUT_FILE.relative_to(ROOT).as_posix()} (run python systems/ace-core/build_ace_core.py)")
            return 1
        actual = OUT_FILE.read_text(encoding="utf-8").replace("\r\n", "\n")
        if actual != expected:
            print(f"OUT OF DATE: {OUT_FILE.relative_to(ROOT).as_posix()} (run python systems/ace-core/build_ace_core.py)")
            return 1
        print(f"OK: {OUT_FILE.relative_to(ROOT).as_posix()} is up to date (0 audit alerts).")
        return 0

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(expected, encoding="utf-8", newline="\n")
    print(f"WROTE: {OUT_FILE.relative_to(ROOT).as_posix()} ({len(expected.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
