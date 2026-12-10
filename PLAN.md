# Outbreak at Emory: build plan (v3)

The goal is to turn the toy campus simulator into one that runs on **Emory's real Atlanta campus layout**. Students live in their real first-year dorms, walk the real footpaths, go to class in real buildings and party on Eagle Row. A real spring semester calendar drives the run, and campus changes its behavior as cases rise.

It's an unofficial student project, not affiliated with Emory University. It uses no Emory logos and no official colors.

---

## 1. Map data (already downloaded)

- **Raw data:** `data/osm/campus_raw.json`. This is an OpenStreetMap Overpass export (`out body geom`), so ways have `nodes` ids and `geometry`, and relations have member geometry. Bbox: lat 33.7875–33.7985, lon −84.3300 to −84.3170.
- **License:** ODbL. The page must credit "Map data © OpenStreetMap contributors" and link to https://www.openstreetmap.org/copyright.
- **Generator:** `outbreak-sim/tools/build_campus.py`. From the project folder, run it with `python -I outbreak-sim/tools/build_campus.py data/osm/campus_raw.json outbreak-sim/campus.json`. Use only the standard library.
- **Map window:** lat 33.7880–33.7962, lon −84.3292 to −84.3195. That's about 900 m × 940 m, north up.
- **Projection:** local equirectangular, in meters.
  - x = (lon − lonMin) · cos(33.792°) · 111320
  - y = (latMax − lat) · 110540
  - Round coordinates to 0.5 m.

### What campus.json holds

Keep the file under about 250 KB.

- **`size`:** `[W, H]` in meters.
- **`buildings`:** one entry per footprint in the window.
  - Fields: `{id, n (display name or null), k (kind), p (outer ring, Douglas–Peucker 1 m), a (area m²)}`.
  - Multipolygon relations count too. Dobbs Hall is one.
  - Unnamed buildings stay in, with kind `other`, so the map looks full.
- **`green`:** `{k: grass|park|pitch|wood|water|garden, n, p}`. This covers landuse=grass, leisure=park/pitch/garden/stadium/track, and natural=wood/water.
- **`roads`:** car roads as polylines for drawing only: `{k: major|minor, p}`.
- **`graph`:** the walking network.
  - Nodes: `[[x,y],…]`. Edges: `[[a,b,lengthMeters],…]`.
  - **Which ways count:** highway = footway, pedestrian, path, steps, cycleway, living_street, service, residential, tertiary, tertiary_link, secondary, secondary_link, unclassified. Roads are included because people walk the sidewalks. Weight car roads ×1.3 so routes prefer paths.
  - **Merging:** join ways on shared OSM node ids. Clip to the window plus a 60 m margin. Keep only the largest connected component.
  - **Thinning:** drop degree-2 nodes that sit nearly in line (Douglas–Peucker about 2 m along chains). Keep junctions.
- **`venues`:** the places students go.
  - Fields: `{id, n, kind, b (building id or null), node (nearest graph node), c [x,y] centroid, area, cap}`.
  - Connect each venue to the graph node nearest its polygon edge.
- **`edges`:** map-edge markers for off-map places.
  - **North:** "CDC headquarters ↑". It sits on Clifton Rd about 400 m north.
  - **Northeast:** "Clairmont Campus & isolation housing ↗".
  - **Southwest:** "Emory Village ↙".

### Venue table (match on OSM `name`)

**First-year dorms, kind `dorm`:**
- Alabama Hall, Dobbs Hall, Ignatius Few Hall ("Few"), Lettie Pate Whitehead Evans Hall ("Evans")
- Turman Hall, Hamilton Holmes Hall, Raoul Hall, Eagle Hall, Harris Hall
- Hopkins Hall, Smith Hall, Thomas Hall

Source for the dorm list: Emory first-year housing and orientation pages. They name Few, Evans, Turman, Hamilton Holmes, Raoul, Alabama, Dobbs, Eagle, Harris and the Hopkins/Smith/Thomas complex.

**Class buildings, kind `class`:**
- Goodrich C. White Hall (the big lecture hall), Callaway Memorial Center, Tarbutton Hall, Bowden Hall, Modern Languages
- Michael C. Carlos Hall, Convocation Hall, Anthropology, Emerson Hall, Mathematics and Science Center
- Atwood Chemistry Center, Psychology and Interdisciplinary Sciences, Goizueta Business School Building, Candler Library, Rich Building

**Libraries, kind `library`:** Robert W. Woodruff Library (main) and Pitts Theology Library (small).

**Dining, kind `dining`:**
- Emory Student Center, which holds the main dining hall.
- Cox Hall, the food court.

