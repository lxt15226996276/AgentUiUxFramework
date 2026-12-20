# -*- coding: utf-8 -*-
"""Stage-A Frozen UI/UX Specification Verifier (`uux verify-spec`).

Enforces two core rules before any coding agent touches UI implementation:
  1. All 7 mandatory specification sections must be present (canvas/safe-area, hierarchy/grid,
     color/material/9-slice, typography/CJK, interaction/6-state, motion/rhythm, screenshot list).
  2. Vague aesthetic hand-waving ("more premium", "look nicer", "适当留白", "更高级一点") is
     machine-blocked unless quantified, and concrete numeric tokens (WxH resolution, Hex colors,
     px/% spacing, ms/s timing) must be present.
"""
import re
from dataclasses import dataclass, field

REQUIRED_SECTIONS = [
    ("canvas_safe_area", re.compile(r"画布|适配|分辨率|安全区|canvas|viewport|safe[- ]?area|resolution", re.I)),
    ("hierarchy_layout", re.compile(r"层级|版式|栅格|间距|hierarchy|layout|grid|spacing|70-20-10", re.I)),
    ("color_material", re.compile(r"色彩|材质|九宫格|切片|color|palette|material|9-slice|sliced", re.I)),
    ("typography", re.compile(r"字体|排版|字阶|字号|typography|font|glyph", re.I)),
    ("interaction_states", re.compile(r"交互|状态|热区|interaction|state|hitbox|raycast", re.I)),
    ("motion_rhythm", re.compile(r"动效|手感|节律|曲线|motion|animation|rhythm|easing|juice", re.I)),
    ("evidence_screenshots", re.compile(r"截图|取证|验收|证据|screenshot|evidence|acceptance|parity", re.I)),
]

# Phrases banned in frozen specs because lower-tier execution models cannot execute them deterministically.
VAGUE_PATTERNS = [
    ("zh-vague-premium", re.compile(r"(更|稍微|略微)?(高级|大气|精致|好看|美观|洋气|炫酷|舒服)(一点|一些|些)?")),
    ("zh-vague-spacing", re.compile(r"(适当|合理|合适|酌情)(的)?(留白|间距|调整|微调|缩放|点缀)")),
    ("zh-vague-harmony", re.compile(r"(更加|比较|看着)?和谐(一点|一些)?|感觉不对|差不多就行")),
    ("en-vague-pop", re.compile(r"\b(make it pop|look(?:s)? nicer|more premium|more modern|clean it up a bit|appropriate whitespace|feel(?:s)? better)\b", re.I)),
]

NUMERIC_SIGNALS = [
    ("resolution_wxh", re.compile(r"\b\d{3,4}\s*[x×]\s*\d{3,4}\b", re.I)),
    ("hex_color", re.compile(r"#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?\b")),
    ("pixel_metric", re.compile(r"\b\d+(?:\.\d+)?\s*(?:px|pt|rem)\b", re.I)),
    ("timing_metric", re.compile(r"\b\d+(?:\.\d+)?\s*(?:ms|s)\b", re.I)),
]

NEGATED_CONTEXT = re.compile(
    r"(禁止|严禁|不得|禁用|避免|\bforbid(?:den)?\b|\bban(?:ned)?\b|\bnever\s+use\b|\bavoid\b|\banti-pattern\b)",
    re.I,
)

# Extra strict gates for `--replicate` specs (1:1 port / remake of an existing game or app):
# Prevents JSON-only blind ports and silent dropping of art chrome, motion, VFX/shaders, or audio/typography.
# Notice: bare `MISSING` or `N/A` NEVER satisfies all domains; unresolved `MISSING` items block approval.
REPLICATE_SIGNALS = [
    ("visual_reference_png", re.compile(r"[^\s`\"']+\.png\b", re.I)),
    ("chrome_original_atlas", re.compile(r"图集|底板|切图|外框|\bsprite\b|\batlas\b|\bchrome\b|\bframe\b", re.I)),
    ("motion_tween_anim", re.compile(r"动效|动画|折叠|缩放|曲线|\btween\b|\banim(?:ation)?\b|\beasing\b", re.I)),
    ("vfx_or_shader", re.compile(r"粒子|特效|\bshader\b|置灰|流光|\bparticle\b|\bvfx\b|\bgrayscale\b", re.I)),
    ("audio_or_artfont", re.compile(r"音效|音频|艺术字|描边|阴影|\baudio\b|\bsfx\b|\bsound\b|\boutline\b|\bshadow\b", re.I)),
]

