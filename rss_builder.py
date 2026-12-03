#!/usr/bin/env python3
"""Release up to ten previously unseen products per Istanbul date, without WordPress writes."""
from __future__ import annotations

import argparse
import copy
import hashlib
import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from email.utils import format_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from zoneinfo import ZoneInfo

CATALOG = "https://kaleofis.com/wp-content/uploads/woo-product-feed-pro/xml/2kdc9i16tdrq7f4zsmfbu3p8bz02fspg.xml"
G = "{http://base.google.com/ns/1.0}"
MEDIA = "http://search.yahoo.com/mrss/"
LIMIT = 10
MAX_BYTES = 16 * 1024 * 1024
ET.register_namespace("media", MEDIA)


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def clean_text(value, limit):
    parser = PlainText()
    parser.feed(value or "")
    value = re.sub(r"\s+", " ", " ".join(parser.parts)).strip()
    return value if len(value) <= limit else value[:limit - 1].rsplit(" ", 1)[0] + "…"


def canonical_url(value):
    parts = urlsplit(value.strip())
    if parts.scheme != "https" or parts.hostname not in {"kaleofis.com", "www.kaleofis.com"}:
        raise ValueError("Product/image URL is outside the claimed HTTPS domain")
    if parts.username or parts.password or parts.port not in (None, 443):
        raise ValueError("Unexpected URL authority")
    return urlunsplit(("https", "kaleofis.com", parts.path, "", ""))


def parse_catalog(payload):
    if len(payload) > MAX_BYTES or b"<!DOCTYPE" in payload.upper() or b"<!ENTITY" in payload.upper():
        raise ValueError("Unsafe or oversized XML document")
    root = ET.fromstring(payload)
    if root.tag != "rss" or root.find("channel") is None:
        raise ValueError("Expected an RSS catalog")
    products, seen = [], set()
    for node in root.findall("./channel/item"):
        def field(name):
            return (node.findtext(G + name) or node.findtext(name) or "").strip()
        pid = field("id")
        title = clean_text(field("title"), 100)
        description = clean_text(field("description"), 450)
        if not re.fullmatch(r"[0-9]+", pid) or pid in seen:
            continue
        if not title or re.search(r"\b(deneme|test|örnek ürün)\b", title, re.I):
            continue
        if field("availability").lower().replace("_", " ") != "in stock":
            continue
        try:
            price = Decimal(field("price").split()[0])
            if not price.is_finite() or price <= 0:
                continue
            link = canonical_url(field("link"))
            image = canonical_url(field("image_link"))
        except (ValueError, InvalidOperation, IndexError):
            continue
        if not description:
            description = title + " — Kale Ofis Mobilyaları. Ürün detaylarını inceleyin."
        products.append(dict(id=pid, title=title, description=description, link=link, image=image))
        seen.add(pid)
    if not products:
        raise ValueError("Catalog contains no eligible products; state is unchanged")
    return sorted(products, key=lambda product: int(product["id"]))


def validate_state(state):
    if not isinstance(state, dict) or state.get("version") != 1:
        raise ValueError("Invalid history; refusing to reset it")
    entries, day = state.get("released"), state.get("last_release_day")
    if not isinstance(entries, list) or (day is not None and not isinstance(day, str)):
        raise ValueError("Invalid release history")
    if day is not None:
        datetime.strptime(day, "%Y-%m-%d")
    ids, links = set(), set()
    for product in entries:
        if not isinstance(product, dict) or any(not isinstance(product.get(k), str) or not product[k]
            for k in ("id", "title", "description", "link", "image", "released_at")):
            raise ValueError("Incomplete release record")
        if product["id"] in ids or product["link"] in links:
            raise ValueError("Duplicate history record")
        canonical_url(product["link"])
        canonical_url(product["image"])
        timestamp = datetime.fromisoformat(product["released_at"])
        if timestamp.tzinfo is None or day is None or timestamp.astimezone(ZoneInfo("Europe/Istanbul")).date().isoformat() > day:
            raise ValueError("Invalid release timestamp")
        ids.add(product["id"])
        links.add(product["link"])


