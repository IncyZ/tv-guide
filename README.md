# IncyZ TV Guide

Automated XMLTV guide for the UK, Ireland, Ukraine, Australia, New Zealand, Canada and the USA.

## TiviMate: one combined EPG source

Use this single address in TiviMate:

```text
https://raw.githubusercontent.com/IncyZ/tv-guide/main/combined.xml.gz
```

## What is in the combined guide

Sources are merged in this priority order. Each channel's listings come from the first source that has listings for it, so two sources can never interleave into overlapping shows.

| Source | Built by |
|---|---|
| Sky UK, curated channel selection (`sky-uk.xml.gz`) | Combined EPG workflow |
| Open-EPG United Kingdom (`unitedkingdom.xml.gz`) | Combined EPG workflow (download) |
| TV Ireland (`ie.xml`) | Combined EPG workflow |
| Ukraine, FreeEPG / epg.today (`ua.xml.gz`, `build-ua.py`) | Combined EPG workflow |
| Sky NZ (`nz.xml.gz`) | Combined EPG workflow |
| Canada and USA, TV Passport (`ca.xml.gz`, `us.xml.gz`) | Combined EPG workflow |
| BBC Nordic (tv.nu) and Samsung TV Plus True Crime UK | Combined EPG workflow |
| epgshare01 UK1 (`epg_ripper_UK1.xml.gz`) | Combined EPG workflow (download, optional) |
| epgshare01 UA1 (`epg_ripper_UA1.xml.gz`) | Combined EPG workflow (download, optional) |
| Open-EPG Ukraine (`ukraine.xml.gz`) | Combined EPG workflow (download, optional) |
| epgshare01 AU1 and NZ1 (`epg_ripper_AU1.xml.gz`, `epg_ripper_NZ1.xml.gz`) | Combined EPG workflow (download, optional) |
| Open-EPG Australia and New Zealand (`australia.xml.gz`, `newzealand.xml.gz`) | Combined EPG workflow (download, optional) |
| i.mjh.nz Australia and New Zealand (`au/all/epg.xml.gz`, `nz/epg.xml.gz`) | Combined EPG workflow (download, optional) |

"Optional" sources are skipped with a warning if they are unavailable or fail validation, so the combined guide still publishes.

## Workflows

| Workflow | Purpose |
|---|---|
| Combined EPG | Builds every source, including Ireland and Ukraine, and publishes `combined.xml.gz` (plus `sky-uk`, `nz`, `ca`, `us`, `ie.xml`, `ua.xml.gz`). Daily at 02:00 UTC. If the Ireland or Ukraine build fails, the previously published file is used and the run shows a warning. |
| EPG Channel ID Audit | Manual report comparing `upload.m3u` channel IDs with the guide. |

All workflows can also be started manually from the repository's Actions tab. GitHub may start scheduled runs later than their cron time.

## Validation and safety

Each source and the combined output are checked for minimum channel and programme counts before publishing. If a required build step fails, the workflow stops before committing, leaving the previously published files in place.

Programme coverage depends on the upstream listings providers. TiviMate matches guide data by the playlist's `tvg-id`, so a channel only gets listings when its `tvg-id` matches a channel ID in the guide.
