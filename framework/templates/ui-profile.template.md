# Project UI/UX Profile (`Docs/Current/ui-profile.md`)

> Place a filled copy at `Docs/Current/ui-profile.md` inside your project repository and verify with:
> `python uux.py resolve-profile --profile Docs/Current/ui-profile.md --acceptance <path-to-five-round-system.md>`

```json
{
  "project": "my-game-client",
  "fingerprint_marker": "project_id: my-game-client",
  "framework_version": "0.2.0",
  "stack": "unity-ugui",
  "acceptance_sha256": "",
  "viewports": [
    [1920, 1080],
    [1280, 720],
    [2340, 1080]
  ],
  "entry": "Boot -> MainLobby -> TargetPanel",
  "project_rules": [
    "AGENTS.md"
  ],
  "legacy_rules": [],
  "historical_evidence": []
}
```

## Field Reference

- `project`: Canonical short slug for the repository.
- `fingerprint_marker`: Exact substring that MUST appear inside `Docs/Current/project-fingerprint.md` so multi-workspace agents cannot accidentally apply one project's UI profile to another workspace.
- `framework_version`: Pinned `AgentUiUxFramework` release version.
- `stack`: Target UI runtime (`unity-ugui`, `web-h5-minigame`, `flutter`, `unreal-umg`, `godot-control`).
- `acceptance_sha256`: Optional pinned SHA-256 of the team's acceptance document (`five-round-system.md`). When populated, any silent edit to the acceptance gate fails `uux resolve-profile` until explicitly re-reviewed.
- `viewports`: Mandatory `[width, height]` matrix for Stage-B runtime screenshot verification.
- `entry`: Real boot/navigation path used during R4 interaction acceptance (never bypass the real scene lifecycle if camera/fog/CanvasScaler depends on boot initialization).
- `project_rules` / `legacy_rules` / `historical_evidence`: In-repository relative file paths verified to exist and stay inside the project root.
