# -*- coding: utf-8 -*-
"""Project UI Profile & Acceptance Integrity Resolver (`uux resolve-profile`).

Verifies that a downstream project's `Docs/Current/ui-profile.md` matches:
  1. The project's own identity fingerprint (`Docs/Current/project-fingerprint.md`), preventing
     cross-workspace confusion when an agent operates across multiple projects;
  2. The pinned SHA-256 of the UI acceptance specification, forcing explicit re-review whenever
     acceptance gates change;
  3. In-project relative paths for all referenced project rules and historical evidence.
"""
import hashlib
import json
from pathlib import Path
import re


_HEX64_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_FINGERPRINT_KEYS = {"project_id", "project", "fingerprint", "fingerprint_marker", "workspace_id"}


def _fingerprint_matches(fp_text, marker):
    """Match marker against an explicit fingerprint line or key: value field (no substring spoofing)."""
    target = marker.strip()
    if not target:
        return False
    for raw_line in fp_text.splitlines():
        line = raw_line.strip().lstrip("-*># ").strip().strip("`")
        if not line:
            continue
        if line == target:
            return True
        if ":" in line:
            key, val = line.split(":", 1)
            k = key.strip().strip("`*").lower()
            v = val.strip().strip("`*")
            if k in _FINGERPRINT_KEYS and v == target:
                return True
    return False


def resolve_profile(profile_path, acceptance_path, project_root=None, strict=False):
    profile = Path(profile_path).resolve()
    root = Path(project_root).resolve() if project_root else profile.parents[2]
    markdown = profile.read_text(encoding="utf-8-sig")
    blocks = re.findall(r"^```json\s*\n(.*?)^```\s*$", markdown, re.M | re.S)
    if len(blocks) != 1:
        raise ValueError(f"{profile}: expected exactly one fenced JSON profile block")
    config = json.loads(blocks[0])
    if not isinstance(config, dict):
        raise ValueError(f"{profile}: profile JSON must be an object")

    project = config.get("project")
    if not isinstance(project, str) or not project.strip():
        raise ValueError("profile field 'project' must be a non-empty string")

    marker = config.get("fingerprint_marker")
    if not isinstance(marker, str) or not marker.strip():
        raise ValueError("profile field 'fingerprint_marker' must be a non-empty string")

    entry = config.get("entry")
    if not isinstance(entry, str) or not entry.strip():
        raise ValueError("profile field 'entry' must be a non-empty string")

    viewports = config.get("viewports")
    if not isinstance(viewports, list) or not viewports:
        raise ValueError("profile field 'viewports' must be a non-empty list of [width, height] pairs")
    for vp in viewports:
        if (
            not isinstance(vp, list)
            or len(vp) != 2
            or type(vp[0]) is not int
            or type(vp[1]) is not int
            or vp[0] <= 0
            or vp[1] <= 0
        ):
            raise ValueError(f"invalid viewport entry (expected [int>0, int>0]): {vp!r}")

    fingerprint = root / "Docs/Current/project-fingerprint.md"
    if not fingerprint.is_file():
        raise ValueError(f"missing project fingerprint file: {fingerprint}")
    if not _fingerprint_matches(fingerprint.read_text(encoding="utf-8-sig"), marker):
        raise ValueError(f"profile project identity mismatch in {fingerprint}")

    acc = Path(acceptance_path).resolve()
    if not acc.is_file():
        raise ValueError(f"missing acceptance file: {acc}")
    actual_sha = hashlib.sha256(acc.read_bytes()).hexdigest()
    expected_sha = config.get("acceptance_sha256", "")
    if not isinstance(expected_sha, str):
        raise ValueError("profile field 'acceptance_sha256' must be a string")
    expected_sha = expected_sha.strip()
    if strict and not expected_sha:
        raise ValueError("strict mode requires non-empty 64-hex 'acceptance_sha256'")
    if expected_sha:
        if not _HEX64_RE.match(expected_sha):
            raise ValueError(f"invalid acceptance_sha256 format (expected 64 hex chars): {expected_sha!r}")
        if actual_sha != expected_sha.lower():
            raise ValueError(f"acceptance SHA-256 mismatch: expected {expected_sha}, got {actual_sha}")

    resolved_paths = {}
    for key in ("project_rules", "legacy_rules", "historical_evidence"):
        resolved_paths[key] = []
        raw_list = config.get(key, [])
        if not isinstance(raw_list, list):
            raise ValueError(f"profile field {key!r} must be a list")
        for rel in raw_list:
            if not isinstance(rel, str) or not rel.strip():
                raise ValueError(f"empty {key} entry")
            target = (root / rel).resolve()
            if not target.is_relative_to(root) or not target.is_file():
                raise ValueError(f"missing or out-of-project {key} entry: {rel}")
            resolved_paths[key].append(str(target))

    return {
        "project": project.strip(),
        "profile": str(profile),
        "framework_version": config.get("framework_version", "0.2.1"),
        "stack": config.get("stack", "unity-ugui"),
        "viewports": viewports,
        "entry": entry.strip(),
        "acceptance": {"path": str(acc), "sha256": actual_sha},
        **resolved_paths,
    }
