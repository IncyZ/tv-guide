#!/usr/bin/env python3
"""Merge curated UK Sky listings with Open-EPG UK into a standalone XMLTV feed."""
from __future__ import annotations
import gzip
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = [
    ROOT / "epg-source" / "work" / "sky-uk-selected.xml",
    ROOT / "epg-source" / "work" / "open-epg-uk.xml.gz",
]

def read_root(path: Path) -> ET.Element:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as stream:
        return ET.parse(stream).getroot()

def main() -> None:
    channels = {}
    programmes = {}
    for path in SOURCES:
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Required UK source missing or empty: {path}")
        root = read_root(path)
        for channel in root.findall("channel"):
            cid = channel.get("id")
            if cid:
                channels.setdefault(cid, channel)
        for programme in root.findall("programme"):
            cid = programme.get("channel")
            start = programme.get("start")
            if cid and start:
                programmes.setdefault((cid, start), programme)

    if len(channels) < 50 or len(programmes) < 1000:
        raise RuntimeError(f"UK guide coverage too low: {len(channels)} channels / {len(programmes)} programmes")

    output = ET.Element("tv", {"generator-info-name": "IncyZ UK EPG"})
    output.extend(channels.values())
    output.extend(programmes.values())
    tree = ET.ElementTree(output)
    ET.indent(tree, space="  ")
    xml_path = ROOT / "uk.xml"
    gz_path = ROOT / "uk.xml.gz"
    tmp_xml = ROOT / "uk.xml.tmp"
    tmp_gz = ROOT / "uk.xml.gz.tmp"
    tree.write(tmp_xml, encoding="utf-8", xml_declaration=True)
    with open(tmp_xml, "rb") as source, open(tmp_gz, "wb") as raw_target:
        with gzip.GzipFile(fileobj=raw_target, mode="wb", compresslevel=9, mtime=0) as target:
            target.write(source.read())
    tmp_xml.replace(xml_path)
    tmp_gz.replace(gz_path)
    print(f"UK standalone guide: {len(channels)} channels, {len(programmes)} programmes")
    print(f"Created {xml_path.name} and {gz_path.name}")

if __name__ == "__main__":
    main()
