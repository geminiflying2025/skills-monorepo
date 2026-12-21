# Hibor Daily Reports

One macOS LaunchAgent runs the installed Hibor client every day at 07:00
Asia/Shanghai. The client must remain logged in. The script uses the default
`python3` and macOS Accessibility, with no AI calls or extra Python packages.

## Selection

The categories are 宏观经济, 投资策略, 债券研究 and 金融工程, including
their subcategories. Browse each category from the first page in descending
share-time order. Select the target 分享时间 date, not the report title's date.
Finish the boundary page before stopping. Repeated pages and unexpected date
ordering cause an explicit error.

Reports must have at least five pages. Deduplicate and sort all four categories
together before selecting at most 150 reports per report date. PDF signatures
and end markers are checked before a download is marked successful. Run one
retry pass for failed reports. Existing valid files are skipped.

## Commands

```sh
# Yesterday, Asia/Shanghai, with network sync
scripts/hibor_daily_job.sh

# Explicit report date
scripts/hibor_daily_job.sh --date 2026-12-20

# Browse only; writes selection.json, never a success download manifest
python3 scripts/hibor_daily_job.py --date 2026-12-20 --dry-run

# Add recent wholly missing dates to the persistent queue and process newest first
scripts/hibor_daily_job.sh --backfill-recent 7

python3 -m unittest discover -s tests -p test_hibor_daily_job.py -v
```

Local output is `/Volumes/ORICO/KanyanbaoReports/hibor-YYYY-MM-DD_to_YYYY-MM-DD`.
Network output is `/Volumes/资产-投资研究/研报下载/hibor-YYYY-MM-DD_to_YYYY-MM-DD`.
The existing network auto-mount helper is reused. A missing ORICO mount stops
the job before downloading. Files newly downloaded by the client are moved
from Downloads to ORICO after validation.

Each date has `download_manifest.json`, `download_manifest.csv`, and
`job_summary.json`. Persistent logs are in `~/Library/Logs/Hibor/`.
A nonblocking lock prevents two jobs from controlling the client concurrently.
`hibor_pending_dates.json` in the local report root keeps unfinished dates.
Scheduled runs process yesterday plus that queue in descending date order,
and stop the entire batch immediately on a quota or CAPTCHA.

## Operational Requirements

- The macOS user session and Hibor client must remain available and logged in.
- The scheduled Python process needs Accessibility permission; verify a run
  through launchd as well as an interactive run.
- Avoid interacting with Hibor while a job is running.
- A login expiry, CAPTCHA, or download quota is a resumable blocker. Do not
  bypass it or mark pending reports as successful.
- The current paid account is on the client basic plan: it displayed a limit
  of 50 report reads per day during verification. The configured 150 cap does
  not override this provider limit.
- Backfill missing report dates newest first. Re-running a date verifies files
  and skips successful downloads.
- The existing `com.macmini.kanyanbao-daily-job` LaunchAgent identity is reused
  to preserve a single daily job; its command is switched to the Hibor wrapper.

No credentials, cookies, signed client URLs, or authentication headers belong
in the repository, manifests, or logs.
