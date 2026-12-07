# -*- coding: utf-8 -*-
"""CLI entry (`python uux.py <cmd>` or `uux <cmd>`)."""
import argparse
import json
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

    pa = sub.add_parser("parity", help="compute full-frame + 3x3 block-wise Pearson/MAE visual parity")
    pa.add_argument("--ref", required=True, help="reference screenshot (PNG)")
    pa.add_argument("--cur", required=True, help="current runtime screenshot (PNG)")
    pa.add_argument("--out-img", default="", help="optional side-by-side comparison PNG path")
    pa.add_argument("--out-json", default="", help="optional JSON report path")
    pa.add_argument("--min-overall", type=float, default=0.75)
    pa.add_argument("--min-block", type=float, default=0.60)

    pr = sub.add_parser("resolve-profile", help="verify project ui-profile.md against fingerprint and acceptance SHA-256")
    pr.add_argument("--profile", required=True)
    pr.add_argument("--acceptance", required=True)

    sub.add_parser("selftest", help="run fault-injection self-tests + zero-PII hygiene scan")

    a = ap.parse_args(argv)
    if a.cmd == "verify-spec":
        with open(a.path, encoding="utf-8-sig") as f:
            rep = spec_check.verify_spec_text(f.read())
        print(json.dumps({
            "ok": rep.ok,
            "missing_sections": rep.missing_sections,
            "missing_metrics": rep.missing_metrics,
            "vague_hits": rep.vague_hits,
        }, ensure_ascii=False, indent=2))
        return 0 if rep.ok else 1
    if a.cmd == "parity":
        rep = visual_parity.compare_images(
            a.ref, a.cur, side_by_side_out=a.out_img, json_out=a.out_json,
            min_overall=a.min_overall, min_block=a.min_block,
        )
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if rep["passed"] else 1
    if a.cmd == "resolve-profile":
        try:
            payload = profile_resolver.resolve_profile(a.profile, a.acceptance)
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
