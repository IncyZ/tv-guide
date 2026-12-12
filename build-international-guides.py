#!/usr/bin/env python3
"""Split the North American TV Passport grabs into country feeds and publish a combined XMLTV feed."""
from __future__ import annotations
import gzip
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "epg-source" / "work"
COUNTRY_RE = re.compile(r"\.(ca|us)(?=@|$)", re.I)

def read_root(path: Path) -> ET.Element:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as f:
        return ET.parse(f).getroot()

def country_of(channel_id: str | None) -> str | None:
    if not channel_id:
        return None
    match = COUNTRY_RE.search(channel_id)
    return match.group(1).lower() if match else None

def merge(paths: list[Path], only_country: str | None = None, id_aliases: dict[str, str] | None = None,
          optional: list[Path] | None = None) -> ET.Element:
    """Merge XMLTV files in priority order.

    Each channel's programmes are taken from the first source (in list order) that
    has programmes for it, so two sources with slightly different timings for the
    same channel ID can never interleave into overlapping listings.
    Paths in ``optional`` are appended after ``paths`` and skipped with a warning
    if missing, instead of failing the whole build.
    """
    channels: dict[str, ET.Element] = {}
    programmes: dict[tuple, ET.Element] = {}
    owner: dict[str, int] = {}
    id_aliases = id_aliases or {}
    sources = [(p, True) for p in paths] + [(p, False) for p in (optional or [])]
    for index, (path, required) in enumerate(sources):
        if not path.exists() or path.stat().st_size == 0:
            if required:
                raise RuntimeError(f"Required source missing or empty: {path}")
            print(f"WARNING: optional source missing, skipped: {path.name}")
            continue
        root = read_root(path)
        before = len(programmes)
        for channel in root.findall("channel"):
            cid = channel.get("id")
            if cid in id_aliases:
                channel.set("id", id_aliases[cid])
                cid = id_aliases[cid]
            if not cid or (only_country and country_of(cid) != only_country):
                continue
            channels.setdefault(cid, channel)
        for p in root.findall("programme"):
            cid = p.get("channel")
            if cid in id_aliases:
                p.set("channel", id_aliases[cid])
                cid = id_aliases[cid]
            if not cid or (only_country and country_of(cid) != only_country):
                continue
            if owner.setdefault(cid, index) != index:
                continue  # an earlier source already supplies this channel
            key = (cid, p.get("start"))
            programmes.setdefault(key, p)
        print(f"  {path.name}: +{len(programmes) - before} programmes")
    if not channels or not programmes:
        raise RuntimeError(f"No usable data in {only_country or 'merged'} guide: {len(channels)} channels, {len(programmes)} programmes")
    # XMLTV convention: channel declarations precede programme records.
    out = ET.Element("tv", {"generator-info-name": "IncyZ TV Guide"})
    out.extend(channels.values())
    out.extend(programmes.values())
    return out

def counts(root: ET.Element) -> tuple[int, int]:
    return len(root.findall("channel")), len(root.findall("programme"))

def write_pair(root: ET.Element, stem: str) -> tuple[Path, Path]:
    xml_tmp = ROOT / f"{stem}.xml.tmp"
    gz_tmp = ROOT / f"{stem}.xml.gz.tmp"
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(xml_tmp, encoding="utf-8", xml_declaration=True)
    with open(xml_tmp, "rb") as src, gzip.open(gz_tmp, "wb", compresslevel=9) as dst:
        dst.write(src.read())
    return xml_tmp, gz_tmp

def promote(pair: tuple[Path, Path], stem: str) -> None:
    pair[0].replace(ROOT / f"{stem}.xml")
    pair[1].replace(ROOT / f"{stem}.xml.gz")

def main() -> None:
    na_main = WORK / "north-america.xml"
    na_extra = WORK / "north-america-extra.xml"
    # The source configs have IDs ending in .ca/.us or .ca@region/.us@region.
    # The extra list deliberately adds more provider IDs and is merged before splitting.
    for country, minimum_channels, minimum_programmes in (
        ("ca", 30, 500), ("us", 100, 1000)
    ):
        result = merge([na_main, na_extra], only_country=country)
        ch, pr = counts(result)
        print(f"{country.upper()}: {ch} channels, {pr} programmes")
        if ch < minimum_channels or pr < minimum_programmes:
            raise RuntimeError(f"{country.upper()} coverage below safety threshold ({minimum_channels} channels / {minimum_programmes} programmes)")
        pair = write_pair(result, country)
        promote(pair, country)

    # New Zealand is built from Sky NZ; Australia is intentionally excluded for now.
    result = merge([WORK / "sky.co.nz.xml"])
    ch, pr = counts(result)
    print(f"NZ: {ch} channels, {pr} programmes")
    if ch < 1 or pr < 50:
        raise RuntimeError("NZ coverage below safety threshold")
    pair = write_pair(result, "nz")
    promote(pair, "nz")

    # UK listings come from the curated Sky selection plus Open-EPG UK.
    # Ireland (TV Ireland, built by the Ireland EPG workflow as ie.xml) is included too.
    combined = merge([
        ROOT / "sky-uk.xml.gz",
        WORK / "open-epg-uk.xml.gz",
        ROOT / "ie.xml",
        ROOT / "ua.xml.gz", ROOT / "nz.xml.gz",
        ROOT / "ca.xml.gz", ROOT / "us.xml.gz",
        WORK / "bbc-nordic.xml",
        WORK / "samsung-true-crime-uk.xml",
    ], id_aliases={"BBCNordic.uk@SD": "BBCNordic.uk"}, optional=[
        # Extra third-party feeds; lower priority than the curated sources above.
        WORK / "epgshare-uk1.xml.gz",
        WORK / "epgshare-ua1.xml.gz",
        WORK / "open-epg-ua.xml.gz",
        WORK / "epgshare-au1.xml.gz",
        WORK / "epgshare-nz1.xml.gz",
        WORK / "open-epg-au.xml.gz",
        WORK / "open-epg-nz.xml.gz",
        WORK / "mjh-au.xml.gz",
        WORK / "mjh-nz.xml.gz",
    ])
    ch, pr = counts(combined)
    nordic_programmes = sum(1 for item in combined.findall("programme") if item.get("channel") == "BBCNordic.uk")
    print(f"COMBINED: {ch} channels, {pr} programmes; BBC Nordic: {nordic_programmes}")
    if not any(item.get("id") == "BBCNordic.uk" for item in combined.findall("channel")) or nordic_programmes < 5:
        raise RuntimeError("BBC Nordic missing from combined guide")
    if ch < 100 or pr < 1000:
        raise RuntimeError("Combined guide failed minimum coverage validation")
    pair = write_pair(combined, "combined")
    promote(pair, "combined")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise
