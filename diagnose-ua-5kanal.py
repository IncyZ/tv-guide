#!/usr/bin/env python3
"""Read-only diagnostic for 5 канал across the Ukraine EPG source feeds.

This script never reads or writes ua.xml.gz or upload.m3u and cannot publish
or alter the live guide. It reports matching XMLTV channel IDs and programme
counts for the current UTC window.
"""
import datetime as dt
import gzip
import re
import ssl
import tempfile
import urllib.request
import xml.etree.ElementTree as ET

SOURCES = [
    ("FreeEPG Ukraine", "https://free-epg.de/api/epg/ua.xml.gz"),
    ("IPTVX.one", "https://iptvx.one/EPG"),
    ("EPG.today", "https://epg.today/free/rucis.xml.gz"),
    ("EPG.PW", "https://epg.pw/xmltv/epg_RU.xml.gz"),
]
NEEDLES = ("5 канал", "5kanal", "channel 5", "5-taganrog", "channel5.ua")
CTX = ssl.create_default_context()
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; UA-EPG-Diagnostic/1.0)"}


def norm(value):
    value = (value or "").lower().replace("ё", "е")
    return re.sub(r"[^a-zа-яіїєґ0-9]", "", value)


def main():
    now = dt.datetime.now(dt.timezone.utc)
    lo = (now - dt.timedelta(days=1)).strftime("%Y%m%d")
    hi = (now + dt.timedelta(days=7)).strftime("%Y%m%d")
    print(f"Read-only 5 канал diagnostic; programme window {lo}–{hi} UTC")
    found_any = False

    for label, url in SOURCES:
        print(f"\n=== {label} ===")
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=600, context=CTX) as response:
                tmp = tempfile.TemporaryFile()
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    tmp.write(chunk)
            tmp.seek(0)
            magic = tmp.read(2)
            tmp.seek(0)
            stream = gzip.GzipFile(fileobj=tmp) if magic == b"\\x1f\\x8b" else tmp

            channels = {}
            counts = {}
            for _, element in ET.iterparse(stream, events=("end",)):
                if element.tag == "channel":
                    cid = element.get("id", "")
                    names = [x.text.strip() for x in element.findall("display-name") if x.text]
                    haystack = norm(cid + " " + " ".join(names))
                    if any(norm(n) in haystack for n in NEEDLES):
                        channels[cid] = names
                    element.clear()
                elif element.tag == "programme":
                    start = (element.get("start") or "")[:8]
                    stop = (element.get("stop") or "")[:8]
                    cid = element.get("channel", "")
                    if start and stop and stop >= lo and start <= hi:
                        counts[cid] = counts.get(cid, 0) + 1
                    element.clear()

            matches = [(cid, names, counts.get(cid, 0)) for cid, names in channels.items()]
            if not matches:
                print("No channel IDs/names matching 5 канал found.")
            else:
                found_any = True
                for cid, names, count in sorted(matches):
                    print(f"ID: {cid}")
                    print(f"Names: {' | '.join(names) if names else '(no display-name)'}")
                    print(f"Programme entries in window: {count}")
            print(f"Total matching channel definitions: {len(matches)}")
        except Exception as exc:
            print(f"SOURCE ERROR: {type(exc).__name__}: {exc}")

    if not found_any:
        print("\nNo matching 5 канал channel definition found in any source.")
    print("\nDiagnostic complete. No live guide or playlist files were changed.")


if __name__ == "__main__":
    main()
