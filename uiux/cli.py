# -*- coding: utf-8 -*-
"""CLI entry (`python uux.py <cmd>` or `uux <cmd>`)."""
import argparse
import json
import os
import sys

from . import __version__, profile_resolver, selftest, spec_check, visual_parity


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(prog="uux", description="AgentUiUxFramework: spec-frozen, machine-verifiable UI/UX gates.")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("verify-spec", help="lint a frozen UI/UX spec for 7 required sections, numeric tokens & zero vague words")
    sp.add_argument("path")
    sp.add_argument("--replicate", action="store_true", help="enforce 1:1 replication baseline PNG and 4-soul coverage (chrome/motion/VFX/audio)")

    pa = sub.add_parser("parity", help="compute full-frame + 3x3 block-wise Pearson/MAE + local 12x12 patch visual parity")
    pa.add_argument("--ref", required=True, help="reference screenshot (PNG)")
    pa.add_argument("--cur", required=True, help="current runtime screenshot (PNG)")
    pa.add_argument("--out-img", default="", help="optional side-by-side comparison PNG path")
    pa.add_argument("--out-json", default="", help="optional JSON report path")
    pa.add_argument("--min-overall", type=float, default=0.75)
    pa.add_argument("--min-block", type=float, default=0.60)
    pa.add_argument("--patch-size", type=int, default=12)
    pa.add_argument("--patch-tol", type=int, default=48)
    pa.add_argument("--patch-fail-threshold", type=int, default=72)
    pa.add_argument("--critical-regions", default="", help="optional JSON file of critical regions [{id|name,x,y,w,h}]")
    pa.add_argument("--locked-regions", default="", help="reviewer-frozen critical region lock JSON ({viewport,state,regions:[...]})")
    pa.add_argument("--state", default=None, help="UI state name verified against --locked-regions")
    pa.add_argument("--expect-lock-sha256", default=None, help="independent reviewer-frozen 64-hex SHA-256 of canonical locked regions spec")
    pa.add_argument("--expect-ref-sha256", default=None, help="independent reviewer-frozen 64-hex SHA-256 of reference PNG")
    pa.add_argument("--compact", action="store_true", help="emit a compact <=10-line JSON summary to stdout (full JSON still written to --out-json)")

    pr = sub.add_parser("resolve-profile", help="verify project ui-profile.md against fingerprint and acceptance SHA-256")
    pr.add_argument("--profile", required=True)
    pr.add_argument("--acceptance", required=True)
    pr.add_argument("--strict", action="store_true", help="require non-empty 64-hex acceptance_sha256")

    sub.add_parser("selftest", help="run fault-injection self-tests + zero-PII hygiene scan")

    a = ap.parse_args(argv)
    if a.cmd == "verify-spec":
        with open(a.path, encoding="utf-8-sig") as f:
            rep = spec_check.verify_spec_text(f.read(), replicate=a.replicate)
        payload = {
            "ok": rep.ok,
            "missing_sections": rep.missing_sections,
            "missing_metrics": rep.missing_metrics,
            "vague_hits": rep.vague_hits,
        }
        if a.replicate:
            payload["missing_replicate_checks"] = rep.missing_replicate_checks
            payload["unresolved_missing"] = rep.unresolved_missing
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if rep.ok else 1
    if a.cmd == "parity":
        in_paths = {os.path.normcase(os.path.abspath(a.ref)), os.path.normcase(os.path.abspath(a.cur))}
        out_img_norm = os.path.normcase(os.path.abspath(a.out_img)) if a.out_img else ""
        out_json_norm = os.path.normcase(os.path.abspath(a.out_json)) if a.out_json else ""
        if (out_img_norm and out_img_norm in in_paths) or (out_json_norm and out_json_norm in in_paths):
            print("parity error: --out-img / --out-json must not overwrite --ref or --cur", file=sys.stderr)
            return 2
        if out_img_norm and out_json_norm and out_img_norm == out_json_norm:
            print("parity error: --out-img and --out-json must be distinct files", file=sys.stderr)
            return 2
        cr = None
        if a.critical_regions:
            with open(a.critical_regions, encoding="utf-8") as f:
                cr = json.load(f)
        lr = None
        lr_supplied = bool(a.locked_regions)
        if lr_supplied:
            with open(a.locked_regions, encoding="utf-8") as f:
                lr = json.load(f)
        rep = visual_parity.compare_images(
            a.ref, a.cur, side_by_side_out=a.out_img, json_out=a.out_json,
            min_overall=a.min_overall, min_block=a.min_block,
            patch_size=a.patch_size, patch_channel_tol=a.patch_tol,
            patch_fail_threshold=a.patch_fail_threshold,
            critical_regions=cr, locked_regions=lr, state=a.state,
            expected_lock_sha256=a.expect_lock_sha256,
            expected_ref_sha256=a.expect_ref_sha256,
            locked_regions_supplied=lr_supplied,
        )
        if a.compact:
            ov = rep.get("overall") or {}
            wb = rep.get("worst_block") or {}
            lp = rep.get("local_patch") or {}
            cr_info = rep.get("critical_regions") or {}
            lk_info = cr_info.get("locked") if isinstance(cr_info, dict) else None
            has_cr = bool(
                isinstance(cr_info, dict) and (
                    cr_info.get("checked") or cr_info.get("failed") or cr_info.get("skipped")
                    or cr_info.get("missing_region_ids") or cr_info.get("duplicate_region_ids")
                    or cr_info.get("bbox_mismatches") or cr_info.get("empty_critical_regions")
                    or lk_info is not None
                )
            )
            cr_passed = None
            if has_cr:
                cr_passed = not bool(
                    cr_info.get("failed") or cr_info.get("skipped")
                    or cr_info.get("duplicate_region_ids") or cr_info.get("missing_region_ids")
                    or cr_info.get("bbox_mismatches") or cr_info.get("empty_critical_regions")
                    or (isinstance(lk_info, dict) and lk_info.get("spec_errors"))
                )
            compact_rep = {
                "passed": bool(rep.get("passed")),
                "coverage_mode": rep.get("coverage_mode"),
                "overall_pearson": ov.get("pearson") if isinstance(ov, dict) else None,
                "worst_block_pearson": wb.get("pearson") if isinstance(wb, dict) else None,
                "max_patch_mismatch": lp.get("max_12x12_mismatch") if isinstance(lp, dict) else None,
                "critical_passed": cr_passed,
                "ref_sha256": str(rep.get("ref_sha256") or "")[:12],
                "lock_sha256": str((lk_info or {}).get("locked_spec_sha256") or "")[:12] if isinstance(lk_info, dict) else "",
                "out_json": a.out_json or None,
                "out_img": a.out_img or None,
            }
            print(json.dumps(compact_rep, ensure_ascii=False))
        else:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if rep["passed"] else 1
    if a.cmd == "resolve-profile":
        try:
            payload = profile_resolver.resolve_profile(a.profile, a.acceptance, strict=a.strict)
        except Exception as e:
            print(f"UI profile error: {e}", file=sys.stderr)
            return 2
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    if a.cmd == "selftest":
        return selftest.run_selftest(verbose=True)
    return 2


if __name__ == "__main__":
    sys.exit(main())
