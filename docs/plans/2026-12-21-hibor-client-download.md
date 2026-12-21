# Hibor Client Daily Download Implementation Plan

> **For Claude:** Use the approved client automation approach and verify each stage before deployment.

**Goal:** Replace the existing daily downloader with one 07:00 macOS job that downloads yesterday's Hibor reports and syncs them to the network share.

**Architecture:** Use the installed, logged-in Hibor client through macOS Accessibility, without extracting or decrypting credentials. Browse all four categories in descending share-time order, finish the page crossing the start boundary, filter by share date and minimum pages, deduplicate and sort globally before applying the daily cap. Save verified PDF files and persistent manifests on ORICO; retry failures once and reuse the existing SMB sync implementation.

**Tech Stack:** Default python3, Python standard library ctypes for macOS Accessibility, launchd, existing SMB sync helper.

## Approved Rules

- Categories: 宏观经济, 投资策略, 债券研究, 金融工程.
- Date is the list's 分享时间 in Asia/Shanghai, not the report title suffix.
- Minimum 5 report pages; at most 150 distinct reports per report date across all categories.
- Skip reports newer than the date; stop after a complete descending page crosses below the date.
- Detect repeated pages, missing dates, ordering errors, missing volume and invalid PDFs; never silently claim completeness.
- Preserve one scheduled job; log under ~/Library/Logs/Hibor instead of /tmp.
- Keep login in the official client. A logged-out client or CAPTCHA requires attention and leaves a resumable manifest.
- After the first full verified run, backfill 2026-12-20, 2026-12-19, 2026-12-18 in that order. Stop on site quota.

## Task 1: Selection and Resume Rules

Add unittest coverage for share dates versus title dates, cross-page collection, ordering validation, deduplication, global cap and file validation. Run the tests before implementing the corresponding functions.

## Task 2: Client Adapter

Add a standard-library Accessibility adapter. Verify category navigation, reading table rows, next-page navigation and one real client download. Re-find elements after navigation; never depend on saved screen coordinates or log signed links.

## Task 3: Daily Runner

Add one runner accepting --date, --dry-run and --backfill-recent. Save the complete selected manifest before downloading; update it after each item, validate PDFs, retry failures once, and sync using the existing SMB helper. Use a process lock and reject a missing ORICO mount.

## Task 4: Deploy and Backfill

Run unit tests, perform a real 2026-12-20 run, validate PDF signatures and local/network counts, then replace the existing LaunchAgent command while retaining its 07:00 schedule and single-job identity. Run missing days newest first, preserving pending state on any quota or login blocker. Commit and push only task files.

## Verification Findings

- Interactive client automation downloaded and synced 49 valid reports for 2026-12-20.
- The client basic plan then displayed its 50 report reads/day limit (including the earlier one-report UI test). Remaining 2026-12-20 reports and older dates are queued.
- A real launchd dry run failed with missing Accessibility permission for Python. The 07:00 configuration is installed, but unattended execution requires the user to grant that permission in macOS System Settings.
- Pending dates: 2026-12-20, 2026-12-19, 2026-12-18. Eligible report counts: 139, 69, 76 respectively.