MISSING_TOKEN_RE = re.compile(
    r"(?<![A-Za-z-])(?:\bMISSING\b|(?i:(?:[:=|\[\(`]\s*|^\s*[-*]\s*)missing\s*(?:[\]\)`|,;.]|$)))"
)
CLAUSE_SPLIT_RE = re.compile(r"[;；。!！]+")


def _has_distinct_section_lines(heading_lines):
    """Ensure 7 distinct heading/list lines satisfy the 7 mandatory sections (blocks 1-line mega-heading spoofing)."""
    candidates = [
        [idx for idx, ln in enumerate(heading_lines) if rx.search(ln)]
        for _, rx in REQUIRED_SECTIONS
    ]
    if any(not c for c in candidates):
        return False
    order = sorted(range(len(REQUIRED_SECTIONS)), key=lambda i: len(candidates[i]))
    used = set()

    def backtrack(pos):
        if pos == len(order):
            return True
        sec_idx = order[pos]
        for line_idx in candidates[sec_idx]:
            if line_idx not in used:
                used.add(line_idx)
                if backtrack(pos + 1):
                    return True
                used.remove(line_idx)
        return False

    return backtrack(0)


@dataclass
class SpecReport:
    ok: bool
    missing_sections: list = field(default_factory=list)
    vague_hits: list = field(default_factory=list)
    missing_metrics: list = field(default_factory=list)
    missing_replicate_checks: list = field(default_factory=list)
    unresolved_missing: list = field(default_factory=list)


def verify_spec_text(text, replicate=False):
    heading_lines = [
        ln for ln in text.splitlines()
        if ln.lstrip().startswith(("#", "-", "*", "1.", "2.", "3.", "4.", "5.", "6.", "7."))
    ]
    headings = "\n".join(heading_lines)
    missing_sec = [name for name, rx in REQUIRED_SECTIONS if not rx.search(headings)]
    if not missing_sec and not _has_distinct_section_lines(heading_lines):
        missing_sec.append("distinct_7_section_headings")

    vague = []
    unresolved_missing = []
    for line_no, line in enumerate(text.splitlines(), 1):
        for clause in CLAUSE_SPLIT_RE.split(line):
            if not clause.strip() or NEGATED_CONTEXT.search(clause):
                continue
            for label, rx in VAGUE_PATTERNS:
                m = rx.search(clause)
                if m:
                    vague.append({"line": line_no, "rule": label, "match": m.group(0), "context": line.strip()[:100]})
        if replicate and MISSING_TOKEN_RE.search(line):
            # Allow meta-instructions describing the MISSING policy (e.g., "标 MISSING 交用户裁定"),
            # but block any concrete unresolved MISSING/missing declaration in a frozen replicate spec.
            if not re.search(r"(须显式标|标为|标记为|mark\s+as|label\s+as|if\s+missing|unresolved\s+missing|missing\s+items)", line, re.I):
                unresolved_missing.append({"line": line_no, "context": line.strip()[:100]})

    missing_num = [name for name, rx in NUMERIC_SIGNALS if not rx.search(text)]
    missing_rep = [name for name, rx in REPLICATE_SIGNALS if not rx.search(text)] if replicate else []
    ok = (
        (not missing_sec)
        and (not vague)
        and (not missing_num)
        and (not missing_rep)
        and (not unresolved_missing)
    )
    return SpecReport(
        ok=ok,
        missing_sections=missing_sec,
        vague_hits=vague,
        missing_metrics=missing_num,
        missing_replicate_checks=missing_rep,
        unresolved_missing=unresolved_missing,
    )
