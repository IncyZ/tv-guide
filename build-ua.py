#!/usr/bin/env python3
"""Build the Ukraine XMLTV guide from the configured Ukrainian channel inventory.

If ukraine-channels.m3u exists in this repository, it is the authoritative
channel inventory (only channel names and tvg-id are read; stream URLs are
ignored). Otherwise the script falls back to iptv-org's public ua.m3u.
"""
import datetime as dt
import gzip
import json
import re
import ssl
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

UA_PLAYLIST = "https://iptv-org.github.io/iptv/countries/ua.m3u"
LOCAL_PLAYLIST = Path("ukraine-channels.m3u")
CHANNELS_DB = "https://iptv-org.github.io/api/channels.json"
# FreeEPG is the dedicated Ukraine-country feed. epg.today is a weekly
# Russia/CIS titles-only supplement. IPTVX and EPG.PW are additional sources.
EPG_SOURCES = [
    "https://free-epg.de/api/epg/ua.xml.gz",
    "https://iptvx.one/EPG",
    "https://epg.today/free/rucis.xml.gz",
    "https://epg.pw/xmltv/epg_RU.xml.gz",
]
OUTPUT = "ua.xml.gz"
DAYS_AHEAD = 7
DAYS_BACK = 1
CTX = ssl.create_default_context()
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; UA-EPG-Automation/1.1)"}


def get(url, timeout=300):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as response:
        data = response.read()
    return gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data


def norm(value):
    value = re.sub(r"\(.*?\)|\[.*?\]", "", value.lower())
    for word in (" hd", " fhd", " uhd", " 4k", " телеканал ", "tv channel"):
        value = value.replace(word, "")
    value = value.replace("плюс", "+").replace("plus", "+")
    return re.sub(r"[^a-zа-яёіїєґ0-9+]", "", value)


def clean_id(value):
    # Older generated playlist IDs may be prefixed s0., s1., etc.
    return re.sub(r"^s\d+\.", "", value or "", flags=re.I)


def parse_channels(text, db):
    channels = []
    for line in text.splitlines():
        if not line.startswith("#EXTINF"):
            continue
        name = line.rsplit(",", 1)[-1].strip()
        match = re.search(r'tvg-id="([^"]*)"', line)
        tvg_id = clean_id(match.group(1)) if match else ""
        aliases = [name]
        aliases.extend(db.get(tvg_id, []))
        channels.append({"name": name, "tvg_id": tvg_id, "aliases": aliases})
    return channels


def load_epg(url, lo, hi):
    print(f"Reading EPG source: {url}", flush=True)
    tmp = tempfile.TemporaryFile()
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=600, context=CTX) as response:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            tmp.write(chunk)
    tmp.seek(0)
    magic = tmp.read(2)
    tmp.seek(0)
    stream = gzip.GzipFile(fileobj=tmp) if magic == b"\x1f\x8b" else tmp
    by_name, by_id, channel_xml, programmes = {}, {}, {}, {}
    for _, element in ET.iterparse(stream, events=("end",)):
        if element.tag == "channel":
            cid = element.get("id")
            if cid:
                channel_xml[cid] = ET.tostring(element, encoding="unicode")
                by_id.setdefault(norm(cid), cid)
                for display in element.findall("display-name"):
                    if display.text:
                        by_name.setdefault(norm(display.text), cid)
            element.clear()
        elif element.tag == "programme":
            start = (element.get("start") or "")[:8]
            stop = (element.get("stop") or "")[:8]
            if start and stop and stop >= lo and start <= hi:
                cid = element.get("channel")
                if cid:
                    programmes.setdefault(cid, []).append(
                        ET.tostring(element, encoding="unicode")
                    )
            element.clear()
    return by_name, by_id, channel_xml, programmes


def match_channel(channel, source):
    by_name, by_id, _, programmes = source
    # Exact XMLTV ID first; display-name/alias matching is the fallback.
    candidates = []
    if channel["tvg_id"]:
        candidates.append(by_id.get(norm(channel["tvg_id"])))
    candidates.extend(by_name.get(norm(alias)) for alias in channel["aliases"] if alias)
    for cid in candidates:
        if cid and programmes.get(cid):
            return cid
    return None


def main():
    now = dt.datetime.now(dt.timezone.utc)
    lo = (now - dt.timedelta(days=DAYS_BACK)).strftime("%Y%m%d")
    hi = (now + dt.timedelta(days=DAYS_AHEAD)).strftime("%Y%m%d")
    print(f"Keeping programme data from {lo} through {hi} UTC", flush=True)

    channels_db = json.loads(get(CHANNELS_DB).decode("utf-8"))
    db = {
        clean_id(channel["id"]): [channel.get("name", "")] + channel.get("alt_names", [])
        for channel in channels_db
    }
    playlist_text = (
        LOCAL_PLAYLIST.read_text(encoding="utf-8", errors="replace")
        if LOCAL_PLAYLIST.exists()
        else get(UA_PLAYLIST).decode("utf-8", "replace")
    )
    channels = parse_channels(playlist_text, db)
    print(f"Ukraine inventory entries: {len(channels)} ({'repository playlist' if LOCAL_PLAYLIST.exists() else 'iptv-org fallback'})", flush=True)

    sources = []
    for url in EPG_SOURCES:
        try:
            source = load_epg(url, lo, hi)
            sources.append(source)
            print(f"  indexed {len(source[1])} channel IDs and {sum(map(len, source[3].values()))} programmes", flush=True)
        except Exception as error:
            print(f"WARNING: EPG source failed: {url}: {error}", flush=True)
            sources.append(({}, {}, {}, {}))

    selected = {}
    matched_entries = set()
    missing = []
    for index, channel in enumerate(channels):
        for source_number, source in enumerate(sources):
            cid = match_channel(channel, source)
            if cid:
                output_id = f"ua{source_number}.{cid}"
                selected.setdefault(output_id, (source_number, cid))
                matched_entries.add(index)
                break
        if index not in matched_entries:
            missing.append(channel)

    print(f"Channels with programme data: {len(matched_entries)} / {len(channels)}", flush=True)
    print(f"Channels still missing EPG ({len(missing)}):", flush=True)
    for channel in missing:
        print(f"  NO EPG: {channel['name']} [tvg-id={channel['tvg_id'] or 'blank'}]", flush=True)

    if not selected:
        raise SystemExit("No Ukraine channels matched programme data; refusing to publish an empty guide.")

    with gzip.open(OUTPUT, "wt", encoding="utf-8") as output:
        output.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        output.write('<tv generator-info-name="IncyZ Ukraine EPG Automation">\n')
        for output_id, (source_number, cid) in selected.items():
            xml = sources[source_number][2][cid]
            xml = re.sub(r'\bid="' + re.escape(cid) + r'"', f'id="{output_id}"', xml, count=1)
            output.write(xml + "\n")
        programme_count = 0
        for output_id, (source_number, cid) in selected.items():
            for xml in sources[source_number][3].get(cid, []):
                xml = re.sub(r'\bchannel="' + re.escape(cid) + r'"', f'channel="{output_id}"', xml, count=1)
                output.write(xml + "\n")
                programme_count += 1
        output.write("</tv>\n")

    print(f"Matched XMLTV channel IDs: {len(selected)}", flush=True)
    print(f"Programme entries included: {programme_count}", flush=True)
    if programme_count < 100 or len(matched_entries) < 20:
        raise SystemExit("Ukraine EPG coverage below safety threshold; refusing to publish.")
    if missing:
        print(f"WARNING: {len(missing)} inventory entries still have no programme data.", flush=True)


if __name__ == "__main__":
    main()
