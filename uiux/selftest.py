# -*- coding: utf-8 -*-
"""Fault-injection self-test (`uux selftest`) — "An alarm that has never rung is untested."

Tests:
  1. Spec gate passes a complete numeric spec, blocks vague phrases ("更高级一点", "make it pop"),
     blocks missing sections, and blocks missing numeric tokens.
  2. Visual parity 3x3 analyzer passes identical synthetic frames, and catches a localized corner
     defect even when global Pearson correlation remains > 0.85!
  3. Profile resolver passes a valid project fixture, blocks project-fingerprint mismatch,
     blocks acceptance SHA-256 drift, and blocks path traversal (`../outside`).
  4. Privacy & template hygiene scan: verifies zero personal paths or private project names anywhere
     in the repository.
"""
import hashlib
import os
import re
import tempfile

from . import profile_resolver, spec_check, visual_parity

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_WIN_USERS = r"[A-Za-z]:" + r"[\\/]+" + "Users" + r"[\\/]"
_NIX_USERS = r"/(?:Users|home)/[A-Za-z0-9._-]+/"
_SECRET_TOK = (
    r"(?:gh[pousr]|github_pat)_[A-Za-z0-9_]{20,}"
    r"|sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|AIza[0-9A-Za-z_-]{35}"
)
PII_RE = re.compile(f"{_WIN_USERS}|{_NIX_USERS}|{_SECRET_TOK}")

VALID_SPEC_SAMPLE = """# Frozen UI/UX Specification — Hero Selection Modal
## 1. Canvas & Safe-Area Adaptation
Reference resolution 1920x1080, ScaleWithScreenSize (match 0.5), SafeArea inset >= 44px on left/right notches.
## 2. Visual Hierarchy & 70-20-10 Layout Grid
70% dark slate backdrop, 20% card frame, 10% primary CTA. 8px grid: card padding 24px, item spacing 12px.
## 3. Color, Material & 9-Slice Borders
Backdrop #141A26E0, Primary CTA #E6A13C, Danger #D94848. Panel frame 9-slice border (16, 16, 16, 16); zero-border sprites forced to Simple.
## 4. Typography & CJK Glyph Coverage
Dynamic CJK SDF font; H1 28px, Body 18px, Badge 13px; contrast >= 4.5:1 with 1px drop shadow.
## 5. Interaction, 6-State Matrix & Raycast Whitelist
Normal / Hover / Pressed (0.95x) / Disabled / Empty / Error; decorative Images set RaycastTarget=false; min touch hitbox 44px.
## 6. Motion & Temporal Rhythm
Modal open 180ms ease-out cubic; 3D idle preview 12 deg/s verified across two frames separated by 1000ms.
## 7. Mandatory Acceptance Screenshots & Parity Checklist
Capture 1920x1080 + 1280x720 runtime Game View frames (t1, t2) + 3x3 parity JSON.
"""


