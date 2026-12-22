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
import hashlib
import io
import json
import math
import os
import struct
import zlib

PNG_SIG = b"\x89PNG\r\n\x1a\n"


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fp:
        while True:
            chunk = fp.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def canonical_locked_spec_sha256(viewport, state, regions):
    """Deterministic 64-hex SHA-256 over reviewer-frozen (viewport x state x sorted id/bbox)."""
    canon_regions = sorted(
        (
            {"id": str(r["id"]), "x": int(r["x"]), "y": int(r["y"]), "w": int(r["w"]), "h": int(r["h"])}
            for r in (regions or [])
        ),
        key=lambda item: item["id"],
    )
    payload = {
        "viewport": [int(viewport[0]), int(viewport[1])] if viewport else None,
        "state": str(state) if state is not None else None,
        "regions": canon_regions,
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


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


def write_png_rgba(path, width, height, rgba_pixels):
    """Write an 8-bit RGBA PNG using only Python stdlib (`zlib` + `struct`)."""
    raw = bytearray()
    idx = 0
    for _ in range(height):
        raw.append(0)
        for _ in range(width):
            r, g, b, a = rgba_pixels[idx]
            raw.extend((r & 255, g & 255, b & 255, a & 255))
            idx += 1

    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), 6)
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(PNG_SIG + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


def _read_png_rgba_bytes(data, label="<bytes>"):
    """Decode non-interlaced 8-bit RGB (color_type=2) or RGBA (color_type=6) PNG bytes via stdlib."""
    if not data.startswith(PNG_SIG):
        raise ValueError(f"{label}: not a PNG file (install Pillow for JPEG/WebP)")
    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    idat_parts = []
    raw_trns = None
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif tag == b"tRNS":
            raw_trns = body
        elif tag == b"IDAT":
            idat_parts.append(body)
        elif tag == b"IEND":
            break
    if bit_depth != 8 or color_type not in (2, 6) or interlace != 0:
        raise ValueError("stdlib PNG decoder supports 8-bit non-interlaced RGB/RGBA; install Pillow for other formats")
    trns_rgb = None
    if color_type == 2 and raw_trns is not None and len(raw_trns) >= 6:
        r_key, g_key, b_key = struct.unpack(">HHH", raw_trns[:6])
        trns_rgb = (r_key & 255, g_key & 255, b_key & 255)
    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    raw = zlib.decompress(b"".join(idat_parts))
    prev = bytearray(stride)
    pixels = []
    has_transparency = False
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
        if bpp == 4:
            for x in range(0, stride, 4):
                a = cur[x + 3]
                if a < 255:
                    has_transparency = True
                pixels.append((cur[x], cur[x + 1], cur[x + 2], a))
        else:
            for x in range(0, stride, 3):
                rv, gv, bv = cur[x], cur[x + 1], cur[x + 2]
                if trns_rgb is not None and (rv, gv, bv) == trns_rgb:
                    has_transparency = True
                    pixels.append((rv, gv, bv, 0))
                else:
                    pixels.append((rv, gv, bv, 255))
    return width, height, pixels, has_transparency


def read_png_rgba(path):
    """Decode non-interlaced 8-bit RGB (color_type=2) or RGBA (color_type=6) PNG via stdlib, preserving alpha."""
    with open(path, "rb") as f:
        data = f.read()
    return _read_png_rgba_bytes(data, label=path)


def read_png_rgb(path):
    """Decode non-interlaced 8-bit RGB/RGBA PNG via stdlib (returns opaque RGB; alpha composited on black)."""
    w, h, rgba, has_t = read_png_rgba(path)
    if not has_t:
        return w, h, [(r, g, b) for r, g, b, _ in rgba]
    return w, h, [((r * a + 127) // 255, (g * a + 127) // 255, (b * a + 127) // 255) for r, g, b, a in rgba]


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


def _composite_rgba_bytes(rgba_buf, bg_val):
    """Composite flat RGBA bytes onto a solid monochrome backdrop (0=black, 255=white) -> flat RGB bytes."""
    n_px = len(rgba_buf) // 4
    out = bytearray(n_px * 3)
    oi = 0
    for ii in range(0, len(rgba_buf), 4):
        a = rgba_buf[ii + 3]
        if a == 255:
            out[oi] = rgba_buf[ii]
            out[oi + 1] = rgba_buf[ii + 1]
            out[oi + 2] = rgba_buf[ii + 2]
        elif a == 0:
            out[oi] = bg_val
            out[oi + 1] = bg_val
            out[oi + 2] = bg_val
        else:
            inv = 255 - a
            bg_term = bg_val * inv + 127
            out[oi] = (rgba_buf[ii] * a + bg_term) // 255
            out[oi + 1] = (rgba_buf[ii + 1] * a + bg_term) // 255
            out[oi + 2] = (rgba_buf[ii + 2] * a + bg_term) // 255
        oi += 3
    return bytes(out)


def _rgba_has_transparency(rgba_buf):
    for ii in range(3, len(rgba_buf), 4):
        if rgba_buf[ii] < 255:
            return True
    return False


def _load_native_rgba_bytes(data, label="<bytes>"):
    """Decode immutable image bytes -> (width, height, flat RGBA bytes length w*h*4, has_transparency)."""
    try:
        from PIL import Image  # optional enhancement
        with Image.open(io.BytesIO(data)) as src:
            im = src.convert("RGBA")
            w, h = im.size
            raw = im.tobytes()
            has_t = _rgba_has_transparency(raw)
            return w, h, raw, has_t
    except ImportError:
        w, h, px, has_t = _read_png_rgba_bytes(data, label=label)
        buf = bytearray(w * h * 4)
        idx = 0
        for r, g, b, a in px:
            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = a
            idx += 4
        return w, h, bytes(buf), has_t


def _load_native_rgba(path):
    """Return (width, height, flat RGBA bytes length w*h*4, has_transparency)."""
    with open(path, "rb") as fp:
        data = fp.read()
    return _load_native_rgba_bytes(data, label=path)


def _load_native_bytes(path, bg_val=0):
    """Return (width, height, flat RGB bytes length w*h*3) composited over bg_val."""
    w, h, rgba, _ = _load_native_rgba(path)
    return w, h, _composite_rgba_bytes(rgba, bg_val)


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


def _load_resized_rgb_bytes(data, eval_w, eval_h, bg_val=0, label="<bytes>"):
    try:
        from PIL import Image  # optional enhancement
        resample = getattr(Image, "Resampling", Image).BILINEAR
        with Image.open(io.BytesIO(data)) as src:
            rgba = src.convert("RGBA")
            bg = Image.new("RGBA", rgba.size, (bg_val, bg_val, bg_val, 255))
            comp = Image.alpha_composite(bg, rgba).convert("RGB").resize((eval_w, eval_h), resample)
            raw = comp.tobytes()
            return [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, len(raw), 3)]
    except ImportError:
        w, h, px, has_t = _read_png_rgba_bytes(data, label=label)
        if not has_t:
            rgb = [(r, g, b) for r, g, b, _ in px]
        else:
            rgb = [
                (
                    (r * a + bg_val * (255 - a) + 127) // 255,
                    (g * a + bg_val * (255 - a) + 127) // 255,
                    (b * a + bg_val * (255 - a) + 127) // 255,
                )
                for r, g, b, a in px
            ]
        return _resize_nearest(w, h, rgb, eval_w, eval_h)


def _load_resized_rgb(path, eval_w, eval_h, bg_val=0):
    with open(path, "rb") as fp:
        data = fp.read()
    return _load_resized_rgb_bytes(data, eval_w, eval_h, bg_val=bg_val, label=path)


def _crop_bytes_as_pixels(buf, width, x0, y0, x1, y1):
    out = []
    row_bytes = width * 3
    for y in range(y0, y1):
        base = y * row_bytes
        for x in range(x0, x1):
            o = base + x * 3
            out.append((buf[o], buf[o + 1], buf[o + 2]))
    return out


def _region_id(spec, idx):
    return str(spec.get("id") or spec.get("name") or f"region_{idx}").strip()


def _parse_locked_regions(locked_regions, rw, rh, state=None):
    """Validate reviewer-frozen locked region specification (viewport x state x unique_id x bbox)."""
    errors = []
    expected_viewport = None
    expected_state = None
    raw_list = None
    if isinstance(locked_regions, list):
        errors.append("locked_spec_missing_envelope")
        raw_list = locked_regions
    elif isinstance(locked_regions, dict):
        vp = locked_regions.get("viewport")
        if vp is None:
            errors.append("locked_spec_missing_viewport")
        elif isinstance(vp, (list, tuple)) and len(vp) == 2 and all(type(v) is int and v > 0 for v in vp):
            expected_viewport = [vp[0], vp[1]]
            if (rw, rh) != (vp[0], vp[1]):
                errors.append(f"viewport_mismatch: expected {vp[0]}x{vp[1]}, got {rw}x{rh}")
        else:
            errors.append(f"invalid_locked_viewport:{vp!r}")
        if "states" in locked_regions and isinstance(locked_regions["states"], dict):
            req_state = state if state is not None else locked_regions.get("state")
            if not isinstance(req_state, str) or not req_state.strip() or req_state not in locked_regions["states"]:
                errors.append(f"state_mismatch: requested={req_state!r}, available={sorted(locked_regions['states'].keys())}")
                raw_list = []
            else:
                expected_state = req_state.strip()
                raw_list = locked_regions["states"][req_state]
        else:
            spec_state = locked_regions.get("state")
            if spec_state is None:
                errors.append("locked_spec_missing_state")
            elif not isinstance(spec_state, str) or not spec_state.strip():
                errors.append(f"invalid_locked_state:{spec_state!r}")
            else:
                expected_state = spec_state.strip()
                if state is not None and (not isinstance(state, str) or state.strip() != expected_state):
                    errors.append(f"state_mismatch: expected {expected_state!r}, got {state!r}")
            raw_list = locked_regions.get("regions")
    else:
        errors.append("invalid_locked_regions_type")
        raw_list = []

    if not isinstance(raw_list, list) or len(raw_list) == 0:
        errors.append("empty_locked_regions")
        return [], errors, expected_viewport, expected_state

    parsed = []
    seen = set()
    for idx, item in enumerate(raw_list):
        if not isinstance(item, dict):
            errors.append(f"locked_region_not_dict[{idx}]")
            continue
        rid = str(item.get("id") or item.get("name") or "").strip()
        if not rid:
            errors.append(f"locked_region_missing_id[{idx}]")
            continue
        if rid in seen:
            errors.append(f"locked_duplicate_id:{rid}")
            continue
        seen.add(rid)
        vals = [item.get("x"), item.get("y"), item.get("w"), item.get("h")]
        if not all(type(v) is int for v in vals) or vals[2] <= 0 or vals[3] <= 0 or vals[0] < 0 or vals[1] < 0 or vals[0] + vals[2] > rw or vals[1] + vals[3] > rh:
            errors.append(f"locked_region_invalid_bbox:{rid}:{vals!r}")
            continue
        parsed.append({"id": rid, "name": rid, "x": vals[0], "y": vals[1], "w": vals[2], "h": vals[3]})
    return parsed, errors, expected_viewport, expected_state


def _evaluate_backdrop(ref_bytes, cur_bytes, ref_label, cur_label, rw, rh, ref_rgba, cw, ch, cur_rgba, bg_val,
                       eval_w, eval_h, min_overall, min_block,
                       patch_radius, patch_channel_tol, patch_size, patch_fail_threshold,
                       critical_regions, locked_regions=None, state=None,
                       expected_lock_sha256=None, expected_ref_sha256=None, ref_sha256="",
                       locked_regions_supplied=False):
    ref_px = _load_resized_rgb_bytes(ref_bytes, eval_w, eval_h, bg_val=bg_val, label=ref_label)
    cur_px = _load_resized_rgb_bytes(cur_bytes, eval_w, eval_h, bg_val=bg_val, label=cur_label)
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

    if (rw * rh) <= 10_000_000:
        lp_w, lp_h = rw, rh
        lp_ref_buf = _composite_rgba_bytes(ref_rgba, bg_val)
        if (rw, rh) == (cw, ch):
            lp_cur_buf = _composite_rgba_bytes(cur_rgba, bg_val)
        else:
            lp_cur_buf = _pixels_to_bytes(_load_resized_rgb_bytes(cur_bytes, rw, rh, bg_val=bg_val, label=cur_label))
    else:
        lp_w, lp_h = eval_w, eval_h
        lp_ref_buf = _pixels_to_bytes(ref_px)
        lp_cur_buf = _pixels_to_bytes(cur_px)
    local_patch = analyze_local_patch_parity(
        lp_ref_buf, lp_cur_buf, lp_w, lp_h,
        radius=patch_radius, channel_tol=patch_channel_tol,
        patch_size=patch_size, fail_threshold=patch_fail_threshold,
    )

    cr_results = []
    cr_skipped = []
    cr_failed = []
    duplicate_ids = []
    missing_ids = []
    bbox_mismatches = []
    locked_errors = []
    empty_regions_error = False
    coverage_mode = "exploratory"
    locked_meta = None

    effective_regions = critical_regions
    if locked_regions is not None or locked_regions_supplied:
        locked_list, locked_errors, exp_vp, exp_state = _parse_locked_regions(locked_regions, lp_w, lp_h, state=state)
        locked_spec_sha = (
            canonical_locked_spec_sha256(exp_vp, exp_state, locked_list)
            if (locked_list and exp_vp is not None and exp_state is not None)
            else ""
        )
        if expected_lock_sha256 is not None:
            want_sha = str(expected_lock_sha256).strip().lower()
            if not want_sha or len(want_sha) != 64 or any(ch not in "0123456789abcdef" for ch in want_sha):
                locked_errors.append(f"invalid_expected_lock_sha256:{expected_lock_sha256!r}")
            elif locked_spec_sha != want_sha:
                locked_errors.append(f"lock_sha256_mismatch: expected={want_sha}, got={locked_spec_sha or 'NONE'}")
        if expected_ref_sha256 is not None:
            want_ref = str(expected_ref_sha256).strip().lower()
            if not want_ref or len(want_ref) != 64 or any(ch not in "0123456789abcdef" for ch in want_ref):
                locked_errors.append(f"invalid_expected_ref_sha256:{expected_ref_sha256!r}")
            elif (ref_sha256 or "").lower() != want_ref:
                locked_errors.append(f"ref_sha256_mismatch: expected={want_ref}, got={ref_sha256 or 'NONE'}")
        lock_anchor_ok = bool(expected_lock_sha256 is not None and not locked_errors)
        ref_anchor_ok = bool(expected_ref_sha256 is not None and not locked_errors)
        dual_anchor_ok = lock_anchor_ok and ref_anchor_ok
        if locked_errors:
            coverage_mode = "invalid_locked"
        elif dual_anchor_ok:
            coverage_mode = "locked"
        else:
            coverage_mode = "locked_unanchored"
        locked_meta = {
            "viewport": exp_vp,
            "state": exp_state,
            "required_ids": [r["id"] for r in locked_list],
            "locked_spec_sha256": locked_spec_sha,
            "ref_sha256": ref_sha256,
            "expected_lock_sha256": str(expected_lock_sha256).strip().lower() if expected_lock_sha256 is not None else None,
            "expected_ref_sha256": str(expected_ref_sha256).strip().lower() if expected_ref_sha256 is not None else None,
            "lock_anchor_verified": lock_anchor_ok,
            "ref_anchor_verified": ref_anchor_ok,
            "anchor_verified": dual_anchor_ok,
            "spec_errors": list(locked_errors),
        }
        if critical_regions is None:
            effective_regions = locked_list
        else:
            if not isinstance(critical_regions, list) or len(critical_regions) == 0:
                empty_regions_error = True
                missing_ids = [r["id"] for r in locked_list]
                effective_regions = []
            else:
                locked_by_id = {r["id"]: r for r in locked_list}
                seen_caller = set()
                for idx, spec in enumerate(critical_regions):
                    if not isinstance(spec, dict):
                        continue
                    rid = _region_id(spec, idx)
                    if rid in seen_caller:
                        if rid not in duplicate_ids:
                            duplicate_ids.append(rid)
                    seen_caller.add(rid)
                    if rid in locked_by_id:
                        exp_r = locked_by_id[rid]
                        got_box = [spec.get("x"), spec.get("y"), spec.get("w"), spec.get("h")]
                        exp_box = [exp_r["x"], exp_r["y"], exp_r["w"], exp_r["h"]]
                        if got_box != exp_box:
                            bbox_mismatches.append({"id": rid, "expected": exp_box, "got": got_box})
                for req_id in locked_by_id:
                    if req_id not in seen_caller:
                        missing_ids.append(req_id)
                effective_regions = critical_regions
    else:
        if expected_lock_sha256 is not None:
            locked_errors.append("missing_locked_regions_for_expected_sha")
        if expected_ref_sha256 is not None:
            want_ref = str(expected_ref_sha256).strip().lower()
            if not want_ref or len(want_ref) != 64 or any(ch not in "0123456789abcdef" for ch in want_ref):
                locked_errors.append(f"invalid_expected_ref_sha256:{expected_ref_sha256!r}")
            elif (ref_sha256 or "").lower() != want_ref:
                locked_errors.append(f"ref_sha256_mismatch: expected={want_ref}, got={ref_sha256 or 'NONE'}")
        if locked_errors:
            coverage_mode = "invalid_locked"
            locked_meta = {
                "viewport": None,
                "state": state,
                "required_ids": [],
                "locked_spec_sha256": "",
                "ref_sha256": ref_sha256,
                "expected_lock_sha256": str(expected_lock_sha256).strip().lower() if expected_lock_sha256 is not None else None,
                "expected_ref_sha256": str(expected_ref_sha256).strip().lower() if expected_ref_sha256 is not None else None,
                "anchor_verified": False,
                "spec_errors": list(locked_errors),
            }
        if critical_regions is not None:
            if not locked_errors:
                coverage_mode = "caller_regions"
            if not isinstance(critical_regions, list) or len(critical_regions) == 0:
                empty_regions_error = True
                effective_regions = []

    if effective_regions:
        seen_eval_ids = set()
        for idx, spec in enumerate(effective_regions):
            if not isinstance(spec, dict):
                cr_skipped.append({"name": f"region_{idx}", "reason": "non_dict_spec"})
                continue
            name = _region_id(spec, idx)
            if name in seen_eval_ids:
                if name not in duplicate_ids:
                    duplicate_ids.append(name)
                cr_skipped.append({"name": name, "reason": "duplicate_region_id"})
                continue
            seen_eval_ids.add(name)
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
            entry = {"id": name, "name": name, "bounds": [rx, ry, rwidth, rheight], "passed": c_ok, **cm, "max_patch_mismatch": cp["max_12x12_mismatch"]}
            cr_results.append(entry)
            if not c_ok:
                cr_failed.append(name)

    partial_coverage = bool(
        cr_skipped or duplicate_ids or missing_ids or bbox_mismatches or empty_regions_error or locked_errors
    )
    passed = (
        overall["pearson"] >= min_overall
        and worst["pearson"] >= min_block
        and local_patch["passed"]
        and not partial_coverage
        and not cr_failed
    )
    cr_payload = {
        "coverage_mode": coverage_mode,
        "checked": cr_results,
        "skipped": cr_skipped,
        "failed": cr_failed,
        "duplicate_region_ids": duplicate_ids,
        "missing_region_ids": missing_ids,
        "bbox_mismatches": bbox_mismatches,
        "empty_critical_regions": empty_regions_error,
    }
    if locked_meta is not None:
        cr_payload["locked"] = locked_meta
    return {
        "passed": passed,
        "partial_coverage": partial_coverage,
        "coverage_mode": coverage_mode,
        "overall": overall,
        "worst_block": worst,
        "local_patch": local_patch,
        "blocks_3x3": grid,
        "critical_regions": cr_payload,
        "_ref_px": ref_px,
        "_cur_px": cur_px,
    }


def compare_images(ref_path, cur_path, side_by_side_out="", json_out="",
                   eval_w=360, eval_h=204, min_overall=0.75, min_block=0.60,
                   patch_radius=2, patch_channel_tol=48, patch_size=12, patch_fail_threshold=72,
                   critical_regions=None, locked_regions=None, state=None,
                   expected_lock_sha256=None, expected_ref_sha256=None,
                   locked_regions_supplied=False):
    # Single immutable read per image eliminates TOCTOU between ref_sha256 and pixel decode!
    with open(ref_path, "rb") as fp:
        ref_bytes = fp.read()
    with open(cur_path, "rb") as fp:
        cur_bytes = fp.read()
    ref_sha = hashlib.sha256(ref_bytes).hexdigest()
    rw, rh, ref_rgba, ref_has_alpha = _load_native_rgba_bytes(ref_bytes, label=ref_path)
    cw, ch, cur_rgba, cur_has_alpha = _load_native_rgba_bytes(cur_bytes, label=cur_path)
    has_transparency = ref_has_alpha or cur_has_alpha

    dark = _evaluate_backdrop(
        ref_bytes, cur_bytes, ref_path, cur_path, rw, rh, ref_rgba, cw, ch, cur_rgba, 0,
        eval_w, eval_h, min_overall, min_block,
        patch_radius, patch_channel_tol, patch_size, patch_fail_threshold,
        critical_regions, locked_regions=locked_regions, state=state,
        expected_lock_sha256=expected_lock_sha256, expected_ref_sha256=expected_ref_sha256,
        ref_sha256=ref_sha, locked_regions_supplied=locked_regions_supplied,
    )
    if has_transparency:
        light = _evaluate_backdrop(
            ref_bytes, cur_bytes, ref_path, cur_path, rw, rh, ref_rgba, cw, ch, cur_rgba, 255,
            eval_w, eval_h, min_overall, min_block,
            patch_radius, patch_channel_tol, patch_size, patch_fail_threshold,
            critical_regions, locked_regions=locked_regions, state=state,
            expected_lock_sha256=expected_lock_sha256, expected_ref_sha256=expected_ref_sha256,
            ref_sha256=ref_sha, locked_regions_supplied=locked_regions_supplied,
        )
        # Pick the failing / stricter backdrop as the primary reported view so alpha regressions never hide!
        primary = light if (dark["passed"] and not light["passed"]) else (
            dark if (not dark["passed"] and light["passed"]) else (
                light if light["local_patch"]["max_12x12_mismatch"] > dark["local_patch"]["max_12x12_mismatch"] else dark
            )
        )
        passed = dark["passed"] and light["passed"]
        partial_coverage = dark["partial_coverage"] or light["partial_coverage"]
        alpha_backdrops = {
            "dark": {
                "passed": dark["passed"],
                "overall": dark["overall"],
                "worst_block": dark["worst_block"],
                "max_12x12_mismatch": dark["local_patch"]["max_12x12_mismatch"],
            },
            "light": {
                "passed": light["passed"],
                "overall": light["overall"],
                "worst_block": light["worst_block"],
                "max_12x12_mismatch": light["local_patch"]["max_12x12_mismatch"],
            },
        }
    else:
        primary = dark
        passed = dark["passed"]
        partial_coverage = dark["partial_coverage"]
        alpha_backdrops = None

    ref_px = primary["_ref_px"]
    cur_px = primary["_cur_px"]
    report = {
        "passed": passed,
        "partial_coverage": partial_coverage,
        "coverage_mode": primary["coverage_mode"],
        "ref_sha256": ref_sha,
        "alpha_evaluated": has_transparency,
        "thresholds": {
            "min_overall_pearson": min_overall,
            "min_block_pearson": min_block,
            "patch_radius": patch_radius,
            "patch_channel_tol": patch_channel_tol,
            "patch_size": patch_size,
            "patch_fail_threshold": patch_fail_threshold,
        },
        "overall": primary["overall"],
        "worst_block": primary["worst_block"],
        "local_patch": primary["local_patch"],
        "blocks_3x3": primary["blocks_3x3"],
        "critical_regions": primary["critical_regions"],
    }
    if alpha_backdrops is not None:
        report["alpha_backdrops"] = alpha_backdrops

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
