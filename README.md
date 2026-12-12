# IncyZ TV Guide

Automated XMLTV guides for the UK, Ireland, Ukraine, New Zealand, Canada and the USA.

## TiviMate: one combined EPG source

Use this single address in TiviMate:

```text
https://raw.githubusercontent.com/IncyZ/tv-guide/main/combined.xml.gz
```

## Separate country feeds

The country feeds remain available independently:

| Country | Feed |
|---|---|
| UK (Sky London) | https://raw.githubusercontent.com/IncyZ/tv-guide/main/uk.xml.gz |
| UK Freeview supplement | https://raw.githubusercontent.com/IncyZ/tv-guide/main/freeview.xml.gz |
| UK Sky supplement | https://raw.githubusercontent.com/IncyZ/tv-guide/main/sky-combined.xml.gz |
| UK TV24 supplement | https://raw.githubusercontent.com/IncyZ/tv-guide/main/tv24.xml.gz |
| epgshare UK | https://raw.githubusercontent.com/IncyZ/tv-guide/main/epgshare-uk.xml.gz |
| epgshare Ireland | https://raw.githubusercontent.com/IncyZ/tv-guide/main/epgshare-ie.xml.gz |
| Ireland | https://raw.githubusercontent.com/IncyZ/tv-guide/main/ie.xml |
| Ukraine | https://raw.githubusercontent.com/IncyZ/tv-guide/main/ua.xml.gz |
| Australia | https://raw.githubusercontent.com/IncyZ/tv-guide/main/au.xml.gz |
| New Zealand | https://raw.githubusercontent.com/IncyZ/tv-guide/main/nz.xml.gz |
| Canada | https://raw.githubusercontent.com/IncyZ/tv-guide/main/ca.xml.gz |
| USA | https://raw.githubusercontent.com/IncyZ/tv-guide/main/us.xml.gz |

## Build schedule

- Ireland: daily at 00:00 UTC.
- Ukraine: daily at 00:30 UTC.
- Australian source EPG (including the Eurotrasz 7plus/9Now/10Play FAST supplement) and combined guide: refreshed every 6 hours.
- UK Sky London, UK Freeview, Sky.com, TV24, epgshare UK and Ireland, New Zealand, Canada and USA source guides: daily at 02:00 and 14:00 UTC, followed by the combined guide.
- All workflows can also be started manually from the repository's Actions tab.

The international workflow uses the pinned `iptv-org/epg` generator plus the latest published `dp247/Freeview-EPG` XMLTV file and the selected TV Passport channel lists in `channels-north-america.xml` and `channels-north-america-extra.xml`. UK Sky London, UK Freeview, Sky.com, TV24, epgshare UK, Ireland (TV Ireland plus epgshare IE), Ukraine, New Zealand, Canada and USA are merged into the single `combined.xml.gz` feed shown above. The combined guide also merges these external feeds (lower priority, skipped with a warning if unavailable): epgshare01 UK1 and UA1 (`epg_ripper_UK1.xml.gz`, `epg_ripper_UA1.xml.gz`) and Open-EPG United Kingdom and Ukraine (`unitedkingdom.xml.gz`, `ukraine.xml.gz`). Australia has been temporarily removed and can be reconsidered later. Canada and the USA are split using their XMLTV country suffixes, retaining the separate regional IDs.

## Validation and safety

The international build checks that each country feed contains channels and programme listings and applies minimum coverage thresholds to the North American feeds before publishing. It also validates the combined output. If a build fails, the workflow stops before committing the new guides, leaving the previously published files in place.

Programme coverage depends on the upstream listings providers. A channel being in a channel list does not guarantee that its provider currently supplies schedule data. TiviMate may still require manual EPG assignment where an IPTV playlist uses different channel IDs.
