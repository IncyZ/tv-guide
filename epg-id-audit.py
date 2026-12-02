#!/usr/bin/env python3
"""Read-only EPG ID audit. Input CSV must contain channel_name,tvg_name,tvg_id,group_title."""
import csv, gzip, re, difflib, html
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "playlist-audit.csv"
REPORTS = ROOT / "reports"
SOURCES = [
    # UK-only guide feeds: avoid cross-country candidate suggestions.
    ("UK Sky", ROOT / "sky-uk.xml.gz"),
    ("UK", ROOT / "uk.xml.gz"),
]
EXTRA_GROUPS = {"entertainment", "documentaries", "films", "sky sports", "tnt sports", "shopping", "news"}

def include_group(group):
    g = (group or "").strip().casefold()
    return g.startswith("uk|") or g in EXTRA_GROUPS

def norm(s):
    s = html.unescape(s or "").lower()
    s = re.sub(r"\b(uhd|4k|hd|sd|fhd|hevc|h\.?264|h\.?265)\b", " ", s)
    s = re.sub(r"\([^)]*\)|\[[^]]*\]", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())

def parse_source(label, path):
    if not path.exists():
        return [], Counter()
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as f:
        root = ET.parse(f).getroot()
    names = defaultdict(list)
    for ch in root.findall("channel"):
        cid = ch.get("id", "")
        display = " ".join((x.text or "") for x in ch.findall("display-name")).strip()
        names[cid].append(display or cid)
    counts = Counter(p.get("channel", "") for p in root.findall("programme"))
    rows = []
    for cid, aliases in names.items():
        rows.append({"source": label, "id": cid, "name": aliases[0], "aliases": aliases, "programmes": counts[cid]})
    return rows, counts

def main():
    if not INPUT.exists():
        raise SystemExit("Missing playlist-audit.csv. Add a sanitised inventory with columns: channel_name,tvg_name,tvg_id,group_title. Do NOT upload stream URLs or credentials.")
    channels = []
    with INPUT.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            name = (row.get("channel_name") or row.get("tvg_name") or "").strip()
            tvg = (row.get("tvg_id") or "").strip()
            group = (row.get("group_title") or "").strip()
            if name and include_group(group):
                channels.append({"name": name, "tvg_name": (row.get("tvg_name") or "").strip(), "id": tvg, "group": group})
    sources = []
    for label, path in SOURCES:
        rows, _ = parse_source(label, path)
        sources.extend(rows)
    by_id = defaultdict(list)
    for s in sources:
        if s["programmes"] > 0:
            by_id[s["id"]].append(s)
    REPORTS.mkdir(exist_ok=True)
    md = ["# EPG Channel ID Audit", "", "Read-only UK audit. Includes every group beginning UK| plus Entertainment, Documentaries, Films, Sky Sports, TNT Sports, Shopping and News. Candidate IDs come only from UK Sky and UK guide feeds.", "", f"- Playlist entries audited: **{len(channels)}**", f"- EPG channel IDs with programme data: **{len(by_id)}**", "- No playlist or stream URLs are changed by this audit.", ""]
    csv_rows = []
    exact = missing = 0
    for ch in channels:
        matches = by_id.get(ch["id"], []) if ch["id"] else []
        if matches:
            exact += 1
            for s in matches:
                csv_rows.append([ch["name"], ch["group"], ch["id"], "EXACT - HAS PROGRAMMES", s["source"], s["name"], s["id"], s["programmes"], "100"])
            continue
        missing += 1
        target = norm(ch["name"] or ch["tvg_name"])
        candidates = []
        for s in sources:
            if not s["programmes"]:
                continue
            score = max([difflib.SequenceMatcher(None, target, norm(n)).ratio() for n in s["aliases"]] or [0])
            if score >= 0.55:
                candidates.append((score, s))
        candidates.sort(key=lambda x: (x[0], x[1]["programmes"]), reverse=True)
        if candidates:
            for score, s in candidates[:5]:
                csv_rows.append([ch["name"], ch["group"], ch["id"], "MISSING - CANDIDATE", s["source"], s["name"], s["id"], s["programmes"], f"{score:.0%}"])
        else:
            csv_rows.append([ch["name"], ch["group"], ch["id"], "MISSING - NO CANDIDATE", "", "", "", 0, ""])
    md += [f"## Summary", "", f"- Exact ID with programme data: **{exact}**", f"- No exact ID match: **{missing}**", "", "## Channels needing attention", "", "| Playlist channel | Current tvg-id | Status | Best candidate(s) |", "|---|---|---|---|"]
    grouped = defaultdict(list)
    for r in csv_rows:
        grouped[r[0]].append(r)
    for name, rows in grouped.items():
        first = rows[0]
        if first[3].startswith("EXACT"):
            continue
        cand = "; ".join(f'{r[5]} → `{r[6]}` ({r[4]}, {r[7]} programmes, {r[8]})' for r in rows if r[6]) or "No suitable candidate found"
        md.append(f'| {name.replace("|","/")} | `{first[2]}` | {first[3]} | {cand} |')
    (REPORTS / "epg-id-audit.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    with (REPORTS / "epg-id-audit.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["playlist_channel","group_title","current_tvg_id","status","source","candidate_channel","candidate_tvg_id","programme_count","match_score"])
        w.writerows(csv_rows)
    print(f"Audited {len(channels)} playlist channels: {exact} exact, {missing} needing attention.")

if __name__ == "__main__":
    main()
