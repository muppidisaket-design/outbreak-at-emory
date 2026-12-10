# Outbreak at Emory

An interactive epidemic simulator on a top-down map of Emory University's Atlanta campus.

Live: https://muppidisaket-design.github.io/outbreak-at-emory/

## What it simulates

- 600 simulated first-years living in the 12 real first-year dorms, each with a roommate and 4 classes
- Walking routes along the actual footpaths to class buildings, Woodruff Library, the Student Center, Cox Hall, WoodPEC, and Eagle Row parties (Thursday through Saturday nights)
- A full spring calendar: syllabus week, Rush, midterms, spring break (some students return infected), Atlanta pollen season, Dooley's Week, and two weeks of finals
- Events such as Wonderful Wednesday on Asbury Circle, with rain pushing people indoors
- Campus reactions: masks once reported cases pass a threshold, Zoom classes, takeout-only dining, smaller parties, and then pandemic fatigue

## How the model works

- Agents follow daily schedules and route along a footpath graph built from OpenStreetMap data.
- Infection risk is computed per place and per minute. It depends on nearby infectious people, crowding, masks, and vaccination.
- Disease stages: exposed, then infectious (some people never show symptoms), then recovered.
- Campus testing and limited isolation housing feed the reported dashboard. When isolation housing fills, sick students stay with their roommate.
- The page shows the true number of sick students next to a "campus dashboard" that counts only reported cases.

## Findings from test runs

These come from a toy model, not a forecast.

- **Rush week scenario (one seeded run):** 38% of students were actually sick at the peak (about day 26). The dashboard peaked at 15% and read 14% at the moment of the true peak. 75% of students caught it overall. Parties caused 43% of infections and dorm rooms about 32%. Masks went up on day 22; classes went online and dining went takeout on day 24.
- **Germaphobe campus** (masks, vaccines, testing): fizzled out every time, at about 1% (median of 5 runs).
- **Nobody cares:** about 79% infected (median of 5 runs).

## Run it locally

```
python -m http.server 8000
```

Then open http://localhost:8000. Opening `index.html` directly won't load `campus.json`.

## Rebuild the map data

```
python tools/build_campus.py campus_raw.json campus.json
```

`campus_raw.json` is an OpenStreetMap Overpass export (`out body geom`) of buildings, highways, leisure, landuse, natural and amenity features in the bounding box `33.7875,-84.3300,33.7985,-84.3170`.

## Files

- `index.html`: the whole app
- `campus.json`: processed map data
- `tools/build_campus.py`: map build script
- `PLAN.md`: the full design plan

## How it was built

Planned with Claude Opus, coded by Claude Sonnet, then reviewed and tested in the browser.

## Credits

Map data © OpenStreetMap contributors, available under the Open Database License (ODbL). See https://www.openstreetmap.org/copyright.

This is an unofficial student project, not affiliated with or endorsed by Emory University. It is a toy model, not a forecast or public health guidance.
