# Making a location realistic: instructions for Claude

How to take a COS location from a bare map to the realism level of December 2026: charted lanes and rules, a
credible own-ship voyage, credible traffic at 30 % of the real vessel count, the place's own weather, and a list of
scenarios that must not run. Follow the steps in order; each one uses the results of the one before.

The scripts are in [`location-enrichment/`](location-enrichment/). They are the ones used for the 50 locations done
on 2026-12-28, with fixed paths removed. The 20 North American locations added that day were done with this document. The generators they rely on are the skills in `.claude/skills/`: `mapgen`,
`shipgen`, `shiprepair`, `weathergen`. Those skills are not in git; if the folder is missing, stop and ask for it.

| Step | Result | Main files |
|---|---|---|
| 0 | Scope and baseline | |
| 1 | Map from open data | `config/map/<cc>/<loc>/{land,sea,sky}.s3db` |
| 2 | Average number of vessels | `docs/harbour-traffic.csv` |
| 3 | Traffic lanes and rules | `sea.s3db`, `location.yaml`, `rules.yaml`, `rule/`, `rules.tss.md` |
| 4 | Own-ship voyage | `trip/container.csv`, `vessel.s3db` |
| 5 | Other ships' routes | `trip/*.csv`, `vessel.s3db` |
| 6 | Dense traffic (`hdta`) | `trip/hdta.*.csv`, rows named `HD ...` |
| 7 | Weather | `config/weather/sites.yaml`, `config/weather/<cc>/<loc>/<type>/environment.s3db` |
| 8 | Disabled scenarios | `config/simulation/<cc>/<loc>/scenarios.yaml` |
| 9 | Checks | |

---

## Rules that always apply

1. **Frozen:** `sg/singapore` and `tk/turkeli`. Do not change their maps, routes, vessels, speeds or weather, nor
   shared files they use (`config/vehicle/ship/*`, the values in `config/weather/profiles.yaml`). `global/atlantic`
   (Imazu cases) and `po/gdansk-coverage` are left alone too. The scripts refuse all four.
2. **Local first.** Test on this machine. Idun only gets changes through git push and pull; never edit there.
3. **Do not commit or push** until the user asks.
4. **Short test runs only**, several at a time, without filling the machine.
5. **Do not invent.** Draw only lanes that exist and have published positions. Mark an estimate as an estimate, and
   write down the source of every number. If something was not found, say so in the file.
6. **Outside services:** use the generic client name `mapgen-build/1.0`; never send names, e-mail addresses or project
   details. When a service refuses (HTTP 429, robots), use another source, do not work around the limit.
   VesselFinder refuses automated fetches: use only the figures shown in web search results.
7. **Do not redo finished locations.** Step 5 in particular reads the *original* trips and must run once per location.

---

## Step 0. Scope and baseline

```bash
cd ~/projects/cos-data
git status --short | head                       # know what is already changed, and by whom
export PY=~/projects/cospy/.venv/bin/python PYTHONDONTWRITEBYTECODE=1
export ENRICH_WORK=~/scratch/enrich             # downloads and intermediate files, outside the repository
export T="vn/vungtau es/valencia"               # the locations to work on, always named one by one
E=docs/location-enrichment
```

List the locations, and for each what it has: map, own ship, lanes, `rules.tss.md`, weather, entry in `sites.yaml`.
Do only what is missing. Run the read-only review before changing anything and keep its output for comparison (it
needs the map):

```bash
$PY $E/check.py $T > $ENRICH_WORK/check.before.txt
```

To rehearse, copy `config`, `.claude` and `docs` to a scratch folder and set `COS_DATA` to it. Every script except
those in `run/` then works on the copy (for those, set `COS_ROOT`).

---

## Step 1. Map

Skip this step when `config/map/<cc>/<loc>/land.s3db` exists. Read `mapgen/SKILL.md` first; it is the authority on
formats. In short:

