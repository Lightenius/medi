# Test 3: one million starting coins per city

## Experiment

Each city starts with **1,000,000 coins** (8,000,000 total), instead of the
5,000 total used in the [test 2 control](test2.md). This is the only input
change. The test uses 100 rounds, seed `888035835`, the same production
multipliers and all other test 2 control settings. In particular, essential
trades use the original lower-stock target; the optional demand-target
experiment is disabled.

The [test inputs](test3-input) are saved separately; the normal city data was
not changed. They can be run with the shared engine and CLI exporter:

```powershell
@'
from pathlib import Path
from engine import Simulation
from cli import export_run
inputs = Path(r"reports\test3-input")
result = Simulation(
    "test3", 100, 888035835,
    config_path=inputs.joinpath("config.vars"), data_dir=inputs,
).run()
print(export_run(result))
'@ | .\.venv\Scripts\python.exe -
```

The recorded result reproduced exactly on rerun. A comparison of all input
files confirmed that only initial city wealth differs from the control.
Identical seeds make runs reproducible, but changed outcomes can change later
random draws. Wealth also affects workshop upgrades, so the intervention is
not limited to changing purchase affordability.

## Result

**More starting money improved trade and essential consumption, but did not
eliminate widespread shortages or population decline.** Final population was
2,476, versus 1,606 in the control. Two cities ended at the population floor,
versus seven in the control. Every city still had unmet demand for at least one
essential in every round.

| Metric | Test 2 control | Test 3 |
|---|---:|---:|
| Initial city wealth, total | 5,000 | 8,000,000 |
| Round 100 population | 1,606 | 2,476 |
| Cities at population floor at round 100 | 7 of 8 | 2 of 8 |
| Round 100 end-of-round wealth | 32 | 116,156 |
| Essential demand | 53,197 | 68,838 |
| Essential household consumption | 8,744 | 28,590 |
| Essential demand met | 16.4% | 41.5% |
| Essential unmet demand | 44,453 | 40,248 |
| City-rounds with any essential unmet | 800 / 800 | 800 / 800 |
| Essential units traded | 2,930 | 20,011 |
| All trade transactions | 7,490 | 16,499 |
| Workshop upgrades | 24 | 64 |

Demand increased as populations evolved differently, so raw consumption
totals alone do not measure fulfillment. Essential goods include clothing and
medicine as well as bread, ale and wine; the aggregate is not a food-only
measure.

| Essential item | Demand: control | Consumed: control | Demand: test 3 | Consumed: test 3 | Test 3 unmet city-rounds |
|---|---:|---:|---:|---:|---:|
| Bread / Hardtack | 20,465 | 5,183 | 26,469 | 12,654 | 661 |
| Ale | 10,259 | 233 | 13,211 | 233 | 794 |
| Wine | 8,756 | 1,902 | 11,373 | 9,933 | 474 |
| Wool Cloth | 5,863 | 1,103 | 7,580 | 5,277 | 440 |
| Linen Cloth / Sailcloth | 5,263 | 258 | 6,796 | 428 | 795 |
| Medicines & Salves | 2,591 | 65 | 3,409 | 65 | 792 |

The extra money did not resolve all production-chain bottlenecks: test 3
produced only 8 ale, 312 linen cloth and 7 medicines across 100 rounds.
Household consumption includes initial stocks, so it can exceed production.
Every city had unmet demand for at least one of bread, ale or wine in **99 or
100 rounds**.

| City | Final population: control | Final population: test 3 | Final wealth: test 3 | Essential demand met: test 3 |
|---|---:|---:|---:|---:|
| Venice | 200 | 226 | 1 | 29.1% |
| Genoa | 200 | 314 | 20 | 41.4% |
| Constantinople | 206 | 232 | 0 | 25.7% |
| Alexandria | 200 | 532 | 160 | 59.9% |
| Barcelona | 200 | 531 | 5 | 55.6% |
| Naples | 200 | 241 | 83,598 | 36.5% |
| Tunis | 200 | 200 | 18,632 | 35.0% |
| Ragusa | 200 | 200 | 13,740 | 35.7% |

Wealth is from end-of-round snapshots, after other cities may have traded.

## Affordability, inventories and cash flow

These observations include only **buyer-initiated tier-1 essential offers**
with positive available seller excess. They exclude seller-initiated trades
and cases without eligible sellers. The number of offers differs between runs;
multiple offers can address the same need, so they are not independent
shortages.

| Buyer-initiated essential offers | Control | Test 3 |
|---|---:|---:|
| Offers observed | 2,048 | 502 |
| Offers limited by buyer wealth | 2,041 | 215 |
| Offers where buyer could afford zero units | 1,472 | 158 |
| Units purchased in these offers | 1,232 | 3,582 |

This supports an improvement in affordability for observed offers, not a
claim that every shortage was caused by money. At round 100, Alexandria held
9 bread, Barcelona 52 wool cloth and Naples 17,684 wine. The latter inventory
coexisted with unmet wine demand elsewhere.

| Coin flows over 100 rounds | Control | Test 3 |
|---|---:|---:|
| Starting coins | 5,000 | 8,000,000 |
| Tax income | +62,578 | +81,110 |
| Paid workshop upkeep | -39,385 | -91,593 |
| Upgrade costs | -15,500 | -100,800 |
| Wealth decay | -12,661 | -7,772,561 |
| End-of-round coins | 32 | 116,156 |
| City-turns with unpaid upkeep | 262 | 19 |

Transfers between cities cancel in the global total. The table reconciles
exactly: starting coins plus taxes, less upkeep, upgrades and decay, equals
final coins. The unchanged 4% decay rate removed 7,772,561 coins over the run;
the amount includes decay applied to the evolving total, not necessarily
only the original starting money.

| Round | Total population: control | Total population: test 3 | End-of-round wealth: test 3 |
|---:|---:|---:|---:|
| 1 | 9,338 | 9,338 | 7,676,762 |
| 2 | 9,154 | 9,338 | 7,364,195 |
| 10 | 7,787 | 9,103 | 5,228,520 |
| 20 | 6,362 | 7,691 | 3,470,693 |
| 50 | 3,489 | 4,827 | 1,007,243 |
| 100 | 1,606 | 2,476 | 116,156 |

## Artifacts and limitations

The [test 3 run CSVs and generated summary](../runs/test3_20261218_194528)
are committed with this report. Full history JSON, log and charts remain
local and are ignored by Git; rerun the command above to regenerate them.
Per-city item flows distinguish household consumption from recipe inputs and
record end-of-round stock. The prior
[test 2 control artifacts](../runs/test2_control_20261218_194001) are retained.

This is one seed and 100 rounds, not evidence of long-term stability. A
follow-up should separately investigate the underproduced essential chains
and cash decay or distribution, changing one rule at a time and measuring
per-city, per-item shortages rather than relying on population floors.
