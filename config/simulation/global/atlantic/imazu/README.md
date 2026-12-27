# Imazu problems at `global/atlantic`

The 22 Imazu (1987) encounter cases, set in open sea: one own ship and one to three target ships,
COLREG only (`global/atlantic` has no local rules). Each case has its own folder of trips, one trip per
vessel, and its own traffic tag, so exactly one case is active at a time.

```bash
./sim.sh atlantic traffic=imazu05          # case 5 only; any WEATHER may be added
```

## Source and convention

Geometry: Waltz & Okhrin (2022), *Spatial-temporal recurrent reinforcement learning for autonomous
ships*, arXiv 2211.01004, Appendix D, Table D.1, which builds on Sawada et al. (2021) and Zhai et
al. (2022). The original is H. Imazu, *Research on collision avoidance manoeuvre*, PhD thesis, 1987.

- Every ship heads straight for one collision point C and, holding course and speed, reaches it at
  the same moment as own ship. Own ship starts 6.009 nm south of C on course 000.
- A target's position is given relative to C as (N, E) in nautical miles, and its course φ in degrees
  clockwise from north. Targets 2.337 nm short of C (TS1 in cases 3, 7, 15, 17, 20, 22) are overtaken
  vessels and sail at 2.337 / 6.009 = 0.389 × own speed; every other target sails at own speed.
- **Case 8 is suspect.** Table D.1 gives it the same two targets as case 5. The table in arXiv
  2402.06291 (Table 1) differs between the two cases, so D.1 probably has a copying error. Case 8 is
  built as printed until the original table is checked.

## In this site

| | |
|---|---|
| Collision point C | map (15000, 15000); 1 map unit = 1 m, x east, y south |
| Own ship | `IMAZU<nn>-OS`, start (15000, 26128.7), course 000, 10 kn (5.1444 m/s) |
| Targets | `IMAZU<nn>-TS<k>`, positions x = 15000 + 1852·E, y = 15000 − 1852·N |
| Trip | start → C → 6.009 nm beyond C; `loop=false` |
| Vessels | `ContainerShip` behaviour, `container.yaml` model, in `../vessel.s3db`, ids 20000 + 10·case + k |
| Activation | `scenario=imazu<nn>` (zero-padded: tags match by substring, so `imazu1` would also match `imazu12`) |
| Time to C | 2,163 simulated seconds (about 36 min) |

`cases.csv` lists every ship: φ, N, E, map start, speed ratio and sog, the target's relative bearing
from own ship at the start, and the situation expected from that geometry.

The atlantic map gained `map.bounds = 0,0,30000,30000` (land and sea) for this set. Without it vessels
are confined to the default 1200 × 800 m screen area and these ships start frozen outside it.
The ten legacy atlantic vessels that had no `scenario=` tag now carry
`scenario=hdta,mdta,ldta,ctz,rdta,vdta,seasonal,fleet`, so they load exactly as before for every
other traffic level but stay out of the Imazu cases.

## Baseline results (2026-12-19)

Each case run on its own, `WEATHER=clearsky`, 2,600 ticks of 1 simulated second, scripted own ship (no
avoidance). Run databases and logs: `build/imazu/case<nn>/` (not committed).
"Classified" lists the situation tables that recorded the pair and the first time; "Collision" is the
first `fact_collision` row for the pair.

