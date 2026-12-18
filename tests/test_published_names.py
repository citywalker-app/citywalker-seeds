"""
Tests for build.check_published_names: which renames the apps can follow.

  python3 -m unittest discover -s tests
"""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from build import check_published_names  # noqa: E402


def region(rid, name):
    r = {"name": name, "boundingBox": {}, "encodedPolyline": None}
    if rid is not None:
        r["id"] = rid
    return r


def catalog(*cities):
    return {"version": 1, "cities": list(cities)}


def mainz(**extra):
    city = {"id": "mainz_de", "name": "Mainz", "countryCode": "DE",
            "regions": [region(1, "Altstadt"), region(2, "Neustadt")]}
    city.update(extra)
    return city


class PublishedNamesTest(unittest.TestCase):
    def check(self, old, new):
        removed, _, added = check_published_names(catalog(old), catalog(new))
        return removed, added

    def renamed(self, old, new):
        return check_published_names(catalog(old), catalog(new))[1]

    def test_unchanged_catalog_passes(self):
        removed, added = self.check(mainz(), mainz())
        self.assertEqual(removed, [])
        self.assertEqual(added, [])

    def test_region_rename_keeping_id_passes(self):
        new = mainz()
        new["regions"][1]["name"] = "Mainz-Neustadt"
        removed, added = self.check(mainz(), new)
        self.assertEqual(removed, [])
        self.assertEqual(added, [])  # same id: not a new region

    def test_region_rename_is_listed_for_a_pr(self):
        new = mainz()
        new["regions"][1]["name"] = "Mainz-Neustadt"
        self.assertEqual(self.renamed(mainz(), new),
                         ["Mainz (DE): region 2 'Neustadt' → 'Mainz-Neustadt'"])

    def test_unchanged_catalog_lists_no_renames(self):
        self.assertEqual(self.renamed(mainz(aliases=["Maence"]), mainz(aliases=["Maence"])), [])

    def test_region_retired_passes(self):
        new = mainz(retired=[{"id": 2, "mergedInto": 1}])
        new["regions"] = [region(1, "Altstadt")]
        removed, _ = self.check(mainz(), new)
        self.assertEqual(removed, [])

    def test_region_dropped_without_id_kept_fails(self):
        new = mainz()
        new["regions"] = [region(1, "Altstadt")]
        removed, _ = self.check(mainz(), new)
        self.assertEqual(len(removed), 1)
        self.assertIn("Neustadt", removed[0])

    def test_region_id_replaced_by_new_id_fails(self):
        new = mainz()
        new["regions"] = [region(1, "Altstadt"), region(3, "Neustadt")]
        removed, added = self.check(mainz(), new)
        self.assertEqual(len(removed), 1)
        self.assertIn("region 2", removed[0])
        self.assertEqual(added, ["Mainz (DE): new regions Neustadt"])

    def test_city_rename_without_alias_fails(self):
        removed, _ = self.check(mainz(), mainz(name="Mainz am Rhein"))
        self.assertEqual(len(removed), 1)
        self.assertIn("aliases", removed[0])

    def test_city_rename_with_old_name_in_aliases_passes(self):
        removed, _ = self.check(mainz(), mainz(name="Mainz am Rhein", aliases=["Mainz"]))
        self.assertEqual(removed, [])

    def test_city_rename_with_alias_is_listed_for_a_pr(self):
        self.assertEqual(self.renamed(mainz(), mainz(name="Mainz am Rhein", aliases=["Mainz"])),
                         ["Mainz (DE): city renamed to 'Mainz am Rhein' (old name kept in 'aliases')"])

    def test_dropped_alias_fails(self):
        removed, _ = self.check(mainz(aliases=["Maence", "Meenz"]), mainz(aliases=["Meenz"]))
        self.assertEqual(len(removed), 1)
        self.assertIn("Maence", removed[0])

    def test_alias_kept_as_new_name_passes(self):
        removed, _ = self.check(mainz(aliases=["Meenz"]), mainz(name="Meenz", aliases=["Mainz"]))
        self.assertEqual(removed, [])

    def test_second_rename_dropping_first_old_name_fails(self):
        old = mainz(name="Mainz am Rhein", aliases=["Mainz"])
        new = mainz(name="Stadt Mainz", aliases=["Mainz am Rhein"])
        removed, _ = self.check(old, new)
        self.assertEqual(len(removed), 1)
        self.assertIn("aliases Mainz no longer listed", removed[0])

    def test_city_country_change_fails(self):
        removed, _ = self.check(mainz(), mainz(countryCode="AT", aliases=["Mainz"]))
        self.assertEqual(len(removed), 1)

    def test_city_id_gone_fails(self):
        removed, _ = self.check(mainz(), mainz(id="mainz_new"))
        self.assertEqual(removed, ["Mainz (DE): city no longer in the catalog"])

    def test_idless_region_rename_fails(self):
        old = {"name": "Kurobe", "countryCode": "JP",
               "regions": [region(None, "A"), region(None, "B")]}
        new = copy.deepcopy(old)
        new["regions"][1]["name"] = "B2"
        removed, added = self.check(old, new)
        self.assertEqual(removed, ["Kurobe (JP): regions B no longer in the catalog"])
        self.assertEqual(added, ["Kurobe (JP): new regions B2"])

    def test_idless_region_given_id_keeping_name_passes(self):
        old = {"name": "Kurobe", "countryCode": "JP", "regions": [region(None, "A")]}
        new = {"id": "kurobe_jp", "name": "Kurobe", "countryCode": "JP", "regions": [region(1, "A")]}
        removed, added = self.check(old, new)
        self.assertEqual(removed, [])
        self.assertEqual(added, [])

    def test_idless_duplicate_name_drop_fails(self):
        old = {"name": "Kurobe", "countryCode": "JP", "regions": [region(None, "A"), region(None, "A")]}
        new = {"name": "Kurobe", "countryCode": "JP", "regions": [region(None, "A")]}
        removed, _ = self.check(old, new)
        self.assertEqual(removed, ["Kurobe (JP): regions A no longer in the catalog"])

    def test_idless_city_rename_without_alias_fails(self):
        old = {"name": "Kurobe", "countryCode": "JP", "regions": [region(None, "A")]}
        new = {"name": "Kurobe-shi", "countryCode": "JP", "regions": [region(None, "A")]}
        removed, _ = self.check(old, new)
        self.assertEqual(removed, ["Kurobe (JP): city no longer in the catalog"])

    def test_idless_city_rename_with_alias_passes(self):
        old = {"name": "Kurobe", "countryCode": "JP", "regions": [region(None, "A")]}
        new = {"id": "kurobe_jp", "name": "Kurobe-shi", "countryCode": "JP",
               "aliases": ["Kurobe"], "regions": [region(1, "A")]}
        removed, _ = self.check(old, new)
        self.assertEqual(removed, [])

    def test_added_region_warns(self):
        new = mainz()
        new["regions"].append(region(3, "Gonsenheim"))
        removed, added = self.check(mainz(), new)
        self.assertEqual(removed, [])
        self.assertEqual(added, ["Mainz (DE): new regions Gonsenheim"])


if __name__ == "__main__":
    unittest.main()
