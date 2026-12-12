#!/usr/bin/env python3
"""Build data.json (Auckland train stations + timetable) from AT's public GTFS feed.

Source: https://gtfs.at.govt.nz/gtfs.zip (Auckland Transport open data, CC licence).
No API key needed for the static timetable. Real-time data needs an AT API key.
"""
import csv
import io
import json
import re
import sys
import urllib.request
import zipfile
from collections import defaultdict
from pathlib import Path

GTFS_URL = "https://gtfs.at.govt.nz/gtfs.zip"
OUT = Path(__file__).resolve().parent.parent / "data.json"

# Friendly display names / aliases for a few stations.
ALIASES = {
    "Karanga-a-Hape": "Karanga-a-Hape (K Road)",
    "Waitemata": "Waitematā (Britomart)",
    "Maungawhau": "Maungawhau (Mt Eden)",
    "Te Waihorotiu": "Te Waihorotiu (Aotea)",
}


def rows(zf, name):
    with zf.open(name) as f:
        text = io.TextIOWrapper(f, encoding="utf-8-sig", newline="")
        yield from csv.DictReader(text)


def clean_text(value, limit=80):
    """Strip markup/control characters from feed text before it reaches the page."""
    return re.sub(r"[<>\"\'&\x00-\x1f]", "", value or "").strip()[:limit]


def clean_station_name(name):
    name = re.sub(r"\s+Train Station\s*\d*\s*$", "", name).strip()
    name = re.sub(r"\s+Train Station\s*$", "", name).strip()
    return ALIASES.get(name, clean_text(name))


def minutes(t):
    h, m, s = (int(x) for x in t.split(":"))
    return h * 60 + m + (1 if s >= 30 else 0)


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else None
    if src:
        zf = zipfile.ZipFile(src)
    else:
        print(f"Downloading {GTFS_URL} ...")
        with urllib.request.urlopen(GTFS_URL, timeout=120) as resp:
            data = resp.read(200 * 1024 * 1024 + 1)
        if len(data) > 200 * 1024 * 1024:
            raise SystemExit("GTFS feed unexpectedly large; aborting")
        zf = zipfile.ZipFile(io.BytesIO(data))

    feed = next(rows(zf, "feed_info.txt"))

    routes = {}
    for r in rows(zf, "routes.txt"):
        if r["route_type"] == "2":  # rail
            routes[r["route_id"]] = {
                "code": clean_text(r["route_short_name"] or r["route_id"], 12),
                "color": "#" + (r["route_color"] if re.fullmatch(r"[0-9A-Fa-f]{6}", r["route_color"] or "") else "888888"),
            }

    trips = {}
    for t in rows(zf, "trips.txt"):
        if t["route_id"] in routes:
            trips[t["trip_id"]] = t

    stops = {s["stop_id"]: s for s in rows(zf, "stops.txt")}

    # stop_times for rail trips only
    trip_stops = defaultdict(list)
    used_stops = set()
    for st in rows(zf, "stop_times.txt"):
        if st["trip_id"] in trips:
            trip_stops[st["trip_id"]].append(st)
            used_stops.add(st["stop_id"])

    # Group platforms into stations
    station_of_stop = {}
    station_acc = {}
    for sid in used_stops:
        s = stops[sid]
        parent = s.get("parent_station") or sid
        station_of_stop[sid] = parent
        acc = station_acc.setdefault(
            parent,
            {"name": clean_station_name(s["stop_name"]), "lat": 0.0, "lon": 0.0, "n": 0},
        )
        acc["lat"] += float(s["stop_lat"])
        acc["lon"] += float(s["stop_lon"])
        acc["n"] += 1

    station_ids = sorted(station_acc, key=lambda p: station_acc[p]["name"])
    station_index = {pid: i for i, pid in enumerate(station_ids)}
    stations = [
        {
            "name": station_acc[pid]["name"],
            "lat": round(station_acc[pid]["lat"] / station_acc[pid]["n"], 5),
            "lon": round(station_acc[pid]["lon"] / station_acc[pid]["n"], 5),
        }
        for pid in station_ids
    ]

    # Services (calendar + exceptions), only those used by rail trips
    used_services = {t["service_id"] for t in trips.values()}
    services = {}
    for c in rows(zf, "calendar.txt"):
        if c["service_id"] in used_services:
            days = "".join(
                c[d]
                for d in (
                    "monday", "tuesday", "wednesday", "thursday",
                    "friday", "saturday", "sunday",
                )
            )
            services[c["service_id"]] = {
                "days": days,
                "start": c["start_date"],
                "end": c["end_date"],
                "except": {},
            }
    for cd in rows(zf, "calendar_dates.txt"):
        if cd["service_id"] in services:
            services[cd["service_id"]]["except"][cd["date"]] = int(cd["exception_type"])
    service_ids = sorted(services)
    service_index = {sid: i for i, sid in enumerate(service_ids)}

    route_ids = sorted(routes)
    route_index = {rid: i for i, rid in enumerate(route_ids)}

    out_trips = []
    for tid, t in trips.items():
        sts = sorted(trip_stops.get(tid, []), key=lambda x: int(x["stop_sequence"]))
        if len(sts) < 2:
            continue
        seq = []
        for st in sts:
            stop = stops[st["stop_id"]]
            seq.append(
                [
                    station_index[station_of_stop[st["stop_id"]]],
                    minutes(st["departure_time"]),
                    minutes(st["arrival_time"]),
                    clean_text(stop.get("platform_code"), 8),
                ]
            )
        headsign = re.sub(r"\s+\d+\s*$", "", (t.get("trip_headsign") or "").strip())
        out_trips.append(
            {
                "r": route_index[t["route_id"]],
                "s": service_index[t["service_id"]],
                "h": clean_text(headsign),
                "st": seq,
            }
        )
    out_trips.sort(key=lambda x: x["st"][0][1])

    payload = {
        "generated": feed.get("feed_start_date"),
        "feedStart": feed.get("feed_start_date"),
        "feedEnd": feed.get("feed_end_date"),
        "source": "Auckland Transport GTFS (scheduled timetable)",
        "stations": stations,
        "routes": [routes[rid] for rid in route_ids],
        "services": [services[sid] for sid in service_ids],
        "trips": out_trips,
    }
    OUT.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False))
    print(
        f"Wrote {OUT}: {len(stations)} stations, {len(out_trips)} trips, "
        f"feed {payload['feedStart']}..{payload['feedEnd']}, "
        f"{OUT.stat().st_size/1024:.0f} KB"
    )


if __name__ == "__main__":
    main()