**Gym, kind `gym`:** Woodruff Physical Education Center ("WoodPEC").

**Greek life, kind `greek`:** every building on Eagle Row with a Greek-letter name (ΣΧ, ΣAM, ΔΤΔ, ΑΤΩ, ΚA, ΧΦ, ΒΘΠ, ΑΕΠ, ΚΣ, ΣΑΕ), plus the Sorority Complex.

**Outdoor spots, kind `outdoor`:**
- **Asbury Circle:** use the road "Asbury Circle" next to the Student Center and Dobbs. Wonderful Wednesday happens here.
- **McDonough Field:** Dooley's Week concert.
- **The Quadrangle:** the green.
- **James Wagner Quadrangle:** the first-year quad lawn.

**Health, kind `health`:** Emory University Hospital and the School of Medicine. These are labels only. Students don't visit.

**Everything else:** kind `other`. Parking decks become `parking` and are drawn darker.

---

## 2. Simulation model

### Time and people
- **One tick is one minute.** 1440 ticks make a day.
- **Walking is drawn slowly on purpose,** at about 12 m per tick, so walks are visible. Say this in the "how it works" note.
- **Speeds:** 1×, 4×, 16× and 64× ticks per frame.
- **Population:** 600 first-years, spread over the 12 dorms by footprint area, with at least 20 per dorm.
- **Roommates:** each student has a roommate in the same dorm, in pairs.
- **Halls:** each dorm splits into halls of about 20 students. A hall is a group, not a place.
- **Classes:** each student takes 4 courses.
  - Each course section is a venue room in a class building, chosen by area weighting.
  - Meeting patterns are MWF 50-minute slots (9, 10, 11, 13, 14, 15) or TTh 75-minute slots (8:30, 10, 11:30, 13, 14:30, 16).
  - Most sections hold about 25 students. A few intro lectures in White Hall hold 120 or more.

### Daily routine
Agents work from a schedule, as a state machine. Each activity has a venue and an end time. When it ends, the agent picks the next activity, routes there on the graph and walks.

