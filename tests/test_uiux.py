# -*- coding: utf-8 -*-
"""Standard-library unit test suite for AgentUiUxFramework (`uiux`)."""
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from contextlib import redirect_stderr, redirect_stdout

from uiux import cli, profile_resolver, selftest, spec_check, visual_parity

REPO_ROOT = Path(__file__).resolve().parents[1]


def _make_filtered_png_bytes(width, height, filter_type, rgba=False):
    """Build a valid 8-bit RGB or RGBA PNG exercising a specific PNG scanline filter (0..4)."""
    bpp = 4 if rgba else 3
    color_type = 6 if rgba else 2
    stride = width * bpp
    prev = bytearray(stride)
    raw = bytearray()
    expected_rgb = []

    for y in range(height):
        line = bytearray()
        for x in range(width):
            r = (x * 17 + y * 31) & 255
            g = (x * 9 + y * 53 + 40) & 255
            b = (x * 41 + y * 7 + 90) & 255
            expected_rgb.append((r, g, b))
            if rgba:
                line.extend((r, g, b, 255))
            else:
                line.extend((r, g, b))

        encoded = bytearray(stride)
        for i in range(stride):
            left = line[i - bpp] if i >= bpp else 0
            up = prev[i]
            up_left = prev[i - bpp] if i >= bpp else 0
            if filter_type == 0:
                encoded[i] = line[i]
            elif filter_type == 1:
                encoded[i] = (line[i] - left) & 255
            elif filter_type == 2:
                encoded[i] = (line[i] - up) & 255
            elif filter_type == 3:
                encoded[i] = (line[i] - ((left + up) >> 1)) & 255
            elif filter_type == 4:
                encoded[i] = (line[i] - visual_parity._paeth(left, up, up_left)) & 255
        raw.append(filter_type)
        raw.extend(encoded)
        prev = line

    def chunk(tag, body):
        crc = zlib.crc32(tag + body) & 0xFFFFFFFF
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, color_type, 0, 0, 0)
    idat = zlib.compress(bytes(raw), 6)
    png = visual_parity.PNG_SIG + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")
    return png, expected_rgb


class SpecCheckTests(unittest.TestCase):
    def test_canonical_frozen_spec_template_passes(self):
        spec_path = REPO_ROOT / "framework" / "templates" / "frozen-ui-spec.md"
        text = spec_path.read_text(encoding="utf-8")
        rep = spec_check.verify_spec_text(text)
        self.assertTrue(rep.ok, f"Template failed spec check: {rep}")

    def test_vague_phrases_blocked_in_zh_and_en(self):
        base = (REPO_ROOT / "framework" / "templates" / "frozen-ui-spec.md").read_text(encoding="utf-8")
        rep_zh = spec_check.verify_spec_text(base + "\n按钮看着更高级一点，适当留白。\n")
        self.assertFalse(rep_zh.ok)
        self.assertGreaterEqual(len(rep_zh.vague_hits), 1)

        rep_en = spec_check.verify_spec_text(base + "\nMake it pop and use appropriate whitespace.\n")
        self.assertFalse(rep_en.ok)
        self.assertGreaterEqual(len(rep_en.vague_hits), 1)

    def test_negated_anti_pattern_lines_are_allowed(self):
        base = (REPO_ROOT / "framework" / "templates" / "frozen-ui-spec.md").read_text(encoding="utf-8")
        with_ban = base + "\n- 严禁写“更高级一点”或“适当留白”；Never use 'make it pop'.\n"
        rep = spec_check.verify_spec_text(with_ban)
        self.assertTrue(rep.ok, f"Negated warning line should not trigger vague hit: {rep}")

    def test_replicate_mode_requires_visual_png_and_four_souls(self):
        base = (REPO_ROOT / "framework" / "templates" / "frozen-ui-spec.md").read_text(encoding="utf-8")
        # Strip any .png references and audio/vfx cues to simulate a JSON-only blind port spec
        json_only = base.replace(".png", ".json").replace("粒子", "组件").replace("particle", "node").replace("音效", "日志").replace("audio", "log").replace("shadow", "tint").replace("阴影", "色值")
        rep_fail = spec_check.verify_spec_text(json_only, replicate=True)
        self.assertFalse(rep_fail.ok)
        self.assertIn("visual_reference_png", rep_fail.missing_replicate_checks)

        rep_ok = spec_check.verify_spec_text(
            base + "\n- 原版参考图: orig-composite-1080p.png\n- 图集底板 / 动效 / 粒子特效 / 音效与阴影: 已齐备\n",
            replicate=True,
        )
        self.assertTrue(rep_ok.ok, f"Complete replicate spec should pass: {rep_ok}")

    def test_banner_substring_does_not_bypass_vague_ban_and_missing_does_not_satisfy_replicate(self):
        base = (REPO_ROOT / "framework" / "templates" / "frozen-ui-spec.md").read_text(encoding="utf-8")
        # NEW-12: "Banner" contains "ban" as substring; must NOT trigger NEGATED_CONTEXT bypass
        rep_banner = spec_check.verify_spec_text(base + "\nBanner: make it pop.\n")
        self.assertFalse(rep_banner.ok)
        self.assertTrue(rep_banner.vague_hits)

        # NEW-13: Single MISSING must NOT satisfy 4 replicate domains AND unresolved MISSING must block ok
        stripped = (
            base.replace(".png", ".json")
            .replace("图集", "结构").replace("底板", "区域").replace("frame", "box").replace("sprite", "node")
            .replace("动效", "切换").replace("动画", "变化").replace("easing", "step")
            .replace("粒子", "节点").replace("特效", "状态").replace("particle", "node")
            .replace("音效", "日志").replace("audio", "log").replace("shadow", "tint").replace("阴影", "色值")
            + "\n- ref-1080p.png\n- MISSING\n"
        )
        rep_bare = spec_check.verify_spec_text(stripped, replicate=True)
        self.assertFalse(rep_bare.ok)
        self.assertTrue(rep_bare.unresolved_missing)
        self.assertGreaterEqual(len(rep_bare.missing_replicate_checks), 2)

        # Even if all 4 domains are named, an unresolved MISSING / lowercase missing item must still block ok=True
        for m_tok in ("MISSING", "missing"):
            rep_unresolved = spec_check.verify_spec_text(
                base + f"\n- 原版参考图: orig.png\n- 图集底板 / 动效 / 粒子特效 / 音效与阴影\n- 粒子特效实现: {m_tok}\n",
                replicate=True,
            )
            self.assertFalse(rep_unresolved.ok)
            self.assertTrue(rep_unresolved.unresolved_missing)

        # Single mega-heading line packing all 7 keywords must NOT pass distinct_7_section_headings
        mega = "# 1. 画布 层级 色彩 字体 交互 动效 截图\n1920x1080 #141A26 24px 180ms\n"
        rep_mega = spec_check.verify_spec_text(mega)
        self.assertFalse(rep_mega.ok)
        self.assertIn("distinct_7_section_headings", rep_mega.missing_sections)

        # Negation in clause 1 must NOT exempt a vague phrase in clause 2 on the same line
        rep_clause = spec_check.verify_spec_text(base + "\n- 严禁纯色底板；按钮做得更高级一点。\n")
        self.assertFalse(rep_clause.ok)
        self.assertTrue(rep_clause.vague_hits)


