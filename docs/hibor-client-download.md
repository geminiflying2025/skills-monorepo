# Hibor Daily Reports

One macOS LaunchAgent runs the installed Hibor client on Saturday, Sunday,
Monday and Tuesday at 07:00 Asia/Shanghai. Each run downloads the previous
calendar day's reports, covering Friday through Monday only. The client must
remain logged in. The script uses the default
`python3` and macOS Accessibility, with no AI calls or extra Python packages.
The LaunchAgent starts `Python.app/Contents/MacOS/Python` from that same
default Python framework directly. The manual wrapper resolves this entry
from `sys.base_prefix`; it does not select a different Python installation.

## Selection

The categories are 宏观经济, 投资策略, 债券研究 and 金融工程, including
their subcategories. Browse each category from the first page in descending
share-time order. Select the target 分享时间 date, not the report title's date.
Finish the boundary page before stopping. Repeated pages and unexpected date
ordering cause an explicit error.

Reports must have at least five pages. Deduplicate all four categories and
select at most 50 reports for the date using this exact broker order:

1. 浙商证券
2. 华泰证券
3. 招商证券
4. 天风证券
5. 申万宏源
6. 国泰海通证券
7. 国信证券
8. 东吴证券
9. 国盛证券
10. 中泰证券
11. 国联民生证券

Match the broker against the title prefix, not mentions within the title.
Within a priority broker, newer share times come first. After those brokers,
fill remaining slots with reports from other brokers in descending page count,
using newer share time to break ties. The actual client download order follows
this ranking across categories.

A persistent Shanghai calendar-day budget caps new downloads at 50 across all
dates and repeated invocations. Existing valid PDFs are skipped without using
new quota. The budget also remembers provider quota notices for the day; manual
client reads can make the actual remaining provider quota smaller. Files from
the previous policy are preserved but do not take selection slots.

PDF signatures and end markers are checked before success. A failed report
receives one immediate retry before moving to lower-priority reports, subject
to the remaining daily budget.

## Commands

```sh
# Yesterday, Asia/Shanghai, with network sync
scripts/hibor_daily_job.sh

# Explicit report date
scripts/hibor_daily_job.sh --date 2026-12-20

# Browse only; writes selection.json, never a success download manifest
python3 scripts/hibor_daily_job.py --date 2026-12-20 --dry-run

# Optional explicit backfill; currently paused and NOT used by the daily job
scripts/hibor_daily_job.sh --backfill-recent 7

python3 -m unittest discover -s tests -p test_hibor_daily_job.py -v
```

Local output is `/Volumes/ORICO/KanyanbaoReports/hibor-YYYY-MM-DD_to_YYYY-MM-DD`.
Network output is `/Volumes/资产-投资研究/研报下载/hibor-YYYY-MM-DD_to_YYYY-MM-DD`.
The existing network auto-mount helper is reused. A missing ORICO mount stops
the job before downloading. Files newly downloaded by the client are moved
from Downloads to ORICO after validation.

Each date has `selection.json`, `download_manifest.json`, `download_manifest.csv`,
and `job_summary.json`. The manifest's `selected` field distinguishes the new
50-report selection from successful historical files retained on disk.
Persistent logs and `daily_budget.json` are in `~/Library/Logs/Hibor/`.
A nonblocking lock prevents two jobs from controlling the client concurrently.
`hibor_pending_dates.json` in the local report root keeps unfinished dates.
Scheduled runs process yesterday only. They do not consume the historical
queue unless backfill is explicitly requested. Backfill is paused as requested
on 2026-12-22; the queue is retained for a later explicit resume. A quota or
CAPTCHA stops any active batch immediately.

## Operational Requirements

- The macOS user session and Hibor client must remain available and logged in.
- The scheduled Python process needs Accessibility permission; verify a run
  through launchd as well as an interactive run.
- Grant the framework's `Resources/Python.app` entry in System Settings.
  macOS treats the command-line `bin/python3.14` path as a separate permission
  identity. A real launchd list-only run passed on 2026-12-22 after switching
  the job to the already-authorized app entry, with the same Python prefix
  and package environment.
- Avoid interacting with Hibor while a job is running.
- A login expiry, CAPTCHA, or download quota is a resumable blocker. Do not
  bypass it or mark pending reports as successful.
- The current paid account is on the client basic plan: it displayed a limit
  of 50 report reads per day during verification. The script respects this
  provider limit and the user's 50-report daily selection rule.
- Backfill missing report dates newest first. Re-running a date verifies files
  and skips successful downloads.
- The existing `com.macmini.kanyanbao-daily-job` LaunchAgent identity is reused
  to preserve a single daily job; its command starts the Hibor Python script
  directly through the authorized Python app entry.

No credentials, cookies, signed client URLs, or authentication headers belong
in the repository, manifests, or logs.
