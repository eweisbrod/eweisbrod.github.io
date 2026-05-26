# Leaflet cluster map of talk locations.
#
# Run from the _talks/ directory:
#     cd _talks && python ../talkmap.py
#
# Reads existing ../talkmap/org-locations.js as a cache, geocodes only
# locations that aren't already cached, auto-counts talks per location,
# and writes ../talkmap/org-locations.js. Existing cached entries are
# preserved across runs even if no current talk references them.
#
# Requires: geopy

import glob
import re

from geopy import Nominatim
from geopy.extra.rate_limiter import RateLimiter

OUTPUT_FILE = "../talkmap/org-locations.js"
SKIP_LOCATIONS = {"", "Virtual", "Location TBD"}
COUNT_SUFFIX = re.compile(r"\s*\(\d+ talks?\)\s*$")
ENTRY = re.compile(
    r'\[\s*"([^"]+)"\s*,\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\]'
)
LOCATION_FIELD = re.compile(r'^location:\s*"([^"]*)"', re.MULTILINE)


def strip_count(label):
    return COUNT_SUFFIX.sub("", label)


def load_cache(path):
    try:
        with open(path) as f:
            text = f.read()
    except FileNotFoundError:
        return {}
    cache = {}
    for label, lat, lon in ENTRY.findall(text):
        cache[strip_count(label)] = (float(lat), float(lon))
    return cache


def extract_location(md_path):
    with open(md_path, encoding="utf-8") as f:
        text = f.read()
    m = LOCATION_FIELD.search(text)
    return m.group(1) if m else ""


def main():
    md_files = sorted(glob.glob("*.md"))

    counts = {}
    for path in md_files:
        loc = extract_location(path)
        if loc in SKIP_LOCATIONS:
            continue
        counts[loc] = counts.get(loc, 0) + 1

    cache = load_cache(OUTPUT_FILE)

    geocoder = Nominatim(user_agent="talkmap", timeout=10)
    geocode = RateLimiter(geocoder.geocode, min_delay_seconds=1.1)
    for loc in counts:
        if loc in cache:
            continue
        print(f"Geocoding new location: {loc}")
        result = geocode(loc)
        if result is None:
            print(f"  WARNING: Nominatim returned None for {loc}; skipping")
            continue
        cache[loc] = (result.latitude, result.longitude)
        print(f"  -> {result.latitude}, {result.longitude}")

    output_order = list(cache.keys())
    for loc in counts:
        if loc not in cache or loc in output_order:
            continue
        output_order.append(loc)

    lines = ["var addressPoints = ["]
    for i, name in enumerate(output_order):
        lat, lon = cache[name]
        n = counts.get(name, 0)
        label = f"{name} ({n} talks)" if n > 1 else name
        comma = "," if i < len(output_order) - 1 else ""
        lines.append(f'  ["{label}", {lat}, {lon}]{comma}')
    lines.append("];")

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"\nWrote {len(output_order)} locations to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