- **Routing:** run Dijkstra from each venue node once at load and keep a parent table toward that venue (Int32Array). An agent at node u steps along `parent[u]` until it arrives.
- **Weekdays:**
  - Wake between 7 and 9. About half go to breakfast at dining.
  - Classes run per timetable. Everyone walks at once at class change, so paths get crowded, especially on Asbury Circle.
  - Lunch is 11:30–13:30, at the Student Center or Cox Hall.
  - Afternoons are library, gym, the quad (outdoors, when it's dry) or back to the dorm.
  - Dinner is 17:30–19:30.
  - Evenings are library, the dorm hall common room, or the gym.
  - Sleep is in the dorm room with the roommate.
- **Weekends:** no classes, a brunch peak and afternoon library.
- **Party nights:** Thursday (smaller), Friday and Saturday, 22:00–02:00, on Eagle Row. The party slider sets attendance.
- **Indoor drawing:** agents inside a building are drawn at stable random points inside its footprint. Precompute sample points per building. Agents walking are drawn on the path.

### Disease
- **Stages:** Susceptible → Exposed → Infectious → Recovered.
  - **Exposed:** 1.5–3 days, not contagious.
  - **Infectious:** 35% are asymptomatic. They are contagious at ×0.6 for about 5 days and never feel sick.
  - **Symptomatic:** the other 65% are pre-symptomatic and contagious for 1–2 days. Then they feel sick, which shows on the map, for "days contagious" (slider, default 5). Then they recover.
  - **Recovered:** immune for the rest of the semester.
- **Who isolates:** symptomatic students isolate with probability "stay home when sick". Calendar and behavior effects adjust that probability.
  - **Isolation housing:** if beds are free, the student walks off the map toward Clairmont (the NE edge marker) and has no contacts until recovered.
  - **When housing is full:** the student stays in their own dorm room. Their only contact is the roommate, but that contact is high.
- **Testing:** "campus testing per week" sets a share of students tested at random each day (weekly % ÷ 7).
  - Tests catch about 85% of infectious students, including asymptomatic ones.
  - Positives isolate with 90% compliance.
- **Reported cases:** students who are symptomatic and isolating, plus test positives. This is the "campus dashboard" number. It lags the true number, and the page shows both.
- **Vaccinated:** susceptibility ×0.3, infectiousness ×0.7.
- **Masks:** the wearer's infectiousness ×0.5 and susceptibility ×0.7.
  - At dining while eating, masks only work at a third of that.
  - Masks are off in dorm rooms and at parties.
- **Hand washing:** cuts all transmission by up to 25%.

### Transmission
Each tick, per venue, uses a setting constant κ:
- dorm room (roommates), dorm hall, class, dining, library, gym, party, outdoor event, walking.
- Rough order: party > dorm room > gym > dining > class > dorm hall > library > outdoor event > walking.

The formula, for each susceptible student in the venue:
- I = Σ infectiousness of infectious occupants.
- p = 1 − exp(−β · κ · I · m / max(n, n0)), where n is the occupant count and m is the student's own susceptibility factor.

This is frequency-dependent mixing in a room. Big halls (dining, library, outdoor) also get a crowding term: × (1 + max(0, n/cap − 0.5)). A packed dining hall at noon is worse than a half-empty one.

**Walking contacts:** a spatial hash over walkers, within a 3 m radius, with a small κ.

**Tally:** count every infection by setting. This feeds the "Where it spread" chart.

### Calibration targets
These are averages of 5 seeds, starting "After spring break" unless noted. β is set by "how contagious".

| Scenario | Target |
|---|---|
| Normal semester | Peak true infectious 12–25%. Ever infected 40–65%. Campus reactions visibly kick in. |
| Nobody cares | Ever infected 70–90%. |
| Germaphobe campus | Fizzles (under 10% ever) in at least 3 of 5 seeds. |
| Rush chaos, starting Rush week | Peak within about 2 weeks. Parties are the top source. |
| Starting in finals | Library is a top-2 source. |

---

## 3. Spring semester calendar

Day 0 is Monday of week 1. There are 16 weeks, days 0–111. Day 112 means the semester is over and the sim stops.

| Days | Event | Effect |
|---|---|---|
| 0–6 | Syllabus week | Half of classes meet. Parties ×1.6. The library is empty. |
| 7–20 | Rush (Greek recruitment) | Eagle Row events every evening, 19–22. Parties ×1.3. |
| 35–48 | Midterms | Library ×1.6. Parties ×0.7. |
| 56–62 | Spring break | 75% leave through map edges on Friday evening (day 53) and return Sunday (day 62). Each returner has an import chance of being Exposed (base 3%, scaled by "how contagious"). Campus is nearly empty. |
| 63–83 | Pollen season | Atlanta's yellow pollen. Isolation compliance × (1 − "It's just allergies" slider × 0.6), because people think they have allergies. A faint yellow haze sits over the map. |
| 84–90 | Dooley's Week | Afternoon events on McDonough Field and Asbury Circle. Friday concert on McDonough Field, 19–23. Parties ×1.8. Random "Dooley dismissed your class" events cancel some afternoon classes, and everyone goes to the field. |
| 91–97 | Last week of classes | Normal. |
| 98–111 | Finals, 2 weeks, then over | No regular classes. 1–2 exams per student per week in class buildings. Library ×2.5 and open until 2 am. Parties ×0.2. |

**Every Wednesday, 11:00–14:00:** Wonderful Wednesday on Asbury Circle. It's an outdoor crowd, and the free food slider raises attendance.

**Weather:** each day is seeded from Atlanta spring weather, with about 30% rainy days.
- Rain cancels outdoor events.
- People stay in more, and indoor crowding rises.
- Show the weather in the clock line.

**When patient zero arrives** is a row of chips. The run starts that day at 8 am with 3 Exposed students.

| Chip | Day |
|---|---|
| Syllabus week | 0 |
| Rush | 7 |
| Midterms | 35 |
| After spring break (default) | 63 |
| Dooley's Week | 84 |
| Finals | 98 |

---

## 4. Campus reacts (behavior feedback)

Each day at midnight, compute the reported share of students sick (from the dashboard, not the truth).

- **Masks go up.** When reported ≥ the "masks go up at" threshold:
  - Mask wearing moves toward max(base, 0.8·care) at 35% of the gap per day.
  - Below half the threshold, it drifts back to base.
- **Care and fatigue.** Care is 1 − fatigue·(days since panic began)/30, with a floor of 0.2. People stop caring over time. The "pandemic fatigue" slider sets how fast.
- **Classes go online.** When reported ≥ the "classes go online at" threshold:
  - All classes are remote for at least 7 days.
  - Students stay in the dorm or library instead.
  - Classes come back once reported falls below half the threshold.
- **Takeout only.** When reported ≥ 2× the mask threshold, dining stays are cut in half.
- **Parties shrink with fear.** Attendance × (1 − 0.7·care·min(1, reported/0.10)), except during Rush, when it's × 0.5 of that cut.
- **Isolation compliance** rises by 0.2·care while the panic is on.

**Status chips** above the map light up when each one is active:
- Masks up (with the %)
- Classes on Zoom
- Takeout only
- Isolation housing n/N
- Pollen season
- Raining
- the current event (Wonderful Wednesday, Dooley's Week, Finals…)

---

## 5. Controls

Every control changes the run live. Scenario buttons and the start chips restart it.

**The science**
- How contagious
- Vaccinated %
- Masks at the start %
- Stay home when sick %
- Campus testing per week %
- Isolation housing beds (0–80)

**How campus reacts**
- Masks go up at (1–20% reported, with "never" at the top)
- Classes go online at (5–40%, with "never")
- Pandemic fatigue

**The chaos**
- Frat party intensity
- Free food pull
- Actually washes hands
- It's just allergies (pollen denial)

Keep the funny hint lines from v2 and write new ones for the new sliders.

**Scenarios**

| Scenario | Settings |
|---|---|
| Normal semester | the defaults |
| Nobody cares | Masks 0, thresholds "never", fatigue 100, testing 0 |
| Germaphobe campus | Masks 90, vaccinated 80, testing 50, housing 80, low thresholds |
| Rush chaos | Party 100, masks 0, start chip Rush |

**Playback:** Pause/Play, Restart, and the speeds 1×, 4×, 16× and 64×.

---

## 6. Page design

Keep v2's look:
- **Type:** Instrument Sans.
- **Colors:** white page, lawn green, marble stone, terracotta roofs, magenta for sick, teal for recovered, navy ink.
- **Avoid:** tiles, colored header bands, and tracked capitals.

**Layout on a laptop:**
- **Top:** the title "Outbreak at Emory", one line of intro, and the live figures:
  - sick now (true)
  - campus dashboard (reported)
  - week and day, with time and weather
  - peak
  - caught it at all
- **Status chips** sit under the top.
- **Main grid:**
  - Left (about 1.5fr): the map, with a news line, playback controls and a key under it.
  - Right: start chips, scenarios, then the three slider groups. The columns should end at about the same depth.
- **Full-width band:** the semester chart (about 2fr) beside "Where it spread" (about 1fr).
- **Last:** the campus news log, a short "How the model works" paragraph, the OSM credit and the unofficial disclaimer.

**The map:**
- **Order of layers:** lawn ground, green polygons (wood darker), car roads in pale grey, footpaths in stone, then building footprints with a 2–3 px drop shadow toward the northeast.
- **Building colors:** dorms terracotta, Greek houses dusty rose, the library and class buildings marble, dining a warmer stone, parking darker grey, other buildings plain stone.
- **Trees:** seeded procedural trees on open land away from buildings and roads.
- **Night:** darken the map between 20:00 and 06:00.
- **Party glow:** a magenta pulse on Eagle Row during parties.
- **Infection flashes:** a small ring at the spot where each infection happens, fading over about 1 s.
- **Labels:** priority labels with halos, at least 13 px. Show fewer labels when the map is under 600 px wide.
  - Woodruff Library, Student Center, Cox Hall, WoodPEC, McDonough Field, Eagle Row, The Quad, Asbury Circle, Emory Hospital, Goizueta, Math & Science
  - the dorm names
- **Edge markers** as listed in section 1.
- **Tooltip:** hover or tap a building to see its name, the number inside, the number sick inside, and the infections that happened there.

**Semester chart:**
- x axis is days 0–112, with week ticks.
- Event bands sit behind the data: syllabus, rush, midterms, spring break, pollen, Dooley's, finals.
- Stacked true infectious and recovered.
- A reported-cases line, so the dashboard lag is visible.
- A playhead at the current day.
- The last run's infectious curve, dashed.
- The heading states the finding live.

**Where it spread:** horizontal HTML bars per setting, with counts and %.

**On a phone:** title, figures, map (not sticky), a slim sticky bar showing sick % and the day while you scroll the sliders, then controls, then charts.

---

## 7. Engineering
- **Files:**
  - `outbreak-sim/index.html` (CSS and JS inline)
  - `outbreak-sim/campus.json`, fetched by relative path
  - `outbreak-sim/tools/build_campus.py`
  - `.claude/launch.json` with a static server: `python -m http.server 8765 --directory outbreak-sim`
- **Load failure:** if `campus.json` fails to load, show a plain error in the map box.
- **Test hook:** `window.campusSim.runHeadless({preset, start, seed, days})` returns `{peak, peakDay, ever, bySetting, reactions}`. Leave it in.
- **Script safety:** wrap the script in `{}`. Use resize observers for the canvas and the SVG. Read canvas colors from CSS variables through a hidden probe.
- **Speed:** a run must stay smooth at 64×. 600 agents with per-venue mixing is cheap. Use the spatial hash only for walkers.
- **Backup:** copy the v2 page to `archive/index-v2.html` before replacing it.