1. Write `.claude/skills/mapgen/sites/<cc>_<loc>.json`: name, country, ISO code, reference point (latitude and
   longitude, with its source), UTM zone (`crs`), `unit` (metres per map unit, usually 10 to 40), and the distances
   `west/east/south/north` in metres.
   - The frame must hold the main container terminal **and** open sea on the approach, or ships cannot come from sea.
   - Width and height must divide by `unit`.
   - River ports need `"inland_water": true`; ports with detached breakwaters need `"breakwaters": true`.
2. Fetch the open data into `config/.mapgen/<loc>/` with `fetch(site, folder)` in `mapgen/batch.py` (coastline and sea
   marks from OpenStreetMap, depths from GMRT, sea zones from Marine Regions). Importing `batch` needs the
   folder `build/asia_batch`; create it and remove it afterwards if it is empty.
3. Build, look at the result, then install:

```bash
$PY -W ignore .claude/skills/mapgen/build_site.py config/.mapgen/<loc> .claude/skills/mapgen/sites/<cc>_<loc>.json
mkdir -p config/map/<cc>/<loc>
cp -n config/.mapgen/<loc>/out/{land,sea,sky}.s3db config/map/<cc>/<loc>/
```

4. A new location also needs `config/simulation/<cc>/<loc>/` (`cos.ini`, `location.yaml`, `rules.yaml`, `risk.yaml`)
   and starter traffic. `mapgen/batch.py` makes these; the later steps expect that traffic to exist.

**Check the depths.** GMRT does not know dredged channels. At Surabaya, Port Klang and Tanjung Pelepas the map is far
shallower than reality, so grounding results there are not valid. Record such a case as a note in `scenarios.yaml`
(step 8) and tell the user. Do not deepen the map by guesswork.

---

## Step 2. Average number of vessels

One figure per location: the average number of vessels in the harbour at any moment. An approximate number is enough.
Add a row to `docs/harbour-traffic.csv`:

`location, average_vessels, basis, thirty_percent, cargo_calls_per_year, source, url`

Use the first of these that is available:

1. **AIS count** (`basis` = `AIS count`): "ships in port" from VesselFinder, as shown in search results. Take the mean
   when several dates are shown. Add neighbouring ports that lie inside the frame (Rotterdam + Waalhaven, Gdansk + Gdynia).
2. Vesseltracker's moored vessels, when it is the only full count.
3. **Estimate:** Maritime Optima's count times its usual undercount against VesselFinder. The factor is the median over
   the ports that have both (see the `source` column of existing rows for the value used).
4. **Estimate from passages** for straits and fjords: transits per day x hours inside the frame / 24, plus ferries and
   small craft. Yearly cargo calls come from IMF PortWatch.

Round to the nearest 5 (exact below 20). `thirty_percent` is 0.3 x the average, rounded; step 6 reads it.

---

## Step 3. Traffic lanes and rules

### 3.1 Find what is charted

```bash
$PY $E/frames.py                  # latitude and longitude frame of every map
$PY $E/tss_find.py $T             # charted lanes in each frame, beside what the map already has
```

Then search the web for the port's routeing measures: IMO Ships' Routeing, national maritime notices, harbour rules.
For Norway also ask Kystverket's service (layer 706).

Decide per location:

| Finding | Action |
|---|---|
| Lanes with published positions inside the frame | Draw them |
| Only part of the scheme is charted or inside the frame | Draw that part and say so in the note |
| A scheme exists but no coordinates were found | Do not draw it; say so in the note (Dalian, Shanghai) |
| The scheme lies outside the frame | Do not draw it; say where it is (Manila) |
| Nothing found | Note only |

### 3.2 Draw the lanes

Add the lanes to `.claude/skills/mapgen/sites/<cc>_<loc>.zones.json`. If the file exists, keep its entries.
`cn_qingdao.zones.json` is a good example.