| Case | Target | Expected | Classified by COS (from t, s) | Collision t (s) | COLREG findings for own ship |
|---|---|---|---|---|---|
| 1 | TS1 | head-on (both alter to starboard, R14) | head_on (1787) | 2176 | COLREG.Rule14.a |
| 2 | TS1 | crossing, TS to starboard (OS gives way, R15) | crossing (1626), give_way (1626) | 2176 | COLREG.Rule15/KeepClear |
| 3 | TS1 | OS overtaking (OS gives way, R13) | give_way (904), overtaking (904) | 2176 | COLREG.Rule13.a |
| 4 | TS1 | crossing, TS to port (OS stands on, R15/17) | crossing (1161) | 2176 | — |
| 5 | TS1 | head-on (both alter to starboard, R14) | head_on (1787) | 2176 | COLREG.Rule14.a |
| 5 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (1627), give_way (1627) | 2176 | COLREG.Rule15/KeepClear |
| 6 | TS1 | crossing, TS to starboard (OS gives way, R15) | **none** | 2186 | — |
| 6 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (1160), give_way (1160) | **none** | COLREG.Rule15/KeepClear |
| 7 | TS1 | OS overtaking (OS gives way, R13) | give_way (905), overtaking (905) | 2176 | COLREG.Rule13.a |
| 7 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (1160), give_way (1160) | 2176 | COLREG.Rule15/KeepClear |
| 8 | TS1 | head-on (both alter to starboard, R14) | head_on (1787) | 2176 | COLREG.Rule14.a |
| 8 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (1626), give_way (1626) | 2176 | COLREG.Rule15/KeepClear |
| 9 | TS1 | crossing, TS to starboard (OS gives way, R15) | crossing (674), give_way (674) | 2177 | COLREG.Rule15/KeepClear |
| 9 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (1626), give_way (1626) | **none** | COLREG.Rule15/KeepClear |
| 10 | TS1 | crossing, TS to starboard (OS gives way, R15) | crossing (1627), give_way (1627) | **none** | COLREG.Rule15/KeepClear |
| 10 | TS2 | crossing, TS to port (OS stands on, R15/17) | crossing (3) | 2178 | — |
| 11 | TS1 | crossing, TS to port (OS stands on, R15/17) | crossing (1627) | **none** | — |
| 11 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (674), give_way (674) | 2177 | COLREG.Rule15/KeepClear |
| 12 | TS1 | head-on (both alter to starboard, R14) | head_on (1787) | **none** | COLREG.Rule14.a |
| 12 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (1161), give_way (1161) | **none** | COLREG.Rule15/KeepClear |
| 12 | TS3 | crossing, TS to starboard (OS gives way, R15) | **none** | 2187 | — |
| 13 | TS1 | head-on (both alter to starboard, R14) | head_on (1788) | **none** | COLREG.Rule14.a |
| 13 | TS2 | crossing, TS to port (OS stands on, R15/17) | **none** | 2187 | — |
| 13 | TS3 | crossing, TS to port (OS stands on, R15/17) | crossing (1161) | **none** | — |
| 14 | TS1 | crossing, TS to starboard (OS gives way, R15) | **none** | 2186 | — |
| 14 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (1160), give_way (1160) | **none** | COLREG.Rule15/KeepClear |
| 14 | TS3 | crossing, TS to starboard (OS gives way, R15) | crossing (1626), give_way (1626) | **none** | COLREG.Rule15/KeepClear |
| 15 | TS1 | OS overtaking (OS gives way, R13) | give_way (904), overtaking (904) | **none** | COLREG.Rule13.a |
| 15 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (1160), give_way (1160) | **none** | COLREG.Rule15/KeepClear |
| 15 | TS3 | crossing, TS to starboard (OS gives way, R15) | crossing (1626), give_way (1626) | **none** | COLREG.Rule15/KeepClear |
| 16 | TS1 | crossing, TS to port (OS stands on, R15/17) | crossing (1160) | 2176 | — |
| 16 | TS2 | crossing, TS to port (OS stands on, R15/17) | crossing (1627) | 2176 | — |
| 16 | TS3 | crossing, TS to starboard (OS gives way, R15) | crossing (1627), give_way (1627) | 2176 | COLREG.Rule15/KeepClear |
| 17 | TS1 | OS overtaking (OS gives way, R13) | give_way (904), overtaking (904) | **none** | COLREG.Rule13.a |
| 17 | TS2 | crossing, TS to port (OS stands on, R15/17) | **none** | 2186 | — |
| 17 | TS3 | crossing, TS to starboard (OS gives way, R15) | crossing (1161), give_way (1161) | **none** | COLREG.Rule15/KeepClear |
| 18 | TS1 | crossing, TS to starboard (OS gives way, R15) | crossing (1755), give_way (1755) | **none** | COLREG.Rule15/KeepClear |
| 18 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (2), give_way (2) | 2178 | COLREG.Rule15/KeepClear |
| 18 | TS3 | crossing, TS to starboard (OS gives way, R15) | crossing (674), give_way (674) | 2179 | COLREG.Rule15/KeepClear |
| 19 | TS1 | crossing, TS to port (OS stands on, R15/17) | crossing (2) | 2178 | — |
| 19 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (2), give_way (2) | 2178 | COLREG.Rule15/KeepClear |
| 19 | TS3 | crossing, TS to starboard (OS gives way, R15) | crossing (1756), give_way (1756) | **none** | COLREG.Rule15/KeepClear |
| 20 | TS1 | OS overtaking (OS gives way, R13) | give_way (904), overtaking (904) | 2184 | COLREG.Rule13.a |
| 20 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (3), give_way (3) | 2178 | COLREG.Rule15/KeepClear |
| 20 | TS3 | crossing, TS to starboard (OS gives way, R15) | crossing (1626), give_way (1626) | **none** | COLREG.Rule15/KeepClear |
| 21 | TS1 | crossing, TS to starboard (OS gives way, R15) | crossing (2), give_way (2) | 2178 | COLREG.Rule15/KeepClear |
| 21 | TS2 | crossing, TS to port (OS stands on, R15/17) | crossing (2) | 2178 | — |
| 21 | TS3 | crossing, TS to starboard (OS gives way, R15) | crossing (1626), give_way (1626) | **none** | COLREG.Rule15/KeepClear |
| 22 | TS1 | OS overtaking (OS gives way, R13) | give_way (905), overtaking (905) | 2176 | COLREG.Rule13.a |
| 22 | TS2 | crossing, TS to starboard (OS gives way, R15) | crossing (1160), give_way (1160) | 2176 | COLREG.Rule15/KeepClear |
| 22 | TS3 | crossing, TS to starboard (OS gives way, R15) | crossing (1627), give_way (1627) | 2176 | COLREG.Rule15/KeepClear |

