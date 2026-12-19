# -*- coding: utf-8 -*-
"""Full-Frame + 3x3 Block-Wise Visual Parity Analyzer (`uux parity`).

Why 3x3 block-wise instead of global Pearson/SSIM alone?
  A global correlation of 0.81+ easily masks a localized catastrophe (e.g., corner props shrunk 100x,
  a missing HUD badge, or a stretched modal header). Splitting the frame into a 3x3 grid and gating
  on `worst_block` catches localized silhouette and layout regressions deterministically.

Zero-dependency design:
  - Includes a pure-Python stdlib 8-bit RGB/RGBA PNG reader & writer (`zlib` + `struct`) so CI,
    self-tests, and standard Unity/Playwright PNG screenshots work with ZERO external packages.
  - Automatically upgrades to `Pillow` (if installed) to support JPEG/WebP/resizing and annotated
    text headers on side-by-side comparison sheets.
"""
import json
import math
import os
import struct
import zlib

PNG_SIG = b"\x89PNG\r\n\x1a\n"


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def write_png_rgb(path, width, height, rgb_pixels):
    """Write an 8-bit RGB PNG using only Python stdlib (`zlib` + `struct`)."""
    raw = bytearray()
    idx = 0
    for _ in range(height):
        raw.append(0)  # filter type 0 (None)
        for _ in range(width):
            r, g, b = rgb_pixels[idx]
            raw.extend((r & 255, g & 255, b & 255))
            idx += 1

    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw), 6)
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(PNG_SIG + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


def read_png_rgb(path):
    """Decode non-interlaced 8-bit RGB (color_type=2) or RGBA (color_type=6) PNG via stdlib."""
    with open(path, "rb") as f:
        data = f.read()
    if not data.startswith(PNG_SIG):
        raise ValueError(f"{path}: not a PNG file (install Pillow for JPEG/WebP)")
    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    idat_parts = []
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif tag == b"IDAT":
            idat_parts.append(body)
        elif tag == b"IEND":
            break
    if bit_depth != 8 or color_type not in (2, 6) or interlace != 0:
        raise ValueError("stdlib PNG decoder supports 8-bit non-interlaced RGB/RGBA; install Pillow for other formats")
    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    raw = zlib.decompress(b"".join(idat_parts))
    prev = bytearray(stride)
    pixels = []
    offset = 0
    for _ in range(height):
        ftype = raw[offset]
        offset += 1
        cur = bytearray(raw[offset:offset + stride])
        offset += stride
        if ftype == 1:  # Sub
            for i in range(bpp, stride):
                cur[i] = (cur[i] + cur[i - bpp]) & 255
        elif ftype == 2:  # Up
            for i in range(stride):
                cur[i] = (cur[i] + prev[i]) & 255
        elif ftype == 3:  # Average
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                cur[i] = (cur[i] + ((left + prev[i]) >> 1)) & 255
        elif ftype == 4:  # Paeth
            for i in range(stride):
                left = cur[i - bpp] if i >= bpp else 0
                up_left = prev[i - bpp] if i >= bpp else 0
                cur[i] = (cur[i] + _paeth(left, prev[i], up_left)) & 255
        prev = cur
        for x in range(0, stride, bpp):
            pixels.append((cur[x], cur[x + 1], cur[x + 2]))
    return width, height, pixels


def _resize_nearest(width, height, pixels, dst_w, dst_h):
    if (width, height) == (dst_w, dst_h):
        return pixels
    out = []
    for y in range(dst_h):
        sy = min(height - 1, (y * height) // dst_h)
        row_off = sy * width
        for x in range(dst_w):
            sx = min(width - 1, (x * width) // dst_w)
            out.append(pixels[row_off + sx])
    return out


def _load_native_bytes(path):
    """Return (width, height, flat RGB bytes length w*h*3) for fast high-res native patch parity."""
    try:
        from PIL import Image  # optional enhancement
        with Image.open(path) as src:
            im = src.convert("RGB")
            w, h = im.size
            return w, h, im.tobytes()
    except ImportError:
        w, h, px = read_png_rgb(path)
        buf = bytearray(w * h * 3)
        idx = 0
        for r, g, b in px:
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            idx += 3
        return w, h, bytes(buf)


def _pixels_to_bytes(pixels):
    buf = bytearray(len(pixels) * 3)
    idx = 0
    for r, g, b in pixels:
        buf[idx] = r
        buf[idx + 1] = g
        buf[idx + 2] = b
        idx += 3
    return bytes(buf)


def _directional_patch_mismatch_bytes(src_buf, dst_buf, width, height, radius=2, channel_tol=48, patch_size=12):
    """Fast O(W*H) exact bidirectional +-radius patch mismatch detector on flat RGB bytes.
    Skips byte-identical rows in C-speed memcmp, then runs an exact 2D integral image over the mismatched bounding box.
    """
    eff_patch = max(1, min(patch_size, width, height))
    if src_buf == dst_buf:
        return {"max_patch_mismatch": 0, "patch_size": eff_patch, "worst_box": [0, 0, eff_patch, eff_patch], "total_mismatched_pixels": 0}

    row_bytes = width * 3
    mismatches = []
    min_x, min_y = width, height
    max_x, max_y = -1, -1

    for y in range(height):
        rb = y * row_bytes
        re_ = rb + row_bytes
        if src_buf[rb:re_] == dst_buf[rb:re_]:
            continue
        y0 = 0 if y < radius else y - radius
        y1 = height - 1 if y + radius >= height else y + radius
        for x in range(width):
            off = rb + x * 3
            sr, sg, sb = src_buf[off], src_buf[off + 1], src_buf[off + 2]
            dr, dg, db = dst_buf[off], dst_buf[off + 1], dst_buf[off + 2]
            if abs(sr - dr) <= channel_tol and abs(sg - dg) <= channel_tol and abs(sb - db) <= channel_tol:
                continue
            matched = False
            x0 = 0 if x < radius else x - radius
            x1 = width - 1 if x + radius >= width else x + radius
            for ny in range(y0, y1 + 1):
                nbase = ny * row_bytes
                for nx in range(x0, x1 + 1):
                    no = nbase + nx * 3
                    if (
                        abs(sr - dst_buf[no]) <= channel_tol
                        and abs(sg - dst_buf[no + 1]) <= channel_tol
                        and abs(sb - dst_buf[no + 2]) <= channel_tol
                    ):
                        matched = True
                        break
                if matched:
                    break
            if not matched:
                mismatches.append((x, y))
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y

    if not mismatches:
        return {"max_patch_mismatch": 0, "patch_size": eff_patch, "worst_box": [0, 0, eff_patch, eff_patch], "total_mismatched_pixels": 0}

    # Exact 2D integral image over the minimal window-covering bounding box (mathematically identical to full frame!)
    bx0 = max(0, min_x - eff_patch + 1)
    by0 = max(0, min_y - eff_patch + 1)
    bx1 = min(width, max_x + eff_patch)
    by1 = min(height, max_y + eff_patch)
    bw = bx1 - bx0
    bh = by1 - by0
    stride = bw + 1
    grid = [0] * (bw * bh)
    for mx, my in mismatches:
        grid[(my - by0) * bw + (mx - bx0)] = 1
    sat = [0] * ((bh + 1) * stride)
    for gy in range(bh):
        row_acc = 0
        gbase = gy * bw
        scur = (gy + 1) * stride
        sprev = gy * stride
        for gx in range(bw):
            row_acc += grid[gbase + gx]
            sat[scur + gx + 1] = sat[sprev + gx + 1] + row_acc

    max_count = 0
    best_box = [bx0, by0, eff_patch, eff_patch]
    for gy in range(0, bh - eff_patch + 1):
        r0 = gy * stride
        r1 = (gy + eff_patch) * stride
        for gx in range(0, bw - eff_patch + 1):
            cnt = sat[r1 + gx + eff_patch] - sat[r0 + gx + eff_patch] - sat[r1 + gx] + sat[r0 + gx]
            if cnt > max_count:
                max_count = cnt
                best_box = [bx0 + gx, by0 + gy, eff_patch, eff_patch]
    return {
        "max_patch_mismatch": max_count,
        "patch_size": eff_patch,
        "worst_box": best_box,
        "total_mismatched_pixels": len(mismatches),
    }


def analyze_local_patch_parity(ref_px, cur_px, width, height, radius=2, channel_tol=48, patch_size=12, fail_threshold=72):
    ref_buf = ref_px if isinstance(ref_px, (bytes, bytearray)) else _pixels_to_bytes(ref_px)
    cur_buf = cur_px if isinstance(cur_px, (bytes, bytearray)) else _pixels_to_bytes(cur_px)
    r2c = _directional_patch_mismatch_bytes(ref_buf, cur_buf, width, height, radius=radius, channel_tol=channel_tol, patch_size=patch_size)
    c2r = _directional_patch_mismatch_bytes(cur_buf, ref_buf, width, height, radius=radius, channel_tol=channel_tol, patch_size=patch_size)
    worst_val = max(r2c["max_patch_mismatch"], c2r["max_patch_mismatch"])
    worst_dir = "ref_to_cur" if r2c["max_patch_mismatch"] >= c2r["max_patch_mismatch"] else "cur_to_ref"
    eff_patch = r2c["patch_size"]
    eff_thresh = min(fail_threshold, eff_patch * eff_patch)
    return {
        "passed": worst_val < eff_thresh,
        "width": width,
        "height": height,
        "radius": radius,
        "channel_tol": channel_tol,
        "patch_size": eff_patch,
        "fail_threshold": eff_thresh,
        "max_12x12_mismatch": worst_val,
        "worst_direction": worst_dir,
        "ref_to_cur": r2c,
        "cur_to_ref": c2r,
    }


def region_metrics(a_pixels, b_pixels):
    n = len(a_pixels)
    if n == 0:
        return {"pearson": 0.0, "mae": 255.0}
    sa = sb = sa2 = sb2 = sab = sae = 0.0
    for pa, pb in zip(a_pixels, b_pixels):
        for ca, cb in zip(pa, pb):
            sa += ca
            sb += cb
            sa2 += ca * ca
            sb2 += cb * cb
            sab += ca * cb
            sae += abs(ca - cb)
    m = n * 3.0
    num = m * sab - sa * sb
    den_a = m * sa2 - sa * sa
    den_b = m * sb2 - sb * sb
    if den_a <= 1e-6 and den_b <= 1e-6:
        # Both regions are flat/uniform colors: correlation is 1.0 iff identical, else 0.0
        pearson = 1.0 if (sae / m) < 1.0 else 0.0
    else:
        den = math.sqrt(max(1e-9, den_a * den_b))
        pearson = round(num / den, 4)
    return {"pearson": pearson, "mae": round(sae / m, 2)}


def _crop_block(pixels, width, x0, y0, x1, y1):
    out = []
    for y in range(y0, y1):
        base = y * width
        out.extend(pixels[base + x0:base + x1])
    return out


def _load_resized_rgb(path, eval_w, eval_h):
    try:
        from PIL import Image  # optional enhancement
        resample = getattr(Image, "Resampling", Image).BILINEAR
        with Image.open(path) as src:
            im = src.convert("RGB").resize((eval_w, eval_h), resample)
            raw = im.tobytes()
            return [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw), 3)]
    except ImportError:
        w, h, px = read_png_rgb(path)
        return _resize_nearest(w, h, px, eval_w, eval_h)


def _crop_bytes_as_pixels(buf, width, x0, y0, x1, y1):
    out = []
    row_bytes = width * 3
    for y in range(y0, y1):
        base = y * row_bytes
        for x in range(x0, x1):
            o = base + x * 3
            out.append((buf[o], buf[o + 1], buf[o + 2]))
    return out


def compare_images(ref_path, cur_path, side_by_side_out="", json_out="",
                   eval_w=360, eval_h=204, min_overall=0.75, min_block=0.60,
                   patch_radius=2, patch_channel_tol=48, patch_size=12, patch_fail_threshold=72,
                   critical_regions=None):
    ref_px = _load_resized_rgb(ref_path, eval_w, eval_h)
    cur_px = _load_resized_rgb(cur_path, eval_w, eval_h)
    overall = region_metrics(ref_px, cur_px)
    bw, bh = eval_w // 3, eval_h // 3
    grid = []
    worst = None
    for gy in range(3):
        for gx in range(3):
            a_blk = _crop_block(ref_px, eval_w, gx * bw, gy * bh, (gx + 1) * bw, (gy + 1) * bh)
            b_blk = _crop_block(cur_px, eval_w, gx * bw, gy * bh, (gx + 1) * bw, (gy + 1) * bh)
            m = region_metrics(a_blk, b_blk)
            cell = {"row": gy, "col": gx, **m}
            grid.append(cell)
            if worst is None or cell["pearson"] < worst["pearson"]:
                worst = cell

    # Bidirectional +-2px local patch gate natively up to 4K+ (10M px) when dimensions match (covers 2560x1440 & 3840x2160!)
    rw, rh, ref_native_buf = _load_native_bytes(ref_path)
    cw, ch, cur_native_buf = _load_native_bytes(cur_path)
    if (rw, rh) == (cw, ch) and (rw * rh) <= 10_000_000:
        lp_w, lp_h, lp_ref_buf, lp_cur_buf = rw, rh, ref_native_buf, cur_native_buf
    else:
        lp_w, lp_h, lp_ref_buf, lp_cur_buf = eval_w, eval_h, _pixels_to_bytes(ref_px), _pixels_to_bytes(cur_px)
    local_patch = analyze_local_patch_parity(
        lp_ref_buf, lp_cur_buf, lp_w, lp_h,
        radius=patch_radius, channel_tol=patch_channel_tol,
        patch_size=patch_size, fail_threshold=patch_fail_threshold,
    )

    # Optional named critical regions: strict int bounds (reject float like -0.5!), any out-of-bounds/skipped -> PARTIAL_COVERAGE FAIL!
    cr_results = []
    cr_skipped = []
    cr_failed = []
    if critical_regions:
        for idx, spec in enumerate(critical_regions):
            name = str(spec.get("name") or f"region_{idx}")
            raw_vals = [spec.get("x"), spec.get("y"), spec.get("w"), spec.get("h")]
            if not all(type(v) is int for v in raw_vals):
                cr_skipped.append({"name": name, "reason": f"non_int_bounds({raw_vals!r})"})
                continue
            rx, ry, rwidth, rheight = raw_vals
            if rwidth <= 0 or rheight <= 0 or rx < 0 or ry < 0 or rx + rwidth > lp_w or ry + rheight > lp_h:
                cr_skipped.append({"name": name, "reason": f"out_of_bounds({rx},{ry},{rwidth},{rheight} vs {lp_w}x{lp_h})"})
                continue
            a_cr = _crop_bytes_as_pixels(lp_ref_buf, lp_w, rx, ry, rx + rwidth, ry + rheight)
            b_cr = _crop_bytes_as_pixels(lp_cur_buf, lp_w, rx, ry, rx + rwidth, ry + rheight)
            cm = region_metrics(a_cr, b_cr)
            cp = analyze_local_patch_parity(
                a_cr, b_cr, rwidth, rheight,
                radius=patch_radius, channel_tol=patch_channel_tol,
                patch_size=min(patch_size, rwidth, rheight),
                fail_threshold=min(patch_fail_threshold, max(1, (min(patch_size, rwidth, rheight) ** 2) // 2)),
            )
            c_ok = cm["pearson"] >= min_block and cp["passed"]
            entry = {"name": name, "bounds": [rx, ry, rwidth, rheight], "passed": c_ok, **cm, "max_patch_mismatch": cp["max_12x12_mismatch"]}
            cr_results.append(entry)
            if not c_ok:
                cr_failed.append(name)

    partial_coverage = bool(cr_skipped)
    passed = (
        overall["pearson"] >= min_overall
        and worst["pearson"] >= min_block
        and local_patch["passed"]
        and not partial_coverage
        and not cr_failed
    )
    report = {
        "passed": passed,
        "partial_coverage": partial_coverage,
        "thresholds": {
            "min_overall_pearson": min_overall,
            "min_block_pearson": min_block,
            "patch_radius": patch_radius,
            "patch_channel_tol": patch_channel_tol,
            "patch_size": patch_size,
            "patch_fail_threshold": patch_fail_threshold,
        },
        "overall": overall,
        "worst_block": worst,
        "local_patch": local_patch,
        "blocks_3x3": grid,
        "critical_regions": {
            "checked": cr_results,
            "skipped": cr_skipped,
            "failed": cr_failed,
        },
    }

    if side_by_side_out:
        gutter = 8
        out_w = eval_w * 2 + gutter
        canvas = []
        for y in range(eval_h):
            r_row = ref_px[y * eval_w:(y + 1) * eval_w]
            c_row = cur_px[y * eval_w:(y + 1) * eval_w]
            canvas.extend(r_row + [(24, 28, 38)] * gutter + c_row)
        write_png_rgb(side_by_side_out, out_w, eval_h, canvas)

    if json_out:
        os.makedirs(os.path.dirname(os.path.abspath(json_out)) or ".", exist_ok=True)
        with open(json_out, "w", encoding="utf-8", newline="\n") as fp:
            json.dump(report, fp, ensure_ascii=False, indent=2)

    return report
