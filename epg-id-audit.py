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

    # Read only the two UK guides, then merge duplicate IDs so the same channel
    # appearing in both feeds is not shown twice.
    merged = {}
    for label, path in SOURCES:
        rows, _ = parse_source(label, path)
        for item in rows:
            if not item["programmes"]:
                continue
            key = item["id"]
            if key not in merged:
                merged[key] = {**item, "sources": [label]}
            else:
                merged[key]["sources"].append(label)
                merged[key]["programmes"] = max(merged[key]["programmes"], item["programmes"])
                merged[key]["aliases"] = list(dict.fromkeys(merged[key]["aliases"] + item["aliases"]))
    source_rows = list(merged.values())
    by_id = merged

    REPORTS.mkdir(exist_ok=True)
    md = [
        "# UK EPG Channel ID Audit", "",
        "Read-only UK audit. Includes every group beginning UK| plus Entertainment, Documentaries, Films, Sky Sports, TNT Sports, Shopping and News.",
        "Candidate IDs are drawn only from the UK Sky and UK guide feeds. Similar-name suggestions are conservative and must be checked before use.", "",
        f"- Playlist entries audited: **{len(channels)}**",
        f"- Unique UK EPG IDs with programme data: **{len(by_id)}**",
        "- No playlist or stream URLs are changed by this audit.", ""
    ]
    csv_rows = []
    exact = missing = candidate_channels = no_candidate = 0

    def digits(value):
        return re.findall(r"\\d+", norm(value))

    for ch in channels:
        matches = [by_id[ch["id"]]] if ch["id"] and ch["id"] in by_id else []
        if matches:
            exact += 1
            for item in matches:
                csv_rows.append([ch["name"], ch["group"], ch["id"], "EXACT - HAS PROGRAMMES",
                                 " + ".join(item["sources"]), item["name"], item["id"],
                                 item["programmes"], "100%"])
            continue

        missing += 1
        target = norm(ch["name"] or ch["tvg_name"])
        target_digits = digits(target)
        candidates = []
        for item in source_rows:
            # Prevent obvious cross-channel mistakes such as Channel 5+1 -> Channel 4+1.
            candidate_digits = digits(item["name"])
            if target_digits and candidate_digits and target_digits != candidate_digits:
                continue
            score = max((difflib.SequenceMatcher(None, target, norm(alias)).ratio()
                         for alias in item["aliases"]), default=0)
            if score >= 0.72:
                candidates.append((score, item))
        candidates.sort(key=lambda pair: (pair[0], pair[1]["programmes"]), reverse=True)
        if candidates:
            candidate_channels += 1
            for score, item in candidates[:3]:
                csv_rows.append([ch["name"], ch["group"], ch["id"], "MISSING - REVIEW CANDIDATE",
                                 " + ".join(item["sources"]), item["name"], item["id"],
                                 item["programmes"], f"{score:.0%}"])
        else:
            no_candidate += 1
            csv_rows.append([ch["name"], ch["group"], ch["id"], "MISSING - NO STRONG CANDIDATE",
                             "", "", "", 0, ""])

    md += [
        "## Summary", "",
        f"- Exact ID with programme data: **{exact}**",
        f"- No exact ID match: **{missing}**",
        f"- Missing IDs with at least one strong name candidate: **{candidate_channels}**",
        f"- Missing IDs with no strong candidate: **{no_candidate}**", "",
        "## Channels needing attention", "",
        "| Playlist channel | Current tvg-id | Status | Candidate IDs (review before use) |",
        "|---|---|---|---|"
    ]
    grouped = defaultdict(list)
    for row in csv_rows:
        grouped[(row[0], row[1], row[2])].append(row)
    for (name, group, current_id), rows in grouped.items():
        first = rows[0]
        if first[3].startswith("EXACT"):
            continue
        candidate_text = "; ".join(
            f'{row[5]} → `{row[6]}` ({row[4]}, {row[7]} programmes, {row[8]})'
            for row in rows if row[6]
        ) or "No strong candidate found"
        md.append(f'| {name.replace("|","/")} | `{current_id}` | {first[3]} | {candidate_text} |')

    (REPORTS / "epg-id-audit.md").write_text("\\n".join(md) + "\\n", encoding="utf-8")
    with (REPORTS / "epg-id-audit.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["playlist_channel","group_title","current_tvg_id","status","source",
                         "candidate_channel","candidate_tvg_id","programme_count","match_score"])
        writer.writerows(csv_rows)
    print(f"Audited {len(channels)} UK playlist entries: {exact} exact, {missing} missing; "
          f"{candidate_channels} with strong candidates, {no_candidate} without.")

if __name__ == "__main__":
    main()
