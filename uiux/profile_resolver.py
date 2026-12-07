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


def resolve_profile(profile_path, acceptance_path, project_root=None):
    profile = Path(profile_path).resolve()
    root = Path(project_root).resolve() if project_root else profile.parents[2]
    markdown = profile.read_text(encoding="utf-8-sig")
    blocks = re.findall(r"^```json\s*\n(.*?)^```\s*$", markdown, re.M | re.S)
    if len(blocks) != 1:
        raise ValueError(f"{profile}: expected exactly one fenced JSON profile block")
    config = json.loads(blocks[0])

    fingerprint = root / "Docs/Current/project-fingerprint.md"
    if not fingerprint.is_file():
        raise ValueError(f"missing project fingerprint file: {fingerprint}")
    if config["fingerprint_marker"] not in fingerprint.read_text(encoding="utf-8-sig"):
        raise ValueError(f"profile project identity mismatch in {fingerprint}")

    acc = Path(acceptance_path).resolve()
    actual_sha = hashlib.sha256(acc.read_bytes()).hexdigest()
    expected_sha = config.get("acceptance_sha256", "")
    if expected_sha and actual_sha != expected_sha:
        raise ValueError(f"acceptance SHA-256 mismatch: expected {expected_sha}, got {actual_sha}")

    resolved_paths = {}
    for key in ("project_rules", "legacy_rules", "historical_evidence"):
        resolved_paths[key] = []
        for rel in config.get(key, []):
            target = (root / rel).resolve()
            if not target.is_relative_to(root) or not target.is_file():
                raise ValueError(f"missing or out-of-project {key} entry: {rel}")
            resolved_paths[key].append(str(target))

    return {
        "project": config["project"],
        "profile": str(profile),
        "framework_version": config.get("framework_version", "0.1.0"),
        "stack": config.get("stack", "unity-ugui"),
        "viewports": config["viewports"],
        "entry": config["entry"],
        "acceptance": {"path": str(acc), "sha256": actual_sha},
        **resolved_paths,
    }