```json
{"name": "Qingdao", "zones": [
  {"label": "Northbound.1", "type": 303000, "bearing": 13, "source": "...", "source_id": "osm:way/868184429",
   "lonlat": [[120.25, 35.991556], ...]}], "settings": []}
```

- A lane is the area between the separation line (or the side of the separation zone) and the outer boundary: one
  edge, then the other edge reversed.
- `bearing` is the compass direction of the traffic. Ships keep to starboard, so on a north-south scheme the
  northbound lane is on the east side. Check this for every scheme.
- `type` 303000 is a lane, 305000 a separation zone.
- A speed limit goes in `settings`: `{"match": "Canakkale.TSS.NortheastBound*", "set": {"speed_limit": "10"}, "source": "..."}`.

Fetch the regulated zones for the frame (query in `mapgen/SKILL.md` §4.2), then write the zones and the rules:

```bash
$PY .claude/skills/mapgen/add_zones.py <cc> <loc> $ENRICH_WORK/zones.<cc>_<loc>.json
$PY .claude/skills/mapgen/legata_site.py <cc> <loc>
```

`add_zones.py` updates `sea.s3db` and the lane headings in `location.yaml`. `legata_site.py` writes `rules.yaml`,
`rule/tss.legata`, `rule/zones.legata` and `rule/score.yaml`, **replacing them whole**: at `tk/istanbul` it would
delete rules written by hand.

`safe_heading` in `location.yaml` is the simulator's heading (0 = east, y grows south), not a compass bearing:
`safe_heading = (bearing - 90) mod 360`.

Maps from `mapgen/batch.py` may come with lanes whose heading was taken from the lane's *name* in steps of 45 degrees.
Compare each heading with the long side of the drawn lane; the western lanes of Los Angeles were 45 degrees off, so a ship
following them broke Rule 10. After a change in `location.yaml`, run `legata_site.py` again.

### 3.3 Write the note

Every location gets `config/simulation/<cc>/<loc>/rules.tss.md`: status, what exists, what is drawn and what is not and
why, Rule 10 table, sources. Copy the layout of `cn/qingdao` (drawn) or `cn/dalian` (not drawn).

### 3.4 Check

- The lane shapes are valid and do not overlap. Look at the picture from `plot.py`: arrows show each lane's flow.
- Every `.legata` file compiles (command in `mapgen/SKILL.md` §4.3).
- In a run (step 9), the log shows the rules loading, and a ship going the wrong way is recorded.

---

## Step 4. The own ship: True North

The own ship is the container ship **True North, imo 2389929**, 294 m long with 12.8 m draught. Do not confuse it with
the ferry TRUE NORTH (imo 7307691). It must have a trip at every location, at **10.8 m/s (21 kn)**, as at Singapore.

1. Add the location to `location-enrichment/sites.json`:
   `"vn/vungtau": ["t", <sea lat>, <sea lon>, <terminal lat>, <terminal lon>, "<terminal name>"]`.
   Use `"t"` for sea to terminal and back, `"x"` for a strait crossed from edge to edge and back. Take the terminal's
   position from OpenStreetMap or the port's site and check that it is the berth, not the harbour entrance. Where the port
   has several terminals, take one the mapped depth reaches. Where the scheme has lanes at the map edge, put the sea point
   **in the inbound lane**, not between the lanes.
2. Plan, test the turns, then write:

```bash
$PY $E/route.py $T                # writes only $ENRICH_WORK/routes.json
$PY $E/replay.py $T               # must print no AGROUND line
$PY $E/own_write.py $T            # trip/container.csv and the vessel row
```

The planner keeps to water of at least 1.1 x the draught and away from the shore, uses lanes in their direction,
avoids separation zones and restricted areas, returns on the other side of its own way in, and closes the loop. If the
deep route does not reach the port it tries 9.0 m draught.

Read each line of `route.py`:

| Value | Good | If not |
|---|---|---|
| `land` | 0.0 | Stop: wrong point or wrong map |
| `lane a/b` | `b` (against the traffic) is 0 or close to it | Check `safe_heading`; add a waypoint to `VIA` in `route.py` |
| `term_off` | below 3,500 m | Wrong terminal point, or the map is too shallow there |
| `sea_off` | below 4,000 m | Move the sea point to deep water at the edge |
| `km` | above 10 | The sea and terminal points are too close |
| `clr` | 100 or more | Narrow water: look at the plot |
| `draft` | 12.8 | 9.0 means a lightly loaded ship; mention it |

Always plot the routes with `$PY $E/plot.py $T` (planned route dashed) and **look at the pictures**. The hand corrections in `route.py` (`VIA`,
`AVOID`, `CAREFUL`, `CLR`, `EDGE_TURN`, `ONE_CHANNEL`) all came from looking. Good numbers are not enough: Los Angeles went round the
breakwater, Vancouver came back along the separation zone, Jacksonville took a back channel, and all had good numbers.
If the ship stops outside a harbour whose dredged channel is missing from the map, add the site to `DREDGED`.

10.8 m/s breaks the 10-knot limit in the Bosphorus and Çanakkale. That is intended; the reports show it.

---

## Step 5. Other ships' routes

```bash
$PY $E/check.py $T                # what is wrong: land, shallow, against lane, gap, same start, few points
$PY $E/reroute.py --from-sites $T # plans only; read the lines it prints. The best choice for a new location
$PY $E/reroute_apply.py $T        # writes
$PY $E/check.py $T
```

`reroute.py` replans every merchant ship: a closed trip from the sea end to the terminal and back, by the ship's own
draught, slightly different for each ship, with its own speeds kept (slow within 2 km of the berth).

- **Without `--from-sites`, run it once per location.** It then takes the sea and port ends from the present trip. Afterwards both ends are the same
  point and a second run gives wrong routes. To repeat, first restore the original `trip/` and `vessel.s3db`.
