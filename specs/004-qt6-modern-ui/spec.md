# Spec 004 — Modern 2026 PySide6 (Qt 6) Native Desktop UI

**Spec ID:** `004-qt6-modern-ui`  
**Status:** Approved  
**Predecessor:** `specs/003-sidebar-dashboard-and-ux` (sealed)

## Requirements

| Req ID | Requirement | Acceptance Criterion |
|---|---|---|
| REQ-24 | Native PySide6 (Qt 6) desktop app (`[gui]` optional extra) | `odyssey-lab` launches Qt 6 natively on Windows/macOS/Linux (Wayland & X11) with `--backend {auto,qt,tk}` and automatic Tkinter/CLI fallback. |
| REQ-25 | Rich Finding & Quarantine Card Lists | Replaces plain listboxes/Treeviews with rounded multi-line cards featuring severity pills, file-type chips, SHA-256 copy pills, inline Restore/Purge actions, live search, and filter chips. |
| REQ-26 | Structured Visual Summary Panel | Replaces ASCII `===` text dumps with real Qt key-value grids, metric pills, file-type chip clouds, payload cards, searchable Tree, and syntax-highlighted JSON. |
| REQ-27 | 2026 Visual Craft, Vector Icons & Smooth Micro-Interactions | Consistent `1.75px` vector stroke icons, thin 8px rounded scrollbars, hoverable `QPainter` frequency chart, `QtArcSpinner`, `FadeStackedWidget`, `QtToastOverlay` honoring Reduce Motion, and all 6 WCAG AA+ themes. |
| REQ-28 | Modularity & Offscreen Verification | Every module under `src/odyssey/qt_gui/` `<= 500` lines; passes `ruff`, `mypy --strict`, and `QT_QPA_PLATFORM=offscreen pytest -W error`. |
