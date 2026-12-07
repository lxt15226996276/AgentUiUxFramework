# Web / H5 / Mini-Game UI Acceptance Adapter

For HTML5 Canvas/DOM games, WeChat Mini-Games, and mobile WebViews:

1. **Platform Capsule & Notch Safe-Area**:
   - Reserve the top-right platform capsule hotzone (e.g. WeChat Mini-Game menu capsule `~100x36pt` + margin) and top/bottom sensor insets (`env(safe-area-inset-*)`). Never place close/settings buttons under the host capsule.
2. **Narrowest Viewport Stress Check**:
   - Test both standard mobile (`390x844` / `1080x1920`) and narrowest/short viewports (`320x568` or compact split-screen): verify wave numbers, currency counters, and localized badges never wrap awkwardly or clip.
3. **Asset Replacement & Atlas Reference Enumeration**:
   - Enumerate all UI references from the asset manifest to reject stale/legacy sprites mixed with new art; verify both primary views and shared/reused slots.
4. **Visibility / Pause Positive Control**:
   - Verify backgrounding (`visibilitychange` / `wx.onHide` -> `onShow`) with a positive control proving timers, audio, and game loops actually pause and resume cleanly.
5. **Async Asset Retry & Media Binding**:
   - Test pre-load failure, mid-flight failure, and retry recovery; verify audio/media triggers on the actual interactive button object rather than synthetic console calls.