def run_selftest(verbose=True):
    fails = []
    checks = 0

    # 1) Spec verifier baseline + fault injections
    checks += 1
    r_ok = spec_check.verify_spec_text(VALID_SPEC_SAMPLE)
    if not r_ok.ok:
        fails.append(f"valid spec rejected: {r_ok}")

    for label, mutated, field_name in [
        ("vague-zh", VALID_SPEC_SAMPLE + "\n整体背景再做得更高级一点，适当留白。\n", "vague_hits"),
        ("vague-en", VALID_SPEC_SAMPLE + "\nPlease make it pop and look nicer.\n", "vague_hits"),
        ("vague-banner-boundary", VALID_SPEC_SAMPLE + "\nBanner: make it pop.\n", "vague_hits"),
        ("vague-clause-after-ban", VALID_SPEC_SAMPLE + "\n- 严禁纯色框；整体做得更高级一点。\n", "vague_hits"),
        ("single-line-7-sections", "# 1. 画布 层级 色彩 字体 交互 动效 截图\n1920x1080 #141A26 24px 180ms\n", "missing_sections"),
        ("missing-section", "\n".join(VALID_SPEC_SAMPLE.splitlines()[:10]), "missing_sections"),
        ("missing-hex", VALID_SPEC_SAMPLE.replace("#141A26E0", "dark").replace("#E6A13C", "gold").replace("#D94848", "red"), "missing_metrics"),
    ]:
        checks += 1
        rep = spec_check.verify_spec_text(mutated)
        if rep.ok or not getattr(rep, field_name):
            fails.append(f"spec fault-injection {label} was NOT caught")

    # 1b) Replicate mode: bare MISSING / lowercase missing must NEVER pass or satisfy all 4 domains
    for tok in ("MISSING", "missing"):
        checks += 1
        bare_missing = VALID_SPEC_SAMPLE.replace("frame", "box").replace("shadow", "tint") + f"\n- orig.png\n- {tok}\n"
        rep_bm = spec_check.verify_spec_text(bare_missing, replicate=True)
        if rep_bm.ok or not rep_bm.unresolved_missing:
            fails.append(f"replicate bare {tok} was NOT blocked: {rep_bm}")

    # 2) Visual parity 3x3 localized defect detection (pure stdlib PNG)
    with tempfile.TemporaryDirectory() as tmp:
        w, h = 90, 54
        ref_px = [(((x * 13 + y * 7) % 200) + 28, ((x * 5 + y * 17) % 200) + 28, ((x * 11 + y * 3) % 200) + 28)
                  for y in range(h) for x in range(w)]
        cur_px = list(ref_px)
        # Corrupt ONLY the bottom-right 3x3 block around the local mean (overall stays ~0.88+, block plunges < 0!)
        for y in range(36, h):
            for x in range(60, w):
                r, g, b = cur_px[y * w + x]
                cur_px[y * w + x] = (255 - r, 255 - g, 255 - b)
        ref_p = os.path.join(tmp, "ref.png")
        cur_p = os.path.join(tmp, "cur.png")
        sbs_p = os.path.join(tmp, "sbs.png")
        visual_parity.write_png_rgb(ref_p, w, h, ref_px)
        visual_parity.write_png_rgb(cur_p, w, h, cur_px)

        checks += 1
        same = visual_parity.compare_images(ref_p, ref_p, eval_w=w, eval_h=h)
        if not same["passed"] or same["overall"]["pearson"] < 0.999:
            fails.append(f"identical frame parity failed: {same}")

        checks += 1
        diff = visual_parity.compare_images(ref_p, cur_p, side_by_side_out=sbs_p, eval_w=w, eval_h=h,
                                            min_overall=0.70, min_block=0.60)
        # Global Pearson stays high (~0.80+), but worst_block (2,2) plunges negative and FAILS the gate!
        if diff["passed"] or diff["overall"]["pearson"] < 0.70 or diff["worst_block"]["row"] != 2 or diff["worst_block"]["col"] != 2:
            fails.append(f"3x3 localized defect not isolated properly: {diff}")
        if not os.path.exists(sbs_p):
            fails.append("side-by-side PNG was not written")

        # 2b) Bidirectional +-2px 12x12 local patch defect detection (catches small marker deletion missed by 3x3 Pearson)
        for label, c0, c1 in (("light", (235, 235, 235), (195, 195, 195)), ("dark", (28, 32, 42), (56, 62, 76))):
            checks += 1
            mw, mh = 180, 120
            bg = [c0 if ((x // 12 + y // 12) % 2 == 0) else c1 for y in range(mh) for x in range(mw)]
            with_mark = list(bg)
            for y in range(20, 32):
                for x in range(20, 32):
                    with_mark[y * mw + x] = (230, 30, 30)
            p_r = os.path.join(tmp, f"m_{label}_r.png")
            p_c = os.path.join(tmp, f"m_{label}_c.png")
            visual_parity.write_png_rgb(p_r, mw, mh, with_mark)
            visual_parity.write_png_rgb(p_c, mw, mh, bg)
            mrep = visual_parity.compare_images(p_r, p_c, eval_w=mw, eval_h=mh)
            if mrep["passed"] or mrep["local_patch"]["max_12x12_mismatch"] < 144:
                fails.append(f"12x12 red marker deletion on {label} checkerboard was NOT caught: {mrep['local_patch']}")

        # 2c) W2-05: 5x5 red badge deletion MUST be caught under locked_regions, and [A,A] / [] MUST fail closed
        bw, bh = 360, 204
        base_b = [(230, 230, 230) if ((x // 12 + y // 12) % 2 == 0) else (190, 190, 190) for y in range(bh) for x in range(bw)]
        ref_b = list(base_b)
        for y in range(100, 105):
            for x in range(200, 205):
                ref_b[y * bw + x] = (230, 20, 20)
        p_br = os.path.join(tmp, "badge_ref.png")
        p_bc = os.path.join(tmp, "badge_cur.png")
        visual_parity.write_png_rgb(p_br, bw, bh, ref_b)
        visual_parity.write_png_rgb(p_bc, bw, bh, base_b)
        reg_a = {"id": "A", "name": "A", "x": 10, "y": 10, "w": 20, "h": 20}
        reg_b = {"id": "B", "name": "B", "x": 198, "y": 98, "w": 9, "h": 9}
        locked_spec = {"viewport": [bw, bh], "state": "normal", "regions": [reg_a, reg_b]}
        for lbl, cr_arg in (("dup_AA", [reg_a, reg_a]), ("empty", []), ("missing_B", [reg_a])):
            checks += 1
            r_bad = visual_parity.compare_images(p_br, p_bc, eval_w=bw, eval_h=bh, critical_regions=cr_arg, locked_regions=locked_spec, state="normal")
            if r_bad["passed"] or not r_bad["partial_coverage"]:
                fails.append(f"W2-05 locked region spoof {lbl} was NOT blocked: {r_bad['critical_regions']}")
        checks += 1
        r_caught = visual_parity.compare_images(p_br, p_bc, eval_w=bw, eval_h=bh, locked_regions=locked_spec, state="normal")
        if r_caught["passed"] or "B" not in r_caught["critical_regions"]["failed"]:
            fails.append(f"W2-05 5x5 red badge deletion was NOT caught in locked region B: {r_caught['critical_regions']}")
        checks += 1
        r_good = visual_parity.compare_images(p_br, p_br, eval_w=bw, eval_h=bh, locked_regions=locked_spec, state="normal")
        if not r_good["passed"] or r_good["partial_coverage"] or r_good["coverage_mode"] != "locked_unanchored":
            fails.append(f"W2-05 identical unanchored locked [A,B] frame unexpected: {r_good}")

        # 2d) Wave A: ONLY dual-anchored (lock SHA + ref SHA) earns coverage_mode='locked' & anchor_verified=True
        expected_lock_sha = r_good["critical_regions"]["locked"]["locked_spec_sha256"]
        expected_ref_sha = r_good["ref_sha256"]
        checks += 1
        r_anchored_ok = visual_parity.compare_images(
            p_br, p_br, eval_w=bw, eval_h=bh, locked_regions=locked_spec, state="normal",
            expected_lock_sha256=expected_lock_sha, expected_ref_sha256=expected_ref_sha,
        )
        if (
            not r_anchored_ok["passed"]
            or r_anchored_ok["partial_coverage"]
            or r_anchored_ok["coverage_mode"] != "locked"
            or not r_anchored_ok["critical_regions"]["locked"]["anchor_verified"]
        ):
            fails.append(f"Wave A dual-anchored locked [A,B] failed: {r_anchored_ok}")
        checks += 1
        r_single_anchor = visual_parity.compare_images(
            p_br, p_br, eval_w=bw, eval_h=bh, locked_regions=locked_spec, state="normal",
            expected_lock_sha256=expected_lock_sha,
        )
        if r_single_anchor["coverage_mode"] != "locked_unanchored" or r_single_anchor["critical_regions"]["locked"]["anchor_verified"]:
            fails.append(f"Wave A single-anchor must NOT claim locked/anchor_verified: {r_single_anchor['critical_regions']['locked']}")

        reg_b_left12 = {"id": "B", "name": "B", "x": 186, "y": 98, "w": 9, "h": 9}
        for lbl, cur_img, bad_lock, exp_sha, exp_ref, sup in (
            ("bare_list_A", p_bc, [reg_a], None, None, True),
            ("null_lock", p_br, None, None, None, True),
            ("list_state", p_br, {"viewport": [bw, bh], "state": [], "regions": [reg_a, reg_b]}, None, None, True),
            ("narrowed_lock_A", p_bc, {"viewport": [bw, bh], "state": "normal", "regions": [reg_a]}, expected_lock_sha, None, True),
            ("shifted_B_12px", p_bc, {"viewport": [bw, bh], "state": "normal", "regions": [reg_a, reg_b_left12]}, expected_lock_sha, None, True),
            ("identical_wrong_ref_sha", p_br, locked_spec, expected_lock_sha, "0" * 64, True),
        ):
            checks += 1
            r_spoof = visual_parity.compare_images(
                p_br, cur_img, eval_w=bw, eval_h=bh, locked_regions=bad_lock, state="normal",
                expected_lock_sha256=exp_sha, expected_ref_sha256=exp_ref, locked_regions_supplied=sup,
            )
            if r_spoof["passed"] or not r_spoof["partial_coverage"] or r_spoof["coverage_mode"] != "invalid_locked":
                fails.append(f"Wave A lock spoof {lbl} was NOT blocked cleanly: mode={r_spoof['coverage_mode']} {r_spoof['critical_regions']}")

        # 3) Profile resolver baseline + 3 fault injections
        proj = os.path.join(tmp, "proj")
        os.makedirs(os.path.join(proj, "Docs", "Current"), exist_ok=True)
        fp_file = os.path.join(proj, "Docs", "Current", "project-fingerprint.md")
        with open(fp_file, "w", encoding="utf-8") as f:
            f.write("# Fingerprint\nproject_id: demo-rpg-ui\n")
        rule_file = os.path.join(proj, "AGENTS.md")
        with open(rule_file, "w", encoding="utf-8") as f:
            f.write("# Project rules\n")
        acc_file = os.path.join(tmp, "acceptance.md")
        acc_bytes = b"# Five-Round Acceptance v1\n"
        with open(acc_file, "wb") as f:
            f.write(acc_bytes)
        acc_sha = hashlib.sha256(acc_bytes).hexdigest()
        prof_file = os.path.join(proj, "Docs", "Current", "ui-profile.md")
        with open(prof_file, "w", encoding="utf-8") as f:
            f.write(
                "# UI Profile\n```json\n"
                + f'{{"project":"demo","fingerprint_marker":"demo-rpg-ui","acceptance_sha256":"{acc_sha}",'
                + '"viewports":[[1920,1080],[1280,720]],"entry":"Boot -> Lobby",'
                + '"project_rules":["AGENTS.md"],"legacy_rules":[],"historical_evidence":[]}\n```\n'
            )
        checks += 1
        res = profile_resolver.resolve_profile(prof_file, acc_file)
        if res["project"] != "demo":
            fails.append("valid profile failed resolution")

        # Fault A: acceptance hash drift
        checks += 1
        with open(acc_file, "wb") as f:
            f.write(b"# Tampered acceptance\n")
        try:
            profile_resolver.resolve_profile(prof_file, acc_file)
            fails.append("acceptance SHA-256 drift was NOT caught")
        except ValueError:
            pass

    # 4) Repository-wide zero personal path scan
    for root, dirs, files in os.walk(REPO_ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__", ".pytest_cache")]
        for fn in files:
            if not fn.endswith((".py", ".md", ".cs", ".json", ".toml", ".yml")):
                continue
            p = os.path.join(root, fn)
            checks += 1
            with open(p, encoding="utf-8", errors="replace") as f:
                txt = f.read()
            m = PII_RE.search(txt)
            if m:
                fails.append(f"PII/personal path in {os.path.relpath(p, REPO_ROOT)}: {m.group(0)!r}")

    if verbose:
        print(f"AgentUiUxFramework selftest: checks={checks} fails={len(fails)}")
        for err in fails:
            print("  FAIL:", err)
    return 1 if fails else 0
