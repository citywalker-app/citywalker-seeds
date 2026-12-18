# citywalker-seeds

Region seeds for [CityWalker](https://citywalker.app), an Android app for exploring your city on foot. Each seed divides a city into a handful of walkable regions (districts, neighborhoods, boroughs) so the app can track which parts of a city you have covered.

The interesting part for non-CityWalker users: `seed_generator.py` is a standalone tool that turns any city's open data into clustered, named, walkable regions. Point it at a city name (OpenStreetMap), a GeoJSON URL (ArcGIS or any open data portal), or a local Shapefile, and it produces clean region polygons plus an interactive HTML preview. No API keys, no paid services.

## Disclaimer

Region boundaries are approximate and intended for exploration tracking, not authoritative administrative use. Where a city has too many districts for practical use, the generator clusters them into larger walkable zones.

## How the app uses this repo

The Android and iOS apps download [`region_seeds.json`](region_seeds.json) from this repo's `main` branch, check for a newer one at most every 5 minutes, and fall back to a bundled copy. That file is a built artifact: the source of truth is the per-city files in [`cities/`](cities/), assembled by [`build.py`](build.py). Do not edit `region_seeds.json` by hand. The build also thins each outline so that no border moves by more than 2 m (`simplify_outlines.py`); the files in `cities/` keep full detail.

## Adding a city

You need Python 3.10+ and `shapely` (`pip install -r requirements.txt`): the build uses it to check that the outlines of two cities do not overlap, and the generator for cluster polygons. `pyshp` (Shapefile input) is optional.

The simplest path uses OpenStreetMap admin boundaries:

```bash
python3 seed_generator.py "Mainz" DE
```

This finds the city relation on Nominatim, probes admin levels for its districts, downloads each polygon from Overpass (politely, with caching and resume support), clusters districts with k-means if there are more than 20, and writes:

- `cities/mainz_de.json`, the seed with source metadata
- `previews/mainz_de.html`, an interactive Leaflet map to eyeball the result
- `region_seeds.json`, rebuilt with the catalog version bumped

Open the preview in a browser before committing. If the regions look wrong, common fixes:

```bash
# Force a specific OSM admin level for districts
python3 seed_generator.py "Tokyo" JP --admin-level 7

# Control clustering
python3 seed_generator.py "Sacramento" US --max-regions 12
python3 seed_generator.py "Berlin" DE --clusters 10

# Preview only, write nothing
python3 seed_generator.py "Oslo" NO --dry-run
```

OSM admin boundaries are sometimes missing or poor. Many cities publish better neighborhood data themselves, and the generator can use it directly:

```bash
# GeoJSON from a city open data portal (ArcGIS FeatureServer shown here)
python3 seed_generator.py "Sacramento" US \
  --geojson-url "https://services5.arcgis.com/.../query?where=1%3D1&outFields=*&f=geojson&outSR=4326" \
  --name-field NAME \
  --source-license "CC-BY-4.0" \
  --source-attribution "City of Sacramento Open Data"

# Local Shapefile (UTM coordinates are reprojected to WGS84)
python3 seed_generator.py "Ingolstadt" DE \
  --shapefile path/to/Bezirke_Polygon.shp --name-field bezname --utm-zone 32 \
  --source-license "DL-DE/BY-2-0" \
  --source-attribution "Stadt Ingolstadt Open Data"
```

When you use a non-OSM source, record its license and attribution. The build fails without them.

Then validate and open a PR (see [CONTRIBUTING.md](CONTRIBUTING.md)):

```bash
python3 build.py --check
```

## Seed format

Each file in `cities/` looks like this:

```jsonc
{
  "id": "mainz_de",              // permanent: the file name when first assigned
  "name": "Mainz",
  "countryCode": "DE",
  "regions": [
    {
      "id": 1,                   // permanent whole number, unique in the city, never reused
      "name": "Altstadt",
      "osmId": 12345,            // null for clustered or non-OSM regions
      "adminLevel": 9,           // null for clustered or non-OSM regions
      "isPointFallback": false,
      "boundingBox": { "minLat": 49.98, "maxLat": 50.01, "minLng": 8.26, "maxLng": 8.29 },
      "encodedPolyline": "..."   // Google encoded polyline of the region outline
      // "splitFrom": 3          // on a part split off region 3 in a reseed
    }
  ],
  "retired": [                   // only when a region went away; omitted otherwise
    { "id": 4, "mergedInto": 1 } // mergedInto: the region that took it over, or null;
                                 // plus "splitFrom" if it had one when retired
  ],
  "source": {
    "method": "osm",             // osm | geojson | shapefile | manual
    "license": "ODbL-1.0",
    "attribution": "© OpenStreetMap contributors"
  }
}
```

### Ids

Challenges (Complete a City Together) find their area by the city `id` and a region
`id`, so ids never change: a renamed region keeps its id, a region that goes away moves
to `retired` (with `mergedInto`), and an id is never reused. **An id never loses a split
part:** when a region splits, its id is retired and every part, even one that keeps the
name, gets a new id with `splitFrom`, so a challenge on the old id still covers the whole
area and one made later on a part covers only that part. A carried region keeps its
`splitFrom`, and published `splitFrom` and `retired` entries never change. Region names are
unique within a city (phones match their downloaded rows by name).

**Names:** region names may change when the id is kept; ids never change. A renamed
region reads as a reseed on the phone, which rebuilds that city's regions and re-files
its streets on the next open, so `build.py` stops on a rename unless it gets
`--allow-renamed-regions`, and a reseed that renames goes through a PR with
`[allow-renamed-regions]` in a commit message, never a direct push to `main`. City names
may change only if the old name goes into the city's `aliases`, and a published alias
never goes away, because phones find their catalog city by the name they stored.
`build.py` refuses a city rename without that alias, a dropped alias, and any dropped name
of a city or region published before it had an id; `--allow-removed-regions` (in CI,
`[allow-removed-regions]` in a commit message) lets an intended one through.

Known limit, by choice: a split part that is later merged into an unrelated region drops
out of challenges on the original id (the apps don't follow that merge, since it would add
the whole unrelated region's streets). `seed_generator.py` assigns them (a reseed carries the old ones over by name,
then by area, and prints what it decided), `assign_ids.py` adds missing ones to files
edited by hand, and `build.py` refuses a build that changes or drops a published id.

`build.py` validates every file (schema, polyline decodes, bounding box matches the polygon) and assembles `region_seeds.json`, stripping the `source` block to keep the app download small. The catalog version in [`VERSION`](VERSION) is bumped automatically by the generator; the app uses it to detect updates.

## License

Code is MIT. City data derived from OpenStreetMap is © OpenStreetMap contributors, under the [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). Cities built from municipal open data carry their own license and attribution in their `source` block. See [LICENSE](LICENSE).
