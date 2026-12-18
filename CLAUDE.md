# citywalker-seeds

Public repo. Region seeds for CityWalker — each seed divides a city into
walkable regions (districts, boroughs, clusters) so the app can show which
parts the user has covered.

The Android and iOS apps download `region_seeds.json` from this repo's `main`
branch and cache it, with a bundled fallback. They check for a newer one at
most every 5 minutes (a conditional GET, at app open and before Add City), so
**pushing to `main` reaches every user within minutes — there is no staging.**

## Layout

- `cities/<slug>.json` — per-city source of truth, hand-editable.
- `region_seeds.json` — built artifact assembled by `build.py`. Never edit
  by hand.
- `VERSION` — bumped by the generator; CI checks it's in sync with the
  built file.
- `previews/<slug>.html` — Leaflet preview for each city, the main review
  artifact for PRs.
- `seed_generator.py` — the main tool. See README for full flag list.
- `build.py` — validates cities/*.json and rebuilds region_seeds.json.
- `assign_ids.py` — adds missing permanent ids (city and region) to cities/*.json;
  `seed_generator.py` does this itself, keeping a reseeded city's old ids.
- `simplify_outlines.py` — thins outlines for the built file (see below).

## Common commands

```bash
python3 seed_generator.py "Mainz" DE          # OSM, default
python3 seed_generator.py "Tokyo" JP --admin-level 7
python3 seed_generator.py "City" CC --dry-run
venv/bin/python3 build.py --check              # what CI runs (needs shapely)
venv/bin/python3 build.py                      # rebuild region_seeds.json
```

## Invariants

- **Ids never change.** Every city has an `id` and every region a whole-number
  `id`; challenges find their area by them. A reseed keeps them (the generator
  prints renames, splits and merges it detected: check them). A region that goes
  away moves to `retired` with `mergedInto`; ids are never reused. A split
  retires the old id and gives every part a new id with `splitFrom` ("an id
  never loses a split part"). Region names are unique within a city. `build.py`
  refuses a build that changes or drops a published id, `splitFrom` or `retired`
  entry. See README, "Ids".

- **A city's circle covers all of its outlines.** The apps test
  `centerLat`/`centerLng`/`radiusKm` first and the district outlines second,
  so an outline point outside the circle can never match by coordinate.
  Leave the three fields as `seed_generator.py` writes them. Circles of
  neighbouring cities may overlap: the outline test picks the city. (The
  old "no overlapping radii" rule was retired on 2026-10-13. It dated from
  when the circle was the only test, and shrinking circles to obey it cut
  off real city area.) Checked by `build.py`.
- **Outlines of two cities never overlap.** Where they do, the apps take
  whichever city comes first in the catalog. Checked by `build.py`, which
  needs shapely for it: run it as `venv/bin/python3 build.py`.
- **Region names may change when the id is kept. City names may change
  only if the old name goes into `aliases`. Ids never change.** Challenges
  (Complete a City Together) find their region by `id` and follow
  `mergedInto`/`splitFrom`, and both apps take a renamed region as a reseed
  (Android ≥ 3.7.2, iOS ≥ 1.4.1). But phones find their catalog city by the
  name + country they stored, so a renamed city needs its old name in the
  new entry's `aliases`, and a published alias never goes away. **A reseed
  that renames goes through a PR**, not a direct push to main: every phone
  with that city rebuilds its regions and re-files its streets on the next
  open, and until then a challenge on it shows "needs download". So
  `build.py` stops on any rename (region, or city with its alias) unless
  given `--allow-renamed-regions`; in CI, put `[allow-renamed-regions]` in a
  commit message of the PR. `build.py` matches published cities by `id` and
  refuses a build that renames a city without that alias, drops an alias, or
  drops a name of a city or region published before it had an id (in CI,
  `--check` compares with the PR's base or the commit before the push);
  rerun with `--allow-removed-regions` (which allows renames too) only when
  that's intended, and in CI put `[allow-removed-regions]` in a commit
  message. A missing or unreadable previous catalog fails the check instead
  of skipping it. If the PR is squash-merged, keep the tag in the squashed
  message, or main's run goes red afterwards (harmless: the PR check already
  passed). Adding regions to a city is allowed but changes the target of
  whole-city challenges, so it prints a warning.
- **Only seed too_large cities.** Cities that clean-download without
  hitting the Overpass size limit do not need seeds. Adding one just
  bloats the catalog. See
  [[feedback_seed_selection_rule]].
- **Every seed commit stages three files together**: `cities/<slug>.json`,
  `region_seeds.json`, and `VERSION`. Missing `VERSION` fails CI's sync
  check. See [[feedback_seed_commit_includes_VERSION]].
- **The built outlines are thinned; the sources are not.** `build.py` drops
  outline points that lie within 2 m of the border through their neighbours
  (`simplify_outlines.py`), which halves the catalog: 5.24 MB → 2.90 MB at
  v196. A border two regions share is thinned once and both get the same
  points, so the apps still merge shared borders exactly. Each outline keeps
  its four extreme points, so the box the apps download by (and the proxy
  caches by) is unchanged. If an outline would still cross itself after
  thinning, the build fails and names it. Edit `cities/` with full detail
  and let the build thin it. Do not change the tolerance lightly: the apps
  compare stored outlines with the catalog byte for byte, so a different
  tolerance reads as a reseed of every city (one-time re-persist of regions
  on every phone). The same goes for the thinning arithmetic: it uses only
  `+ - * /` so every machine builds the same bytes. `math.cos`, `hypot` or
  `sqrt` differ in the last bit between macOS and Linux, which made CI's sync
  check fail on every push from v197 to v198. shapely is pinned in
  `requirements.txt` for the same reason: its validity check decides which
  outlines keep their points. Bump it on purpose, and only if
  `build.py --check` still passes on the new version.
- **Non-OSM sources need license + attribution.** The build rejects
  `"license": "unknown"` because the app redistributes this data.

## Skills in this repo

- `seed-city` — end-to-end skill for adding or updating a seed, including
  the commit rules.