def release(products, state, baseline, now):
    validate_state(state)
    if now.tzinfo is None:
        raise ValueError("A timezone-aware clock is required")
    if not isinstance(baseline.get("ids"), list) or not baseline["ids"]:
        raise ValueError("The exclusion baseline is required")
    today = now.astimezone(ZoneInfo("Europe/Istanbul")).date().isoformat()
    last = state["last_release_day"]
    if last and last > today:
        raise ValueError("Clock precedes stored history")
    if last == today:
        return copy.deepcopy(state), []
    result = copy.deepcopy(state)
    excluded = set(baseline["ids"]) | {p["id"] for p in result["released"]}
    links = set(baseline.get("links", [])) | {p["link"] for p in result["released"]}
    selected = []
    for product in products:
        if product["id"] in excluded or product["link"] in links:
            continue
        entry = dict(product, released_at=now.astimezone(timezone.utc).isoformat())
        selected.append(entry)
        excluded.add(entry["id"])
        links.add(entry["link"])
        if len(selected) == LIMIT:
            break
    result["released"].extend(selected)
    result["last_release_day"] = today
    return result, selected


def render_rss(state):
    validate_state(state)
    root = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(root, "channel")
    for key, value in {"title": "Kale Ofis — Yeni Ürünler", "link": "https://kaleofis.com/",
                       "description": "Kale Ofis Mobilyaları ürünleri", "language": "tr-TR", "ttl": "60"}.items():
        ET.SubElement(channel, key).text = value
    for product in state["released"][-200:]:
        item = ET.SubElement(channel, "item")
        for key in ("title", "description", "link"):
            ET.SubElement(item, key).text = product[key]
        ET.SubElement(item, "guid", {"isPermaLink": "false"}).text = "kaleofis-product-" + product["id"]
        stamp = datetime.fromisoformat(product["released_at"]).astimezone(timezone.utc)
        ET.SubElement(item, "pubDate").text = format_datetime(stamp, usegmt=True)
        # Exactly one image source per item. No duplicate enclosure / inline image.
        ET.SubElement(item, "{" + MEDIA + "}content", {"url": product["image"], "medium": "image"})
    ET.indent(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def atomic_write(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(payload)
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", type=Path, help="Local XML fixture; live catalog is the default")
    parser.add_argument("--state", type=Path, default=Path("state.json"))
    parser.add_argument("--baseline", type=Path, default=Path("baseline_ids.json"))
    parser.add_argument("--output", type=Path, default=Path("public"))
    parser.add_argument("--check", action="store_true", help="Read-only validation; never changes release history")
    args = parser.parse_args()
    # Missing or corrupt state is fatal. It must never silently start again.
    state = json.loads(args.state.read_text())
    baseline = json.loads(args.baseline.read_text())
    if args.catalog:
        payload = args.catalog.read_bytes()
    else:
        request = urllib.request.Request(CATALOG, headers={"User-Agent": "KaleOfis-PinterestRSS/1.0", "Accept": "application/xml,text/xml"})
        with urllib.request.urlopen(request, timeout=60) as response:
            payload = response.read(MAX_BYTES + 1)
    products = parse_catalog(payload)
    updated, selected = release(products, state, baseline, datetime.now(timezone.utc))
    rss = render_rss(updated)
    if not args.check:
        # Commit this state to Git BEFORE uploading/deploying public/. The workflow enforces that order.
        atomic_write(args.state, (json.dumps(updated, ensure_ascii=False, indent=2) + "\n").encode())
        atomic_write(args.output / "pinterest.xml", rss)
        listing = "".join("<li><a href=\"" + html.escape(p["link"], quote=True) + "\">" + html.escape(p["title"]) + "</a></li>" for p in updated["released"][-10:])
        page = '<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Kale Ofis Pinterest RSS</title><style>body{font:18px/1.6 system-ui;max-width:720px;margin:50px auto;padding:20px}a{color:#17604b}</style><h1>Kale Ofis Pinterest RSS</h1><p><a href="pinterest.xml">Ürün akışını aç</a></p><p>Her İstanbul takvim gününde en fazla 10 yeni ürün akışa eklenir. Burada listelenmesi, Pinterest’te yayınlandığının teyidi değildir.</p><ul>' + listing + '</ul><p><a href="https://kaleofis.com/">Kale Ofis Mobilyaları</a></p></html>'
        atomic_write(args.output / "index.html", page.encode())
        atomic_write(args.output / ".nojekyll", b"")
    print(json.dumps({"eligible_products": len(products), "new_releases": len(selected), "released_total": len(updated["released"]), "rss_sha256": hashlib.sha256(rss).hexdigest(), "check_only": args.check}))


if __name__ == "__main__":
    main()
