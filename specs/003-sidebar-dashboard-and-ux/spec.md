# Spec 003 — Sidebar Dashboard Redesign, Bug Fixes & UX Refinement

**Spec ID:** `003-sidebar-dashboard-and-ux`  
**Status:** Approved  
**Predecessor:** `specs/002-workbench-and-branding` (sealed)

## Requirements

| Req ID | Requirement | Acceptance Criterion |
|---|---|---|
| REQ-17 | Eliminate Wayland/XWayland ghost dropdown overlays | Focus-safe `SafeDropdown` + inline `SegmentedControl` + global `<FocusOut>`/`<Unmap>`/`<Configure>`/`<Escape>` popup dismissal. |
| REQ-18 | Human-readable JSON & Log viewers | `ReadableDataViewer` (`Summary \| Tree \| Raw JSON`) + `ReadableLogViewer` (color-coded levels, filters, search, export) with human labels everywhere. |
| REQ-19 | Persistent user settings & preferred sandbox path | `odyssey.config.UserPreferences` stored in OS-native config dir (`XDG_CONFIG_HOME` / `Library/Application Support` / `%APPDATA%`) + recent sandbox list. |
| REQ-20 | Impeccable UX & AI-slop remediation + Sidebar Dashboard | Left Sidebar Navigation Dashboard (`Defense` / `Lab Tools` / `System`), themed dark/light scrollbars (`ThemedText`), clean copy, zero nested tab clutter. |
| REQ-21 | 6 WCAG AA+ themes + dedicated Settings view | `dark`, `spartan`, `cypress`, `light`, `daylight`, `high-contrast` (all tested `>= 4.5:1`) + interactive visual theme swatches in Settings. |
| REQ-22 | Improved determinate progress, smooth spinner & non-blocking toasts | `ArcSpinner`, determinate `0-100%` progress bar, in-window `ToastManager` notifications (respecting Reduce Motion & toggle). |
| REQ-23 | Expanded file format support & complete attribution | OpenDocument (`.odt`/`.ods`/`.odp` via stdlib zip+XML), `.rtf`, `.yaml`, `.xml`, `.toml`, `.sql`, and common source code extensions; full attribution **Miguel Harvey N. Velasco**. |