Pairs: 51; classified: 46; collisions recorded: 32; with a COLREG finding against own ship: 38

What this shows:

- **Every classified pair is classified as its geometry predicts**: head-on as `head_on`, targets to
  starboard as `crossing` + `give_way`, the slow targets ahead as `overtaking` + `give_way`, targets to
  port as `crossing` only (no `stand_on` record), with the matching Rule 13(a), 14(a) or 15 finding.
- **Five pairs are never classified**: the targets at φ = ±10° starting about 1 nm abeam (case 6 TS1,
  12 TS3, 13 TS2, 14 TS1, 17 TS2), although they collide. The ±15° targets are classified. The likely
  cause is `theta_critical_cr: -10.0` in `config/evaluator.yaml`; not yet confirmed.
- **Collisions were under-recorded** in these runs: `fact_collision` counted only centres within 1 m.
  **Fixed 2026-12-19** in cospy (`cos/math/geometry/Hull.py`, `maritime/conduct/collision/Collision.py`):
  `interest`, `track` and `collision` in `config/conduct.yaml` are now multipliers of hull size, and a
  collision is the length x beam footprints overlapping, recorded once per contact. Rerun of all 22
  cases (`build/imazu-hull/`): **51 of 51** own ship/target pairs record one collision each, plus every
  target/target pair; first contact 2083-2148 s, earlier than the centres meet because 294 m hulls touch
  first (head-on about 28 s early at 10.3 m/s closing, overtaking about 93 s early at 3.1 m/s).
- **`track=50` makes approaches meaningless at this scale**: a 50x container footprint is about 14.7 km
  long, so a pair is "approaching" most of the run and `fact_approach` gets a row every `epoch=10` ticks
  (case 1: 364 rows, clearance up to 14.3 km, against 4 rows before). The value needs choosing.
- **Runs are not exactly repeatable**: case 1 recorded 15 violations in a trial run and 11 in the batch.

## Limits

- **Own ship is scripted.** It holds course and speed, as do the targets, so every case ends in a
  collision at C. These runs show that COS sets up and classifies each Imazu encounter. They test no
  collision-avoidance algorithm until an external controller can steer own ship.
- **Only the standard variants.** Adversarial target behaviour is not modelled yet.
