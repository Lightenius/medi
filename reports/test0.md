# Test 0: baseline economy

## Run and outcome

- Command: `.venv\Scripts\python.exe cli.py --name test0 --rounds 100 --seed 888035835`
- Configuration: `.vars` was an exact copy of `.vars.example` at commit `e7cb1b6`; input data and engine were that baseline snapshot. The current example configuration has since changed.
- The complete simulation history reproduced exactly with the same seed in the restored virtual environment.
- The run completed, but the economy failed: all eight cities began shrinking on turn 2 and remained below 60% aggregate essential fulfillment for every remaining turn.
- Population fell from 9,200 initially to 1,606 on turn 100. Seven cities hit the configured floor of 200; Constantinople ended at 206. The floor prevents actual extinction, so it must not be mistaken for recovery.

| Turn | Total population | End-of-turn wealth | Essential demand | Essential consumed | Essential produced |
|---:|---:|---:|---:|---:|---:|
| 1 | 9,338 | 2,988 | 1,184 | 1,162 | 18 |
| 2 | 9,154 | 1,788 | 1,194 | 46 | 17 |
| 10 | 7,787 | 3,223 | 1,001 | 17 | 17 |
| 50 | 3,471 | 741 | 453 | 5 | 5 |
| 100 | 1,606 | 23 | 203 | 1 | 1 |

Demand is reconstructed as the sum of each city's rounded per-item balance centers, the same values the engine uses as demand. Wealth is the sum of the **end-of-round snapshots**, not the earlier per-city turn records. Fulfillment is an aggregate of six essentials, not a direct measurement of food intake.

| City | Initial population | Turn 100 population | Turn 100 fulfillment | First turn at floor |
|---|---:|---:|---:|---:|
| Venice | 1,400 | 200 | 0% | 99 |
| Genoa | 1,200 | 200 | 0% | 91 |
| Constantinople | 1,500 | 206 | 0% | Not reached |
| Alexandria | 1,300 | 200 | 0% | 95 |
| Barcelona | 1,000 | 200 | 4% | 82 |
| Naples | 1,100 | 200 | 0% | 87 |
| Tunis | 900 | 200 | 0% | 77 |
| Ragusa | 800 | 200 | 0% | 71 |

## Why it fails

### The initial stock hides a structural production deficit

