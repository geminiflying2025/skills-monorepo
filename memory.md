# Project Memory

## Hibor Daily Reports

- The report source changed from Kanyanbao to the installed Hibor Mac client on 2026-12-21.
- Runtime checkout: `/Users/macmini/Projects/skills-monorepo`; use the shell's default `python3`.
- `scripts/hibor_daily_job.sh` invokes the client Accessibility automation. No AI calls or credential extraction are required.
- Categories: 宏观经济, 投资策略, 债券研究, 金融工程. Use 分享时间 and at least 5 pages. Select up to 50 per report date across all four categories; download at most 50 new files per Shanghai calendar day across invocations.
- Broker priority: 浙商证券, 华泰证券, 招商证券, 天风证券, 申万宏源, 国泰海通证券, 国信证券, 东吴证券, 国盛证券, 中泰证券, 国联民生证券. Same-broker ties use newer share time. Other brokers fill remaining slots by descending page count. Match the broker in the title prefix.
- Local reports remain on `/Volumes/ORICO/KanyanbaoReports`, with `hibor-YYYY-MM-DD_to_YYYY-MM-DD` directories. Sync root is `/Volumes/资产-投资研究/研报下载`.
- Keep the single existing LaunchAgent identity `com.macmini.kanyanbao-daily-job`, invoking Hibor at 07:00 Asia/Shanghai on Saturday through Tuesday only (changed 2026-12-22). Each run downloads yesterday, covering Friday through Monday reports. It directly starts `Resources/Python.app/Contents/MacOS/Python` from the default Python framework; the manual wrapper resolves the same entry from `sys.base_prefix`. Logs live in `~/Library/Logs/Hibor`.
- Unfinished dates persist in `hibor_pending_dates.json`, but automatic historical backfill is paused as requested on 2026-12-22. Scheduled runs process yesterday only; a specific `--date` processes only that date. Backfill requires an explicit invocation.
- `~/Library/Logs/Hibor/daily_budget.json` records new downloads and provider quota notices for the actual calendar day. Re-running must not reset that budget or discard successful files from an earlier selection policy.
- At deployment the basic Hibor client plan explicitly enforced 50 report reads/day. This provider limit is separate from the user's 150-report cap.
- Accessibility authorization was verified through an actual launchd run on 2026-12-22 (exit 0). The user authorized `org.python.python` (Python.app), while the framework command-line `bin/python3.14` path remained denied. Starting the already-authorized app executable directly fixed that identity mismatch without changing Python version, prefix or packages.