- **Check the sea end.** The old trips do not always start at sea: at Guangzhou and Kobe they started on the side
  away from the open sea. `check.py` prints `other sea end` when a merchant ship leaves the map far from where the own ship
  does. Look at the picture from `plot.py`. If that side is upriver, inland or inside a bay, plan with the location's own
  sea and terminal points instead, then do step 6 again, because the HD ships follow the same trips:
  `$PY $E/reroute.py --from-sites <cc/loc>`, then `reroute_apply.py`. This form can be repeated.
  If ships really pass there (coastal traffic, a second entrance, Colombo's transits), leave it.
- The ship's name fixes the variation, so the same input gives the same result.
- Keep Hormuz's and Gdansk's BERGE ODEL as it is; the script does.

**Small craft** (ferries, yachts, fishing boats, pilots) are not replanned. Correct only those `check.py` or the
validator reports. For a route between two points on the map:

```python
from route import one_                                          # run from the script folder, ENRICH_WORK set
r = one_('no/sture', 2.6, ((350, 300), (950, 450)), None, True)[1]   # site, smallest depth in m, start and end in map units
way = r['pts'][:r['turn'] + 1]                                  # one way, without the return
```

Fishing grounds belong outside lanes and separation zones. A pilot boat reported as `shallow` close to the shore is
acceptable if it stays off land, as the depth bands are coarse there.

---

## Step 6. Dense traffic: 30 % of the real count

`hdta` must put `thirty_percent` ships on the water, **including** those already there. Nothing is removed if there are
more. New ships carry `scenario=hdta` only, so `ldta` runs stay as they were.

```bash
$PY $E/hdta.py $T                 # plans only; prints ships now, target, and the split
$PY $E/hdta_apply.py $T           # rows named "HD ..."; replaces earlier HD rows
$PY $E/hdta_trips.py $T           # own trip file for every HD record
$PY $E/hdta_space.py $T           # finds spacing and headstart so that ships do not start close together
$PY $E/hdta_trips.py $T           # again: must report no start closer than about 200 m
$PY $E/count.py $T                # every line OK
```

How the missing ships are split: up to 60 % on trips (container 40 %, general cargo 25 %, bulk 20 %, tanker 15 %; no
more than one per 700 m of route), about 12 % harbour craft (at most 25), the rest at anchor. Anchored ships go first to
charted anchorages, by depth, clear of lanes and routes; in shallower water they get `draft=9` or `draft=5`.

Settings used: `count=N spacing=<s> headstart=<s>` for copies along a trip, `count=N zone=x,y,w,h` for ships in an area.

- `zone=` must hold **whole numbers**; decimals crash the harbour craft.
- Two records must not share a trip file; the validator refuses it.
- "Shallow anchored" in the output counts ships placed where the chart is too shallow. In dock ports such as Antwerp
  this is normal, because docks are not in the depth data.

---

## Step 7. Weather

Start from the place's climate, not from the old values. Nine types: `clearsky cloudy foggy lightrain heavyrain snow
wind highsea hurricane`. Read `weathergen/SKILL.md`, and use the scripts, not the older code listings printed in it.

Download once into `$ENRICH_WORK`:

```bash
cd $ENRICH_WORK
curl -s -A mapgen-build/1.0 -o ib.csv https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.since1980.list.v04r01.csv
curl -s -A mapgen-build/1.0 -o land10.json https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_land.geojson
cd ~/projects/cos-data
$PY $E/frames.py                  # again, if a map was added
$PY $E/power.py $T                # NASA POWER, daily, 2015-2024
$PY $E/stats.py $T                # climate figures, storms, distance to land in 16 directions
$PY $E/weather_model.py $T        # entries in config/weather/sites.yaml; other locations keep theirs
for s in $T; do for w in clearsky cloudy foggy lightrain heavyrain snow wind highsea hurricane; do echo ${s/\// } $w; done; done |
  xargs -P 8 -L1 $PY .claude/skills/weathergen/weathergen.py
$PY .claude/skills/weathergen/validate_weather.py --all
```

For a new country, extend `zone()` in `weather_model.py`. It is a label only.

**When the model says that `wind` does not occur, check it against a measuring station.** The data is an average over about
50 km and hides coastal gales: it gave none for Vancouver, Seattle and Charleston, where stations measure 23, 28 and 5 days a
year. Put the station's daily strongest wind (101 quantiles, 2015-2024) in `location-enrichment/stations.json`; the model then uses it.
Sources: NOAA NDBC yearly files (`https://www.ndbc.noaa.gov/data/historical/stdmet/`), Environment Canada hourly files.

What the model does (also in the header of `sites.yaml`):

| Value | Method |
|---|---|
| Wind, rain, temperature | Days in ten years of NASA POWER that fit the type; raised to over-water wind where the data cell is land |
| Wave height | Calculated from the wind and the distance to land (JONSWAP), at most 300 km. Not measured; no swell, no depth effect |
| Snow | Needs at least 0.5 days a year cold enough with precipitation |
| `wind` | Needs an hourly wind of 13.9 m/s (Beaufort 7) |
| `highsea` | Needs that wind and waves of 2.5 m |
| `hurricane` | Needs a storm of 64 kt within 150 km since 1980 (IBTrACS), or a documented hurricane-force winter storm on an open coast |

A type that does not occur is marked `viable: false` with a reason. Its file still exists, with an empty `weather`
table. Vectors are placed at 48 random points at sea from a fixed seed, so the same input gives the same file.

Compare the results with common sense and one independent source per climate: tropical places without snow, sheltered
harbours with low waves, monsoon and typhoon coasts with the strongest rain and wind.

Expected failures of `--all`: `global/atlantic` (older frame) and `po/gdansk-coverage` (no map). Anything else is new.

---

## Step 8. Disable what does not work

```bash
$PY $E/scenarios.py $T
```

This writes the types marked `viable: false` to `config/simulation/<cc>/<loc>/scenarios.yaml`. Notes and `site` or
`traffic` entries already there are kept. Add by hand what a test showed to be broken, always with the reason:

```yaml
disabled:
  site: 'the map is missing'
  weather:
    snow: 'too warm: no day cold enough for snow in 2015-2024, coldest 13 C'
  traffic:
    hdta: 'not finished'
notes:
  - 'Grounding results are not valid here: ...'
```

`coslaunch` stops with the reason, `-list` shows it and sweeps leave it out. This needs the December 2026 change in
cospy (`Catalogue.py`, `ScenarioGenerator.py`, `coslaunch.py`). Check that it works:

```bash
PYTHONPATH=~/projects/cospy/src $PY ~/projects/cospy/apps/coslaunch/coslaunch.py \
  -config=config/simulation/ae/jebelali/cos.ini -environment=WEATHER=snow      # must stop with the reason
```

---

## Step 9. Checks

**Data** (seconds):

```bash
for s in $T; do echo ${s/\// }; done | xargs -P 8 -L1 $PY .claude/skills/mapgen/validate_location.py
$PY $E/check.py $T; $PY $E/count.py $T
```

**Runs** (`make_runs.sh <folder> <simulated seconds> <wall seconds>`, then `go.sh <runs at the same time>`):

```bash
O=$ENRICH_WORK/runs; H=""; L=""; for s in $T; do H="$H $s:ldta,fleet,hdta"; L="$L $s:ldta"; done
SPECS="$H" OWN_ONLY=1 $E/run/make_runs.sh $O/dense 300 420
SPECS="$H" OWN_ONLY=1 $E/run/make_runs.sh $O/weather 120 200;  $PY $E/run/set_weather.py $O/weather
bash $E/run/go.sh 7 < $O/dense/runs.tsv > $O/dense/summary.txt &
bash $E/run/go.sh 3 < $O/weather/runs.tsv > $O/weather/summary.txt; wait
grep -v rc=0 $O/*/summary.txt;  $PY $E/run_report.py $O/dense
```

**Own ship, 25 minutes** (looks for contact with the bottom):

```bash
SPECS="$L" OWN_ONLY=1 $E/run/make_runs.sh $O/own 1500 260
bash $E/run/go.sh 3 < $O/own/runs.tsv;  $PY $E/run_report.py $O/own
```

**Movement of every ship:**

```bash
PAUSE=0.01 SPECS="$H" OWN_ONLY=1 $E/run/make_runs.sh $O/moves 300 100
cut -f1,2 $O/moves/runs.tsv | sed 's|/ldta.*||' | tr '\t' ' ' |
  PYTHONPATH=~/projects/cospy/src xargs -P 8 -L1 bash -c 'timeout -k 5 110 $PY '$E'/moves.py $0 $1 > $0/m.log 2>&1'
$PY $E/moves_report.py $O/moves   # only the total line, with every site named, means all is well
```

Do not run two groups with the same ports at the same time: ports follow the case number. `set_weather.py` moves its
group to other ports. If a run fails, repeat it on the last commit before blaming the change.

**Frozen locations untouched:**

```bash
git status --short config/{map,simulation,weather}/sg config/{map,simulation,weather}/tk/turkeli config/vehicle config/weather/profiles.yaml
```

### Done means

- [ ] `validate_location.py` says `OK`; `validate_weather.py` passes for the location
- [ ] The own ship sails a closed trip at 10.8 m/s; `replay.py` finds no turn on land
- [ ] Every `other sea end` that `check.py` prints has been looked at and is corrected or explained
- [ ] No ship crosses land, sails against a lane, or shares a start; anchored ships stay put, the others move
- [ ] `hdta` equals `thirty_percent`, or more if there were more already
- [ ] Lanes drawn have a source; `rules.tss.md` exists; the rules load in a run
- [ ] Dense and weather runs end with `rc=0`
- [ ] Weather that does not occur is disabled with a reason
- [ ] Frozen locations are unchanged

Report the result first, then what was checked, then what is left. Name every location that did not pass.

---

## Problems met before

| Problem | Cause | Do this |
|---|---|---|
| A ship jumps when its trip repeats | Last point is not the first | Close every `loop=true` trip |
| Harbour craft crash at start | Decimals in `zone=` | Whole numbers |
| Ships start on top of each other | Same trip file and start time | `hdta_trips.py`, then `hdta_space.py` |
| Anchored ships aground or stuck | Too shallow, or a closed pocket of water | Place by depth and on the main water (`hdta.py` does) |
| Own ship ends at the harbour entrance | Wrong terminal point (Colombo) | Use the berth |
| Own ship touches bottom in a turn | Route planned on coarse cells in narrow water | Add the site to `CAREFUL` in `route.py` and replan |
| Speed wrong by 10 to 40 times | m/s written into a trip | Divide by `map.unit.metres.x` |
| Weather service answers 429 | Daily limit | Change source (NASA POWER instead of Open-Meteo) |
| Weather file no longer valid | Map scale, frame or land changed | Regenerate all nine types |
| Ships ignore the charted channel | Their old trip left the map on another side | `reroute.py --from-sites`, then step 6 |
| Lane rules never fire | No `safe_heading`, or a zone without a key | Run `add_zones.py` and `legata_site.py` again |

## Known limits, December 2026

- **Sea end of the merchant ships.** `check.py` flags 20 of the 50 locations; these are not corrected yet. Wrong for
  certain at Guangzhou and Kobe. To be looked at: Jebel Ali, Dalian, Qingdao, Shenzhen, Tianjin, Hamburg, Jakarta,
  Surabaya, Tokyo, Yokohama, Busan, Ulsan, Colombo, Port Klang, Tanjung Pelepas, Manila, Kaohsiung, Haiphong.
- Grounding is not valid at Surabaya, Port Klang, Tanjung Pelepas, Montreal, Jacksonville, Kingston, San Juan and Colon.
- `wind` is off at Oslo, Jakarta, Surabaya, Port Klang, Tanjung Pelepas, Laem Chabang and Vung Tau on the 50 km data alone;
  not compared with a station.
- The North American locations have no `rules.tss.md` yet; Vancouver, Los Angeles and Seattle have lanes and rules.
- Vancouver, Houston and Oakland show only a part of their port area; their vessel count is an estimate for that part.
- In 25 minutes the own ship touches bottom 4 times at Antwerp and once at Copenhagen.
- Istanbul and Sture end with `rc=1` for older reasons (scorecard loading, missing inspectors).
- Real lanes at Dalian and Shanghai are not drawn; at Çanakkale and Kaohsiung only a part is.
- 317 speeds were over the check in `shiprepair/speedcap.py` before this work and were left.
- Waves are calculated. How often fog occurs, currents, visibility and humidity were not checked against data.
- The wind data has a grid of about 50 km, so local wind in fjords and straits is approximate.

## Sources

[NASA POWER](https://power.larc.nasa.gov/) ·
[IBTrACS](https://www.ncei.noaa.gov/products/international-best-track-archive) ·
[Natural Earth](https://github.com/nvkelso/natural-earth-vector) ·
[OpenStreetMap](https://www.openstreetmap.org/) ·
[GMRT](https://www.gmrt.org/) ·
[Marine Regions](https://www.marineregions.org/) ·
[IMO Ships' Routeing](https://www.imo.org/en/ourwork/safety/pages/shipsrouteing.aspx) ·
[IMF PortWatch](https://portwatch.imf.org).
Sources for a single location are in its `rules.tss.md` and in `docs/harbour-traffic.csv`.