Each city starts with approximately one turn of demand in stock, and population consumes up to one full turn of demand for every item on every turn ([initialization](../engine.py#L117), [consumption](../engine.py#L521)). Consequently the starting reserves produce 96-99.4% city fulfillment on turn 1, but are largely gone immediately. Across the 100 turns, essential demand was 53,088 units, while only 1,826 were consumed and 653 produced. Starting stock accounts for most early consumption.

Bread illustrates the capacity mismatch. Turn 1 demand was 457 units, but only 5 were produced; turn 2 demand was 451. Alexandria is the only city with a bakery. Its level-1 quota of 20 PP permits at most 5 bread per turn at 4 PP each; after its turn-1 upgrade, its level-2 quota of 35 permits at most 8, even with unlimited flour and available city PP. This is a hard capacity limit far below initial world demand. Actual production over all 100 turns was only 309 bread against demand of 20,424. Raising money or trade volume alone cannot bridge that gap.

| Essential | 100-turn demand | Produced | Consumed | Units traded |
|---|---:|---:|---:|---:|
| Bread / Hardtack | 20,424 | 309 | 761 | 0 |
| Ale | 10,232 | 2 | 227 | 0 |
| Wine | 8,737 | 65 | 258 | 0 |
| Wool Cloth | 5,856 | 148 | 277 | 0 |
| Linen Cloth / Sailcloth | 5,255 | 126 | 242 | 0 |
| Medicines & Salves | 2,584 | 3 | 61 | 0 |

Consumption includes initial stock; production and consumption are not expected to match. Zero essential units were traded despite 7,523 total trades. Sellers only offer stock above an upper balance threshold, while buyers generally target the lower threshold ([buy](../engine.py#L211), [sell](../engine.py#L298)); goods must survive production and local consumption long enough to reach an exportable surplus. This run establishes the lack of essential trade, not which individual restriction is the sole cause.

### Inputs and production compete with household consumption

The engine consumes raw and intermediate goods as well as final goods, and production selects recipes using local stock need and value ratios rather than prioritizing food chains ([production](../engine.py#L253), [consumption](../engine.py#L521)). For example, 462 flour were produced, 250 were consumed by populations, and none was traded; this competes with the bakery's input needs. Conversely, 9,000 grain were generated and 6,204 remained globally at turn 100. Raw abundance did not translate into adequate bread capacity or distribution. Production used 13,410 of 19,490 available PP across city-turns; unused PP is not by itself proof that more bread could have been made, because recipes, inputs and per-workshop quotas also constrain production.

### Population and money amplify the collapse

Fulfillment below `SHRINK_THRESHOLD=0.60` reduces population by `SHRINK_RATE=0.02` per turn, bounded by `POP_MIN=200` ([population rule](../engine.py#L530)). Shrinking population reduces tax income and available production points, making recovery more difficult. The six essentials include clothing and medicines as well as bread, ale and wine: the model has an aggregate essential-shortage penalty, not a separately measured starvation mechanism.

The initial 5,000 coins plus 62,472 in taxes were offset by 38,068 paid upkeep, 19,600 in upgrade costs and 9,781 in wealth decay, leaving 23 at the end of turn 100. There were 276 city-turns with unpaid upkeep and 268 subsequent PP penalties. Upgrades can increase useful capacity, but also cost cash and raise upkeep; whether particular upgrades were worthwhile needs a controlled comparison. Low wealth and upkeep penalties aggravate the shortage; the production deficit was already present before the cash collapse.

## Measurement problems

- `city_history.csv` records wealth at the end of each city's own turn; later trades by other cities can change that city's balance before the round ends ([engine](../engine.py#L570), [snapshots](../engine.py#L612)). In this run 592 of 800 city-round wealth values differ from the actual end-of-round snapshot. The generated summary consequently reports zero wealth in every city at turn 100, although the final snapshots total 23.
- Household consumption and production exports do not separately report each city's demand, unmet demand, and actual consumption per item. Global `consumed` counts household consumption, not inputs spent on recipes. The exported production-versus-consumption chart is therefore not a complete material balance.
- Aggregate essential fulfillment can hide a shortage of a specific food. A city at the population floor can continue to have virtually no fulfillment, so population alone is not a success metric.

## What to try next

These are hypotheses for controlled follow-up tests, not fixes established by test 0:

1. Instrument per-city, per-item demand, household consumption, unmet demand, production, recipe inputs, trades and end-of-round wealth. Separate food availability from clothing and medicine, and expose when a city is held at the population floor. Correct the existing wealth reporting before relying on its plots.
2. Balance essential supply against demand with explicit capacity calculations. Vary essential demand coefficients and tier multipliers, workshop quotas and recipe PP costs, production points, starting workshops or output quantities in small, documented steps. A single global multiplier also affects nonessential final goods, so inspect its side effects; current quotas alone cannot meet baseline bread demand. Decide whether intermediate goods should have household demand or be reserved for production.
3. Test production priority and trade policy for food and essential inputs: compare reserving inputs, allocating production toward unmet essential demand, and allowing essential exports without requiring a large surplus. Measure local needs as well as world totals, and avoid assuming more trade creates more supply.
4. Once supply works, separately test taxes, upgrade reserves, upkeep and decay. Compare controlled runs with identical seeds and one change at a time; watch unpaid upkeep, liquid wealth, productive capacity and affordability. Do not mask failures by changing `POP_MIN` or merely relaxing the shrink threshold.
5. After a candidate survives 100 turns, test 1,000 turns across several recorded seeds. Require no city to have unmet food demand at any turn, no city at the population floor because of shortages, and sustainable inventories, production and cash without relying on initial reserves. Add and verify per-item measurements first; existing aggregate fulfillment cannot prove this criterion. Reverse snowball behavior is intentionally deferred.

## Artifacts

The four run CSVs and generated summary are committed under [`runs/test0_20261218_185633`](../runs/test0_20261218_185633). The full history JSON, event log and eight charts are also present there locally but remain ignored by Git. To reproduce the original run with the current engine, provide the original `.vars.example` from commit `e7cb1b6` using `--config`; the production multipliers default to 1 when absent. No balancing changes were made in test 0.
