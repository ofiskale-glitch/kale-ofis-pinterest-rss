import copy
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

from rss_builder import MEDIA, parse_catalog, release, render_rss, validate_state

ROOT = Path(__file__).resolve().parents[0]
NOW = datetime(2026, 12, 3, 18, 0, tzinfo=timezone.utc)
EMPTY = {"version": 1, "last_release_day": None, "released": []}


def product(i):
    return {"id": str(i), "title": "Ürün & " + str(i), "description": "Doğal ahşap ofis mobilyası.",
            "link": f"https://kaleofis.com/urun-{i}/", "image": f"https://kaleofis.com/images/{i}.jpg"}


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.products = [product(i) for i in range(1, 41)]
        self.baseline = {"ids": ["1", "2", "3"]}

    def test_daily_limit_and_retries(self):
        state, selected = release(self.products, EMPTY, self.baseline, NOW)
        self.assertEqual(len(selected), 10)
        self.assertEqual(selected[0]["id"], "4")
        for i in range(5):
            repeated, more = release(self.products, state, self.baseline, NOW + timedelta(minutes=i))
            self.assertEqual(repeated, state)
            self.assertEqual(more, [])
        self.assertEqual(EMPTY["released"], [])

    def test_next_day_and_no_catch_up_burst(self):
        state, first = release(self.products, EMPTY, self.baseline, NOW)
        state, second = release(self.products, state, self.baseline, NOW + timedelta(days=7))
        self.assertEqual(len(second), 10)
        self.assertTrue(set(p["id"] for p in first).isdisjoint(p["id"] for p in second))
        self.assertEqual(len(state["released"]), 20)

    def test_istanbul_midnight(self):
        before = datetime(2026, 12, 3, 20, 59, tzinfo=timezone.utc)
        state, _ = release(self.products, EMPTY, self.baseline, before)
        next_state, selected = release(self.products, state, self.baseline, before + timedelta(minutes=2))
        self.assertEqual(len(selected), 10)
        self.assertEqual(next_state["last_release_day"], "2026-12-04")

    def test_duplicate_urls_and_baseline_links_are_excluded(self):
        products = copy.deepcopy(self.products)
        products[4]["link"] = products[3]["link"]
        baseline = {"ids": ["1"], "links": [products[1]["link"]]}
        state, selected = release(products, EMPTY, baseline, NOW)
        self.assertNotIn("2", {p["id"] for p in selected})
        self.assertEqual(len({p["link"] for p in selected}), 10)

    def test_exhausted_inventory_does_not_restart(self):
        state = copy.deepcopy(EMPTY)
        for day in range(5):
            state, _ = release(self.products, state, self.baseline, NOW + timedelta(days=day))
        state, selected = release(self.products, state, self.baseline, NOW + timedelta(days=5))
        self.assertEqual(len(state["released"]), 37)
        self.assertEqual(selected, [])

    def test_corrupt_history_and_clock_fail_closed(self):
        for bad in ({}, {"version": 1, "released": None}, {"version": 2, "released": []}):
            with self.assertRaises(ValueError):
                release(self.products, bad, self.baseline, NOW)
        state, _ = release(self.products, EMPTY, self.baseline, NOW)
        with self.assertRaises(ValueError):
            release(self.products, state, self.baseline, NOW - timedelta(days=1))
        duplicate = copy.deepcopy(state)
        duplicate["released"].append(duplicate["released"][0])
        with self.assertRaises(ValueError):
            validate_state(duplicate)

    def test_stable_guids_and_single_image_xml(self):
        state, selected = release(self.products, EMPTY, self.baseline, NOW)
        first_xml = render_rss(state)
        state, _ = release(self.products, state, self.baseline, NOW + timedelta(hours=1))
        self.assertEqual(first_xml, render_rss(state))
        items = ET.fromstring(first_xml).findall("./channel/item")
        self.assertEqual(len(items), 10)
        for item, original in zip(items, selected):
            self.assertEqual(item.findtext("title"), original["title"])
            self.assertEqual(len(item.findall("{" + MEDIA + "}content")), 1)
            self.assertEqual(item.find("guid").attrib["isPermaLink"], "false")
            self.assertNotIn("utm_", item.findtext("link"))

    def test_rolling_feed_keeps_permanent_history(self):
        products = [product(i) for i in range(1, 241)]
        state = copy.deepcopy(EMPTY)
        for day in range(24):
            state, _ = release(products, state, self.baseline, NOW + timedelta(days=day))
        self.assertEqual(len(state["released"]), 237)
        self.assertEqual(len(ET.fromstring(render_rss(state)).findall("./channel/item")), 200)
        state, selected = release(products, state, self.baseline, NOW + timedelta(days=30))
        self.assertEqual(selected, [])


class CatalogTests(unittest.TestCase):
    def test_live_catalog_sample(self):
        products = parse_catalog((ROOT / "catalog_sample.xml").read_bytes())
        self.assertEqual(len(products), 28)
        self.assertEqual(products[0]["id"], min((p["id"] for p in products), key=int))
        self.assertTrue(all(p["image"].startswith("https://kaleofis.com/") for p in products))
        self.assertTrue(all(len(p["description"]) <= 450 for p in products))
        baseline = json.loads((ROOT / "baseline_ids.json").read_text())
        _, selected = release(products, EMPTY, baseline, NOW)
        self.assertEqual(len(selected), 10)
        self.assertTrue(set(p["id"] for p in selected).isdisjoint(baseline["ids"]))

    def test_invalid_products_are_skipped(self):
        def item(pid, title="Masa", availability="in stock", image="https://kaleofis.com/a.jpg", price="100", link="https://kaleofis.com/masa/"):
            return f'<item><g:id>{pid}</g:id><title>{title}</title><link>{link}</link><g:image_link>{image}</g:image_link><g:availability>{availability}</g:availability><g:price>{price}</g:price></item>'
        xml = '<rss xmlns:g="http://base.google.com/ns/1.0"><channel>' + item(1) + item(2, title="DENEME") + item(3, availability="out of stock") + item(4, image="") + item(5, price="0") + item(6, price="NaN") + item(7, link="https://example.com/") + '</channel></rss>'
        self.assertEqual([p["id"] for p in parse_catalog(xml.encode())], ["1"])

    def test_malformed_and_entity_documents_are_rejected(self):
        for payload in (b'<html>Cloudflare challenge</html>', b'<rss><channel>', b'<!DOCTYPE rss><rss><channel/></rss>', b'<rss><channel/></rss>'):
            with self.assertRaises((ValueError, ET.ParseError)):
                parse_catalog(payload)


if __name__ == "__main__":
    unittest.main()
