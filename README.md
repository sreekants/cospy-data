# cospy-data

Simulation assets (maps, weather, vessel traffic, regulations and scenarios) for maritime ports worldwide.

[cospy](https://github.com/sreekants/cospy) is the Co-Simulation Operating System (COS). It is a Python engine that runs large numbers of scenario simulations to test autonomous vessels. This repository holds the engine's data, so it contains no code.

## Quick start

Clone both repositories side by side:

```bash
git clone git@github.com:sreekants/cospy.git
git clone git@github.com:sreekants/cospy-data.git
cd cospy && poetry install
poetry run ../cospy-data/sim.sh trondheim
```

Any folder under `config/simulation/<country>/` is a valid location.

To run a location with a different traffic model or weather than its
`cos.ini` sets, add `traffic=` and/or `weather=` (both optional, in any order):

```bash
poetry run ../cospy-data/sim.sh trondheim traffic=ldta weather=clearsky
```

`sim.sh` prints a warning naming the overrides and passes them to
`coslaunch.py` as `-environment "TRAFFIC=ldta:WEATHER=clearsky"`, which
replaces `TRAFFIC` and `WEATHER` from `cos.ini` (and so the `SCENARIO` built
from them). See `cospy/docs/tools/coslaunch.md`.

Full documentation: [docs/overview.md](docs/overview.md).

## Coverage

A scenario is one location with one weather type and one traffic level.

| | Count |
|---|---|
| Maps | 74 |
| Locations with a map, traffic and weather | 26 |
| Weather types per location | 9 |
| 25 locations × 9 weather × 4 traffic levels (`hdta`, `mdta`, `ldta`, `rdta`) | 900 |
| `global/atlantic` × 9 weather × 7 traffic levels | 63 |
| **Runnable scenarios** | **963** |

Counted on 28 December 2026. "Runnable" means the required files exist and vessels are enabled for the traffic level; not every scenario has been run. Another 47 locations have traffic but no weather yet, and `se/stockholm` has a map only.

## Gallery

<table>
<tr>
<td align="center"><a href="docs/images/sg-singapore.png" target="_blank"><img src="docs/images/sg-singapore.png" width="400" alt="Singapore"></a><br><b>Singapore</b> · <code>sg/singapore</code></td>
<td align="center"><a href="docs/images/dk-copenhagen.png" target="_blank"><img src="docs/images/dk-copenhagen.png" width="400" alt="Copenhagen"></a><br><b>Copenhagen</b> · <code>dk/copenhagen</code></td>
</tr>
<tr>
<td align="center" width="50%"><a href="docs/images/po-gdansk.png" target="_blank"><img src="docs/images/po-gdansk.png" width="400" alt="Gdansk"></a><br><b>Gdansk</b> · <code>po/gdansk</code></td>
<td align="center" width="50%"><a href="docs/images/om-hormuz.png" target="_blank"><img src="docs/images/om-hormuz.png" width="400" alt="Hormuz"></a><br><b>Hormuz</b> · <code>om/hormuz</code></td>
</tr>
<tr>
<td align="center" width="50%"><a href="docs/images/de-bremen.png" target="_blank"><img src="docs/images/de-bremen.png" width="400" alt="Bremen"></a><br><b>Bremen</b> · <code>de/bremen</code></td>
<td align="center" width="50%"><a href="docs/images/no-trondheim.png" target="_blank"><img src="docs/images/no-trondheim.png" width="400" alt="Trondheim"></a><br><b>Trondheim</b> · <code>no/trondheim</code></td>
</tr>
</table>

All locations: [docs/gallery.md](docs/gallery.md).