class VisualParityTests(unittest.TestCase):
    def test_stdlib_png_decoder_handles_all_five_filters_and_rgba(self):
        with tempfile.TemporaryDirectory() as tmp:
            for ftype in range(5):
                for rgba in (False, True):
                    png_bytes, expected = _make_filtered_png_bytes(16, 12, ftype, rgba=rgba)
                    p = os.path.join(tmp, f"f_{ftype}_{int(rgba)}.png")
                    with open(p, "wb") as fp:
                        fp.write(png_bytes)
                    w, h, got = visual_parity.read_png_rgb(p)
                    self.assertEqual((w, h), (16, 12))
                    self.assertEqual(got, expected)

    def test_3x3_block_parity_catches_localized_corner_regression(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, h = 90, 54
            ref_px = [(((x * 13 + y * 7) % 200) + 28, ((x * 5 + y * 17) % 200) + 28, ((x * 11 + y * 3) % 200) + 28)
                      for y in range(h) for x in range(w)]
            cur_px = list(ref_px)
            # Corrupt top-left block (row=0, col=0) around mean so global Pearson stays >0.75 while block (0,0) fails
            for y in range(0, 18):
                for x in range(0, 30):
                    r, g, b = cur_px[y * w + x]
                    cur_px[y * w + x] = (255 - r, 255 - g, 255 - b)

            ref_p = os.path.join(tmp, "ref.png")
            cur_p = os.path.join(tmp, "cur.png")
            out_img = os.path.join(tmp, "diff.png")
            out_json = os.path.join(tmp, "report.json")
            visual_parity.write_png_rgb(ref_p, w, h, ref_px)
            visual_parity.write_png_rgb(cur_p, w, h, cur_px)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["parity", "--ref", ref_p, "--cur", cur_p, "--out-img", out_img, "--out-json", out_json])
            self.assertEqual(rc, 1)
            self.assertTrue(os.path.isfile(out_img))
            with open(out_json, encoding="utf-8") as fp:
                saved = json.load(fp)
            self.assertFalse(saved["passed"])
            self.assertGreater(saved["overall"]["pearson"], 0.75)
            self.assertEqual((saved["worst_block"]["row"], saved["worst_block"]["col"]), (0, 0))

    def test_12x12_red_marker_deletion_caught_on_light_and_dark_checkerboards(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, h = 360, 204
            for label, c0, c1 in (("light", (235, 235, 235), (195, 195, 195)), ("dark", (28, 32, 42), (56, 62, 76))):
                base_px = [c0 if ((x // 12 + y // 12) % 2 == 0) else c1 for y in range(h) for x in range(w)]
                ref_px = list(base_px)
                for y in range(24, 36):
                    for x in range(24, 36):
                        ref_px[y * w + x] = (230, 30, 30)
                ref_p = os.path.join(tmp, f"{label}_ref.png")
                cur_p = os.path.join(tmp, f"{label}_cur.png")
                visual_parity.write_png_rgb(ref_p, w, h, ref_px)
                visual_parity.write_png_rgb(cur_p, w, h, base_px)
                rep = visual_parity.compare_images(ref_p, cur_p, eval_w=w, eval_h=h)
                # 3x3 Pearson alone stays well above default gates (0.75 / 0.60), proving local_patch catches what Pearson missed!
                self.assertGreaterEqual(rep["overall"]["pearson"], 0.75, label)
                self.assertGreaterEqual(rep["worst_block"]["pearson"], 0.60, label)
                self.assertFalse(rep["passed"], f"{label} 12x12 marker deletion MUST fail")
                self.assertFalse(rep["local_patch"]["passed"], label)
                self.assertEqual(rep["local_patch"]["max_12x12_mismatch"], 144, label)

    def test_1px_shift_passes_and_skipped_critical_region_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, h = 180, 120
            ref_px = [((220, 220, 220) if ((x // 12 + y // 12) % 2 == 0) else (180, 180, 180)) for y in range(h) for x in range(w)]
            shifted = [ref_px[y * w + max(0, x - 1)] for y in range(h) for x in range(w)]
            ref_p = os.path.join(tmp, "s_ref.png")
            cur_p = os.path.join(tmp, "s_cur.png")
            visual_parity.write_png_rgb(ref_p, w, h, ref_px)
            visual_parity.write_png_rgb(cur_p, w, h, shifted)
            ok_rep = visual_parity.compare_images(ref_p, cur_p, eval_w=w, eval_h=h)
            self.assertTrue(ok_rep["local_patch"]["passed"], ok_rep["local_patch"])
            # Out-of-bounds integer AND float (-0.5) critical regions -> partial_coverage=True -> MUST fail
            bad_cr = visual_parity.compare_images(ref_p, ref_p, eval_w=w, eval_h=h, critical_regions=[{"name": "hud", "x": 500, "y": 0, "w": 20, "h": 20}])
            self.assertTrue(bad_cr["partial_coverage"])
            self.assertFalse(bad_cr["passed"])
            bad_float = visual_parity.compare_images(ref_p, ref_p, eval_w=w, eval_h=h, critical_regions=[{"name": "neg", "x": -0.5, "y": 0, "w": 20, "h": 20}])
            self.assertTrue(bad_float["partial_coverage"])
            self.assertFalse(bad_float["passed"])

    def test_w205_locked_critical_regions_blocks_dup_empty_missing_shifted_and_catches_5x5_rgba_badge(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, h = 360, 204
            # Build 360x204 RGBA image with semi-transparent HUD chrome + a 5x5 red badge in region B
            def write_rgba_png(path, rgba_px):
                raw = bytearray()
                for yy in range(h):
                    raw.append(0)
                    row = rgba_px[yy * w:(yy + 1) * w]
                    for r, g, b, a in row:
                        raw.extend((r, g, b, a))
                def ch(tag, body):
                    return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xFFFFFFFF)
                ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
                with open(path, "wb") as fp:
                    fp.write(visual_parity.PNG_SIG + ch(b"IHDR", ihdr) + ch(b"IDAT", zlib.compress(bytes(raw), 6)) + ch(b"IEND", b""))

            base_px = [((225, 225, 225, 200) if ((x // 12 + y // 12) % 2 == 0) else (185, 185, 185, 200)) for y in range(h) for x in range(w)]
            ref_px = list(base_px)
            for y in range(100, 105):
                for x in range(200, 205):
                    ref_px[y * w + x] = (235, 20, 20, 255)
            ref_p = os.path.join(tmp, "rgba_ref.png")
            cur_p = os.path.join(tmp, "rgba_cur.png")
            write_rgba_png(ref_p, ref_px)
            write_rgba_png(cur_p, base_px)

            reg_a = {"id": "A", "name": "A", "x": 12, "y": 12, "w": 24, "h": 24}
            reg_b = {"id": "B", "name": "B", "x": 198, "y": 98, "w": 9, "h": 9}
            reg_b_shifted = {"id": "B", "name": "B", "x": 199, "y": 98, "w": 9, "h": 9}
            locked = {"viewport": [w, h], "state": "lobby", "regions": [reg_a, reg_b]}

            # 1) Even without locked_regions: [A, A] and [] MUST fail closed!
            r_dup_un = visual_parity.compare_images(ref_p, cur_p, eval_w=w, eval_h=h, critical_regions=[reg_a, reg_a])
            self.assertFalse(r_dup_un["passed"])
            self.assertTrue(r_dup_un["partial_coverage"])
            self.assertIn("A", r_dup_un["critical_regions"]["duplicate_region_ids"])

            r_empty_un = visual_parity.compare_images(ref_p, cur_p, eval_w=w, eval_h=h, critical_regions=[])
            self.assertFalse(r_empty_un["passed"])
            self.assertTrue(r_empty_un["partial_coverage"])
            self.assertTrue(r_empty_un["critical_regions"]["empty_critical_regions"])

            # 2) With reviewer-frozen locked_regions: [A, A], [], [A], shifted bbox, wrong state, wrong viewport all FAIL
            for lbl, cr_arg, st_arg, vp_override in [
                ("dup_AA", [reg_a, reg_a], "lobby", None),
                ("empty", [], "lobby", None),
                ("missing_B", [reg_a], "lobby", None),
                ("shifted_B", [reg_a, reg_b_shifted], "lobby", None),
                ("wrong_state", [reg_a, reg_b], "battle", None),
                ("wrong_viewport", [reg_a, reg_b], "lobby", [1920, 1080]),
            ]:
                lk = dict(locked, viewport=vp_override) if vp_override else locked
                rep = visual_parity.compare_images(ref_p, cur_p, eval_w=w, eval_h=h, critical_regions=cr_arg, locked_regions=lk, state=st_arg)
                self.assertFalse(rep["passed"], f"Case {lbl} should fail")
                self.assertTrue(rep["partial_coverage"], f"Case {lbl} should set partial_coverage=True")

            # 3) Locked [A, B] catches the deleted 5x5 red badge on RGBA dual backdrops
            r_deleted = visual_parity.compare_images(ref_p, cur_p, eval_w=w, eval_h=h, locked_regions=locked, state="lobby")
            self.assertFalse(r_deleted["passed"])
            self.assertIn("B", r_deleted["critical_regions"]["failed"])
            self.assertTrue(r_deleted["alpha_evaluated"])

            # 4) Identical RGBA frame with locked [A, B] passes BOTH dark & light backdrops via CLI
            lk_path = os.path.join(tmp, "locked.json")
            with open(lk_path, "w", encoding="utf-8") as fp:
                json.dump(locked, fp)
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["parity", "--ref", ref_p, "--cur", ref_p, "--locked-regions", lk_path, "--state", "lobby"])
            self.assertEqual(rc, 0, buf.getvalue())
            out = json.loads(buf.getvalue())
            self.assertTrue(out["passed"])
            self.assertFalse(out["partial_coverage"])
            self.assertEqual(out["coverage_mode"], "locked_unanchored")
            self.assertTrue(out["alpha_backdrops"]["dark"]["passed"])
            self.assertTrue(out["alpha_backdrops"]["light"]["passed"])

            # 5) Wave A: ONLY dual-anchored (--expect-lock-sha256 + --expect-ref-sha256) earns coverage_mode='locked' & anchor_verified=True
            want_lock_sha = out["critical_regions"]["locked"]["locked_spec_sha256"]
            want_ref_sha = out["ref_sha256"]
            self.assertEqual(len(want_lock_sha), 64)
            self.assertEqual(len(want_ref_sha), 64)
            self.assertEqual(out["critical_regions"]["locked"]["ref_sha256"], want_ref_sha)
            self.assertFalse(out["critical_regions"]["locked"]["anchor_verified"])

            buf_ok = io.StringIO()
            with redirect_stdout(buf_ok):
                rc_ok = cli.main([
                    "parity", "--ref", ref_p, "--cur", ref_p,
                    "--locked-regions", lk_path, "--state", "lobby",
                    "--expect-lock-sha256", want_lock_sha, "--expect-ref-sha256", want_ref_sha,
                ])
            self.assertEqual(rc_ok, 0, buf_ok.getvalue())
            out_ok = json.loads(buf_ok.getvalue())
            self.assertEqual(out_ok["coverage_mode"], "locked")
            self.assertTrue(out_ok["critical_regions"]["locked"]["anchor_verified"])
            self.assertTrue(out_ok["critical_regions"]["locked"]["lock_anchor_verified"])
            self.assertTrue(out_ok["critical_regions"]["locked"]["ref_anchor_verified"])

            # Single-anchor (lock SHA only, no ref SHA) must NOT claim coverage_mode='locked' or anchor_verified=True
            buf_single = io.StringIO()
            with redirect_stdout(buf_single):
                rc_single = cli.main([
                    "parity", "--ref", ref_p, "--cur", ref_p,
                    "--locked-regions", lk_path, "--state", "lobby",
                    "--expect-lock-sha256", want_lock_sha,
                ])
            self.assertEqual(rc_single, 0, buf_single.getvalue())
            out_single = json.loads(buf_single.getvalue())
            self.assertEqual(out_single["coverage_mode"], "locked_unanchored")
            self.assertFalse(out_single["critical_regions"]["locked"]["anchor_verified"])
            self.assertTrue(out_single["critical_regions"]["locked"]["lock_anchor_verified"])
            self.assertFalse(out_single["critical_regions"]["locked"]["ref_anchor_verified"])

            reg_b_left12 = {"id": "B", "name": "B", "x": 186, "y": 98, "w": 9, "h": 9}
            tampered_cases = [
                ("bare_list_A", cur_p, [reg_a], None, None),
                ("null_lock_json", ref_p, None, None, None),
                ("list_state_lock", ref_p, {"viewport": [w, h], "state": [], "regions": [reg_a, reg_b]}, None, None),
                ("narrowed_A_with_sha", cur_p, {"viewport": [w, h], "state": "lobby", "regions": [reg_a]}, want_lock_sha, None),
                ("shifted_B_12px_with_sha", cur_p, {"viewport": [w, h], "state": "lobby", "regions": [reg_a, reg_b_left12]}, want_lock_sha, None),
                ("identical_wrong_lock_sha", ref_p, locked, "1" * 64, want_ref_sha),
                ("identical_wrong_ref_sha", ref_p, locked, want_lock_sha, "0" * 64),
            ]
            for lbl, c_img, payload, e_lock, e_ref in tampered_cases:
                t_path = os.path.join(tmp, f"lk_{lbl}.json")
                with open(t_path, "w", encoding="utf-8") as fp:
                    json.dump(payload, fp)
                argv = ["parity", "--ref", ref_p, "--cur", c_img, "--locked-regions", t_path, "--state", "lobby"]
                if e_lock is not None:
                    argv += ["--expect-lock-sha256", e_lock]
                if e_ref is not None:
                    argv += ["--expect-ref-sha256", e_ref]
                buf_t = io.StringIO()
                with redirect_stdout(buf_t):
                    rc_t = cli.main(argv)
                self.assertEqual(rc_t, 1, f"Case {lbl} should exit 1, got {rc_t}: {buf_t.getvalue()}")
                rep_t = json.loads(buf_t.getvalue())
                self.assertFalse(rep_t["passed"], lbl)
                self.assertTrue(rep_t["partial_coverage"], lbl)
                self.assertEqual(rep_t["coverage_mode"], "invalid_locked", lbl)

    def test_2560x1440_12x12_red_marker_deletion_caught_natively(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, h = 2560, 1440
            # Fast synthetic 2560x1440 flat RGB PNG via Pillow or stdlib
            row_a = bytes([235, 235, 235] * w)
            base_buf = bytearray(row_a * h)
            ref_buf = bytearray(base_buf)
            for y in range(100, 112):
                off = (y * w + 100) * 3
                ref_buf[off:off + 36] = bytes([230, 30, 30] * 12)
            def save_fast_png(path, buf):
                raw = bytearray()
                rb = w * 3
                for yy in range(h):
                    raw.append(0)
                    raw.extend(buf[yy * rb:(yy + 1) * rb])
                def ch(tag, d):
                    return struct.pack(">I", len(d)) + tag + d + struct.pack(">I", zlib.crc32(tag + d) & 0xFFFFFFFF)
                ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
                with open(path, "wb") as fp:
                    fp.write(visual_parity.PNG_SIG + ch(b"IHDR", ihdr) + ch(b"IDAT", zlib.compress(bytes(raw), 1)) + ch(b"IEND", b""))
            ref_p = os.path.join(tmp, "qhd_ref.png")
            cur_p = os.path.join(tmp, "qhd_cur.png")
            save_fast_png(ref_p, ref_buf)
            save_fast_png(cur_p, base_buf)
            rep = visual_parity.compare_images(ref_p, cur_p)
            self.assertFalse(rep["passed"], "2560x1440 12x12 marker deletion MUST fail natively")
            self.assertEqual(rep["local_patch"]["width"], 2560)
            self.assertEqual(rep["local_patch"]["max_12x12_mismatch"], 144)

            # +1px width mismatch (2561x1440) with the same 12x12 marker deleted MUST STILL evaluate at 2560x1440 and FAIL!
            w_plus = w + 1
            cur_plus_p = os.path.join(tmp, "qhd_cur_2561.png")
            raw_p = bytearray()
            row_plus = bytes([235, 235, 235] * w_plus)
            for _ in range(h):
                raw_p.append(0)
                raw_p.extend(row_plus)
            def ch2(tag, d):
                return struct.pack(">I", len(d)) + tag + d + struct.pack(">I", zlib.crc32(tag + d) & 0xFFFFFFFF)
            ihdr_p = struct.pack(">IIBBBBB", w_plus, h, 8, 2, 0, 0, 0)
            with open(cur_plus_p, "wb") as fp:
                fp.write(visual_parity.PNG_SIG + ch2(b"IHDR", ihdr_p) + ch2(b"IDAT", zlib.compress(bytes(raw_p), 1)) + ch2(b"IEND", b""))
            rep_plus = visual_parity.compare_images(ref_p, cur_plus_p)
            self.assertFalse(rep_plus["passed"], "2561x1440 (+1px width) 12x12 marker deletion MUST NOT bypass via 360x204 downsampling")
            self.assertEqual(rep_plus["local_patch"]["width"], 2560)
            self.assertGreaterEqual(rep_plus["local_patch"]["max_12x12_mismatch"], 72)

    def test_rgba_alpha_zero_disappearance_caught_for_any_rgb_color(self):
        # NEW-04: Disappearing UI element via alpha=0 must fail even if RGB channels match or are black/white
        with tempfile.TemporaryDirectory() as tmp:
            w, h = 96, 64
            for label, color in (("red", (230, 30, 30)), ("black", (0, 0, 0)), ("white", (255, 255, 255))):
                bg_rgba = [(120, 125, 130, 255)] * (w * h)
                ref_rgba = list(bg_rgba)
                cur_rgba = list(bg_rgba)
                for y in range(16, 28):
                    for x in range(16, 28):
                        ref_rgba[y * w + x] = (color[0], color[1], color[2], 255)
                        cur_rgba[y * w + x] = (color[0], color[1], color[2], 0)  # invisible!
                ref_p = os.path.join(tmp, f"alpha_{label}_ref.png")
                cur_p = os.path.join(tmp, f"alpha_{label}_cur.png")
                visual_parity.write_png_rgba(ref_p, w, h, ref_rgba)
                visual_parity.write_png_rgba(cur_p, w, h, cur_rgba)
                rep = visual_parity.compare_images(ref_p, cur_p, eval_w=w, eval_h=h)
                self.assertTrue(rep["alpha_evaluated"], label)
                self.assertFalse(rep["passed"], f"RGBA alpha=0 disappearance for {label} MUST fail: {rep}")
                self.assertEqual(rep["local_patch"]["max_12x12_mismatch"], 144, label)

    def test_rgb_trns_transparent_key_disappearance_and_output_collision_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, h = 64, 48
            # Build an 8-bit RGB PNG (color_type=2) with a tRNS chunk marking magenta (255, 0, 255) transparent!
            def write_rgb_with_trns(path, pixels, trns_key=None):
                raw = bytearray()
                idx = 0
                for _ in range(h):
                    raw.append(0)
                    for _ in range(w):
                        r, g, b = pixels[idx]
                        raw.extend((r, g, b))
                        idx += 1
                def ch(tag, d):
                    return struct.pack(">I", len(d)) + tag + d + struct.pack(">I", zlib.crc32(tag + d) & 0xFFFFFFFF)
                ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
                trns = ch(b"tRNS", struct.pack(">HHH", *trns_key)) if trns_key else b""
                idat = ch(b"IDAT", zlib.compress(bytes(raw), 6))
                with open(path, "wb") as fp:
                    fp.write(visual_parity.PNG_SIG + ch(b"IHDR", ihdr) + trns + idat + ch(b"IEND", b""))

            bg = [(120, 125, 130)] * (w * h)
            px = list(bg)
            for y in range(12, 24):
                for x in range(12, 24):
                    px[y * w + x] = (0, 0, 0)  # opaque black icon in ref; tRNS transparent key in cur!
            ref_p = os.path.join(tmp, "trns_ref.png")
            cur_p = os.path.join(tmp, "trns_cur.png")
            write_rgb_with_trns(ref_p, px, trns_key=None)
            write_rgb_with_trns(cur_p, px, trns_key=(0, 0, 0))

            # Both stdlib read_png_rgba AND compare_images (with or without Pillow) must detect transparency & fail on light backdrop!
            _, _, std_rgba, std_has_t = visual_parity.read_png_rgba(cur_p)
            self.assertTrue(std_has_t)
            self.assertEqual(std_rgba[15 * w + 15][3], 0)
            rep = visual_parity.compare_images(ref_p, cur_p, eval_w=w, eval_h=h)
            self.assertTrue(rep["alpha_evaluated"])
            self.assertFalse(rep["passed"], f"RGB tRNS black-key transparency disappearance MUST fail: {rep}")

            # CLI --out-img colliding with --ref must refuse with exit code 2 without clobbering --ref
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                rc_col = cli.main(["parity", "--ref", ref_p, "--cur", cur_p, "--out-img", ref_p])
            self.assertEqual(rc_col, 2)


class ProfileResolverTests(unittest.TestCase):
    def _build_fixture(self, tmp):
        proj = Path(tmp) / "client"
        (proj / "Docs" / "Current").mkdir(parents=True)
        (proj / "Docs" / "Current" / "project-fingerprint.md").write_text(
            "# Project Fingerprint\nproject_id: sample- tactics\n", encoding="utf-8"
        )
        (proj / "AGENTS.md").write_text("# Rules\n", encoding="utf-8")
        acc = Path(tmp) / "five-round.md"
        acc_bytes = b"# Five Round System\n"
        acc.write_bytes(acc_bytes)
        sha = hashlib.sha256(acc_bytes).hexdigest()
        return proj, acc, sha

    def test_valid_profile_and_cli_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, acc, sha = self._build_fixture(tmp)
            prof = proj / "Docs" / "Current" / "ui-profile.md"
            payload = {
                "project": "sample-tactics",
                "fingerprint_marker": "project_id: sample- tactics",
                "acceptance_sha256": sha,
                "viewports": [[1920, 1080], [1280, 720]],
                "entry": "Boot -> Lobby",
                "project_rules": ["AGENTS.md"],
                "legacy_rules": [],
                "historical_evidence": [],
            }
            prof.write_text("# UI Profile\n```json\n" + json.dumps(payload) + "\n```\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli.main(["resolve-profile", "--profile", str(prof), "--acceptance", str(acc)])
            self.assertEqual(rc, 0)
            parsed = json.loads(buf.getvalue())
            self.assertEqual(parsed["project"], "sample-tactics")

    def test_fingerprint_mismatch_and_path_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj, acc, sha = self._build_fixture(tmp)
            outside = Path(tmp) / "outside.md"
            outside.write_text("secret", encoding="utf-8")
            prof = proj / "Docs" / "Current" / "ui-profile.md"

            # 1) Wrong fingerprint marker
            bad_fp = {
                "project": "wrong",
                "fingerprint_marker": "project_id: another-repo",
                "acceptance_sha256": sha,
                "viewports": [[1920, 1080]],
                "entry": "Boot",
                "project_rules": ["AGENTS.md"],
            }
            prof.write_text("# UI Profile\n```json\n" + json.dumps(bad_fp) + "\n```\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                profile_resolver.resolve_profile(prof, acc)

            # 2) Path traversal outside project root
            traversal = dict(bad_fp, fingerprint_marker="project_id: sample- tactics", project_rules=["../outside.md"])
            prof.write_text("# UI Profile\n```json\n" + json.dumps(traversal) + "\n```\n", encoding="utf-8")
            err_buf = io.StringIO()
            with redirect_stderr(err_buf):
                rc = cli.main(["resolve-profile", "--profile", str(prof), "--acceptance", str(acc)])
            self.assertEqual(rc, 2)

    def test_empty_marker_substring_spoof_empty_fields_and_strict_sha_rejected(self):
        # NEW-03: Empty marker, partial substring, empty entry/viewports, invalid SHA, and --strict empty SHA
        with tempfile.TemporaryDirectory() as tmp:
            proj, acc, sha = self._build_fixture(tmp)
            prof = proj / "Docs" / "Current" / "ui-profile.md"
            base = {
                "project": "sample-tactics",
                "fingerprint_marker": "sample- tactics",
                "acceptance_sha256": sha,
                "viewports": [[1920, 1080]],
                "entry": "Boot -> Lobby",
                "project_rules": ["AGENTS.md"],
            }
            for label, overrides in [
                ("empty-marker", {"fingerprint_marker": ""}),
                ("whitespace-marker", {"fingerprint_marker": "   "}),
                ("substring-spoof", {"fingerprint_marker": "sample"}),
                ("empty-entry", {"entry": ""}),
                ("empty-viewports", {"viewports": []}),
                ("bad-viewport-bool", {"viewports": [[True, 1080]]}),
                ("malformed-sha", {"acceptance_sha256": "not-a-sha"}),
            ]:
                payload = dict(base, **overrides)
                prof.write_text("# UI Profile\n```json\n" + json.dumps(payload) + "\n```\n", encoding="utf-8")
                with self.assertRaises(ValueError, msg=f"case {label} should have failed"):
                    profile_resolver.resolve_profile(prof, acc)

            # strict=True rejects empty acceptance_sha256
            empty_sha = dict(base, acceptance_sha256="")
            prof.write_text("# UI Profile\n```json\n" + json.dumps(empty_sha) + "\n```\n", encoding="utf-8")
            # non-strict succeeds
            self.assertEqual(profile_resolver.resolve_profile(prof, acc, strict=False)["project"], "sample-tactics")
            # strict fails
            with self.assertRaises(ValueError):
                profile_resolver.resolve_profile(prof, acc, strict=True)


class SubprocessAndAdapterContractTests(unittest.TestCase):
    def test_uux_cli_subprocess_exit_codes(self):
        # ERR-TC-087: Real CLI subprocess contract check
        uux = str(REPO_ROOT / "uux.py")
        spec_tpl = str(REPO_ROOT / "framework" / "templates" / "frozen-ui-spec.md")
        r_ok = subprocess.run([sys.executable, "-B", uux, "verify-spec", spec_tpl], capture_output=True, text=True)
        self.assertEqual(r_ok.returncode, 0, r_ok.stdout + r_ok.stderr)
        r_st = subprocess.run([sys.executable, "-B", uux, "selftest"], capture_output=True, text=True)
        self.assertEqual(r_st.returncode, 0, r_st.stdout + r_st.stderr)

    def test_parity_compact_stdout_preserves_full_json_out_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, h = 120, 90
            ref_px = [(20 + (x * 2) % 200, 30 + (y * 2) % 180, 90) for y in range(h) for x in range(w)]
            bad_px = list(ref_px)
            for y in range(20, 60):
                for x in range(20, 60):
                    bad_px[y * w + x] = (240, 20, 20)
            ref_p = os.path.join(tmp, "ref.png")
            bad_p = os.path.join(tmp, "bad.png")
            out_ok = os.path.join(tmp, "ok.json")
            out_bad = os.path.join(tmp, "bad.json")
            visual_parity.write_png_rgb(ref_p, w, h, ref_px)
            visual_parity.write_png_rgb(bad_p, w, h, bad_px)

            buf_ok = io.StringIO()
            with redirect_stdout(buf_ok):
                rc_ok = cli.main(["parity", "--ref", ref_p, "--cur", ref_p, "--out-json", out_ok, "--compact"])
            self.assertEqual(rc_ok, 0)
            with open(out_ok, encoding="utf-8") as fp_ok:
                out_ok_txt = fp_ok.read()
            compact_ok_txt = buf_ok.getvalue()
            self.assertLess(len(compact_ok_txt), 450)
            self.assertLess(len(compact_ok_txt) * 3, len(out_ok_txt))
            c_ok = json.loads(compact_ok_txt)
            self.assertTrue(c_ok["passed"])
            self.assertEqual(c_ok["overall_pearson"], 1.0)
            self.assertEqual(len(c_ok["ref_sha256"]), 12)

            buf_bad = io.StringIO()
            with redirect_stdout(buf_bad):
                rc_bad = cli.main(["parity", "--ref", ref_p, "--cur", bad_p, "--out-json", out_bad, "--compact"])
            self.assertEqual(rc_bad, 1)
            c_bad = json.loads(buf_bad.getvalue())
            self.assertFalse(c_bad["passed"])
            self.assertGreater(c_bad["max_patch_mismatch"], 0)

            # P2-02: locked_spec_sha256 and critical_passed MUST be populated accurately in --compact
            lk_p = os.path.join(tmp, "lock.json")
            with open(lk_p, "w", encoding="utf-8") as lkf:
                json.dump({"viewport": [w, h], "state": "home", "regions": [{"id": "btn", "x": 15, "y": 15, "w": 50, "h": 50}]}, lkf)
            buf_lk = io.StringIO()
            with redirect_stdout(buf_lk):
                rc_lk = cli.main(["parity", "--ref", ref_p, "--cur", ref_p, "--locked-regions", lk_p, "--state", "home", "--compact"])
            self.assertEqual(rc_lk, 0)
            c_lk = json.loads(buf_lk.getvalue())
            self.assertEqual(len(c_lk["lock_sha256"]), 12)
            self.assertTrue(c_lk["critical_passed"])
            buf_lk_bad = io.StringIO()
            with redirect_stdout(buf_lk_bad):
                rc_lk_bad = cli.main(["parity", "--ref", ref_p, "--cur", bad_p, "--locked-regions", lk_p, "--state", "home", "--compact"])
            self.assertEqual(rc_lk_bad, 1)
            c_lk_bad = json.loads(buf_lk_bad.getvalue())
            self.assertEqual(len(c_lk_bad["lock_sha256"]), 12)
            self.assertFalse(c_lk_bad["critical_passed"])

    def test_unity_ugui_gate_uses_reference_canvas_instantiation(self):
        # W15 / NEW-09: Verify Unity gate instantiates prefabs in 1920x1080 Canvas with finally cleanup
        cs = (REPO_ROOT / "adapters" / "unity-ugui" / "UiAcceptanceGates.cs").read_text(encoding="utf-8")
        self.assertIn("InspectInReferenceCanvas", cs)
        self.assertIn("Canvas.ForceUpdateCanvases()", cs)
        self.assertIn("GetWorldCorners", cs)
        self.assertIn("DestroyImmediate(canvasGo)", cs)
        self.assertIn("Assert.Inconclusive", cs)
        self.assertIn("HasCharacter(c, true, false)", cs)
        self.assertIn("MeasureEffectiveGraphicVisibility", cs)


class SelftestSuiteTests(unittest.TestCase):
    def test_selftest_exits_zero(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = selftest.run_selftest(verbose=True)
        self.assertEqual(rc, 0, buf.getvalue())


if __name__ == "__main__":
    unittest.main()
