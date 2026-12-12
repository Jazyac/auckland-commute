# Auckland Commute

A minimal, modern commute app for Auckland trains: pick any **from** and **to**
station from the dropdowns and see the next trains, journey time, platform,
and the weather at both ends.

**Live site:** https://jazynaukar.github.io/auckland-commute/

## Features

- Dropdowns for every Auckland train station (plus Te Huia stops), swap button,
  and your last route is remembered on your device only — no account, no
  tracking, nothing uploaded
- Next trains from now, or jump to your own morning/evening departure
  times (set them in the app; they are stored only on your device)
- Direct trains, with one-change options when there's no direct service
- Live weather at both stations (temperature, feels-like, wind and gusts,
  UV peak, air quality, hourly rain chance) with an umbrella hint — via
  [Open-Meteo](https://open-meteo.com/), no API key needed
- Fare estimate from AT's published zone fares, with return/weekly-cap and
  cash-vs-HOP comparisons
- Event mode: pick a venue (Eden Park, Mt Smart, airport…) and an arrive-by
  time to see the latest safe trains
- Shareable route links (`?from=…&to=…`) with a QR code — no account, no
  tracking; personal settings stay on each user's device
- Installable to your phone home screen (PWA), works offline for the timetable

## Data

Train times are **scheduled** times from Auckland Transport's public GTFS feed
(https://gtfs.at.govt.nz/gtfs.zip, Creative Commons licensed), trimmed down to
rail services in `data.json` by `tools/update_data.py`. A GitHub Action refreshes
it weekly. For live delays/cancellations, check the AT app or journey planner —
real-time data needs a registered AT API key, which must not be embedded in a
public web page; it needs a small proxy backend to keep the key secret.

## Run locally

```bash
python3 -m http.server 8000
# open http://localhost:8000
```

## Refresh the timetable manually

```bash
python3 tools/update_data.py
```
