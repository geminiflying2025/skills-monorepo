# Project Memory

## Hibor Daily Reports

- The report source changed from Kanyanbao to the installed Hibor Mac client on 2026-12-21.
- Runtime checkout: `/Users/macmini/Projects/skills-monorepo`; use the shell's default `python3`.
- `scripts/hibor_daily_job.sh` invokes the client Accessibility automation. No AI calls or credential extraction are required.
- Categories: 宏观经济, 投资策略, 债券研究, 金融工程. Use 分享时间, at least 5 pages, at most 150 selected reports per date across all four categories.
- Local reports remain on `/Volumes/ORICO/KanyanbaoReports`, with `hibor-YYYY-MM-DD_to_YYYY-MM-DD` directories. Sync root is `/Volumes/资产-投资研究/研报下载`.
- Keep the single existing LaunchAgent identity `com.macmini.kanyanbao-daily-job`, now invoking Hibor at 07:00 Asia/Shanghai. Logs live in `~/Library/Logs/Hibor`.
- Unfinished dates persist in `hibor_pending_dates.json`; scheduled runs attempt newest dates first.
- At deployment the basic Hibor client plan explicitly enforced 50 report reads/day. This provider limit is separate from the user's 150-report cap.
- Interactive automation succeeded, but launchd's Python failed the Accessibility permission check. Unattended execution is not verified until the user grants Python Accessibility permission and a launchd run succeeds.
