# UG-HAR-001 framework sheet — how `dashboard_input` is filled

Sheet: `1Gsi8Qs4beyUvkSfxwZ8_PLXoYG2tOi5vxaZYTp3Q9Uk` (linked in `masp4_migration_sprint37_link_ug_har_framework.sql`).
The nightly sync (`sync_framework_sheets.py`) reads only the `dashboard_input` tab. The project team updates the
`Implementation Targets ` tab (note the trailing space in the name).

## Change of 2026-12-01

Until now `dashboard_input` held typed values, so team edits to `Implementation Targets ` never reached the
platform (the November 2026 update did not sync). From 2026-12-01:

- **`overall_achievement` (column O)** is a formula that finds the indicator ID (e.g. `2.2`) in
  `Implementation Targets `!B and returns the 2026 "Cumulative Achievement" (column T).
  - A 0 or empty cell gives a blank (the team writes `-` for "nothing yet").
  - For `%` indicators a fraction (0.676) is turned into 67.6.
  - The result is plain text (e.g. `4500`) so cell formatting cannot change what the sync reads.
- **`note` (column P)** is a formula returning the 2026 "Comment" (column W) for the same indicator.
- Still typed in by hand: `end_target`, yearly `total` / male / female / youth, `period` labels
  (still "2026 (to May)"), `network_kpi`, `target_period`. Platform progress uses `overall_achievement`,
  so these do not affect progress.

## Indicator 8.2

The team reports 8.2 as a number of farmers (2026 target 4,500, achieved 4,636), not a percentage.
In `dashboard_input` it is now named "Farmers complying with Rainforest Alliance and RSP Advanced",
unit `farmers`, end target 4,500; the 2024/2025 yearly values (36 and 66, which were percentages) were cleared.
The first sync after this logs an expected warning: `8.2: 80 -> 4500` end target changed.

Open question for the team: 8.1 (farmers trained) and 8.2 (farmers complying) both show 4,636 — confirm
the compliance count is not a copy of the trained count.
