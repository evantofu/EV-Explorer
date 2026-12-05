"""Benchmark the nearby-station search against the bundled charging-station snapshot.

Compares the API's vectorized NumPy implementation (``main.stations_nearby``, called
directly and unchanged) with a plain Python loop that returns the same records.
Before timing, both versions must return identical station records with identical
distances in the same order (stations tied at exactly the same distance are compared
by ID, because the API's sort does not fix their relative order).

Usage:
    python scripts/benchmark_nearby.py [--queries 30] [--warmup 3] [--seed 42]
"""

import argparse
import math
from pathlib import Path
import random
import statistics
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ev-app/backend"))
import main  # noqa: E402

EARTH_RADIUS_KM = 6371


def loop_nearby(rows, lat, lon, radius_km=25, dc_fast_only=False, limit=200):
    """Plain-Python equivalent of main.stations_nearby: one haversine per station."""
    lat_rad = math.radians(lat)
    cos_lat = math.cos(lat_rad)
    matches = []
    for index, station_lat, station_lon, dc_fast in rows:
        if dc_fast_only and not dc_fast > 0:
            continue
        phi = math.radians(station_lat)
        dphi = phi - lat_rad
        dlon = math.radians(station_lon - lon)
        a = math.sin(dphi / 2) ** 2 + cos_lat * math.cos(phi) * math.sin(dlon / 2) ** 2
        distance = EARTH_RADIUS_KM * 2 * math.asin(math.sqrt(min(max(a, 0.0), 1.0)))
        if distance <= radius_km:
            matches.append((distance, index))
    matches.sort(key=lambda match: match[0])
    matches = matches[:limit]
    stations = main._load_stations()
    selected = stations.loc[[index for _, index in matches]].copy()
    selected["distance_km"] = [distance for distance, _ in matches]
    return main._df_to_records(selected[[c for c in main.STATION_FIELDS if c in selected]])


def vectorized_nearby(rows, lat, lon, radius_km=25, dc_fast_only=False, limit=200):
    return main.stations_nearby(lat=lat, lon=lon, radius_km=radius_km, dc_fast_only=dc_fast_only, limit=limit)


def canonical(records):
    """Order stations at exactly equal distance by ID.

    The API sorts with pandas' default (unstable) quicksort, so stations sharing
    coordinates can come back in either order; everything else must match exactly.
    """
    return sorted(records, key=lambda record: (record["distance_km"], record["station_id"]))


def time_queries(function, rows, queries):
    timings = []
    for query in queries:
        start = time.perf_counter()
        function(rows, **query)
        timings.append(time.perf_counter() - start)
    return timings


def main_cli() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--queries", type=int, default=30, help="timed queries (minimum 20)")
    parser.add_argument("--warmup", type=int, default=3, help="untimed warm-up queries per version")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.queries < 20:
        parser.error("--queries must be at least 20")

    stations = main._load_stations()
    valid = stations.dropna(subset=["latitude", "longitude"])
    # Extracted once, like the cached DataFrame the API reuses for every request.
    rows = list(
        zip(
            valid.index.tolist(),
            valid["latitude"].tolist(),
            valid["longitude"].tolist(),
            valid["dc_fast_count"].tolist(),
        )
    )

    # Centre each query on a randomly chosen station so searches return real results.
    rng = random.Random(args.seed)
    queries = []
    for _ in range(args.warmup + args.queries):
        _, lat, lon, _ = rng.choice(rows)
        queries.append(
            dict(
                lat=lat + rng.uniform(-0.05, 0.05),
                lon=lon + rng.uniform(-0.05, 0.05),
                radius_km=rng.choice([5, 25, 100]),
                dc_fast_only=rng.random() < 0.25,
                limit=200,
            )
        )
    warmup, timed = queries[: args.warmup], queries[args.warmup :]

    for query in queries:
        expected = vectorized_nearby(rows, **query)
        actual = loop_nearby(rows, **query)
        same_distances = [r["distance_km"] for r in actual] == [r["distance_km"] for r in expected]
        if not same_distances or canonical(actual) != canonical(expected):
            sys.exit(f"Mismatch for query {query}: implementations returned different stations")
    print(f"Verified identical results for {len(queries)} queries.")

    for function in (vectorized_nearby, loop_nearby):
        time_queries(function, rows, warmup)
    vectorized = statistics.median(time_queries(vectorized_nearby, rows, timed))
    loop = statistics.median(time_queries(loop_nearby, rows, timed))

    print(f"Stations: {len(stations):,} ({len(rows):,} with coordinates)")
    print(f"Queries: {len(timed)} timed after {len(warmup)} warm-up, seed {args.seed}")
    print(f"Vectorized median: {vectorized * 1000:.3f} ms")
    print(f"Python loop median: {loop * 1000:.3f} ms")
    print(f"Speedup: {loop / vectorized:.2f}x")


if __name__ == "__main__":
    main_cli()
