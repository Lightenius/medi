# Test 1: 100x production capacity and raw generation

## Setup

- Command: `.venv\Scripts\python.exe cli.py --name test1 --rounds 100 --seed 888035835`
- Same seed and starting data as [test0](test0.md). The two runs may consume their random streams differently after their behavior diverges; this is a reproducible comparison, not a paired random experiment.
- `RAW_GENERATION_MULT=100` multiplies each city's per-turn raw generation. `WORKSHOP_BATCH_SIZE=100` lets each recipe action convert up to 100 input units to the same number of output units, at the existing PP and quota cost. A partial batch costs the full action cost. The estimated workshop input purchases were scaled with the batch size; the existing upper-stock buying cap still applies.
- This increases **capacity**, not necessarily actual workshop output by exactly 100x: available inputs, PP, quotas, recipe choice and trade still limit production. All other tunable values were unchanged from test0. No reverse-snowball mechanic was added.
- Both test1 and test0 (with its original config) reproduced exactly on rerun.

## Result: production increased, but the economy still collapsed

| Metric | Test0 | Test1 |
|---|---:|---:|
| Initial population | 9,200 | 9,200 |
| Turn 100 population | 1,606 | 1,606 |
| Cities at population floor on turn 100 | 7 of 8 | 7 of 8 |
| Turn 100 total end-of-round wealth | 23 | 32 |
| Total essential demand | 53,088 | 53,197 |
| Essential units consumed | 1,826 | 8,744 |
| Essential units produced | 653 | 33,678 |
| Essential units traded | 0 | 2,930 |
| Essential stock on turn 100 | 0 | 26,107 |
| Trade transactions | 7,523 | 7,490 |

All cities began shrinking on turn 2. In test1, each city was below the 60% aggregate essential-fulfillment shrink threshold for at least 98 of 100 turns. The population floor prevents further decline; it does not mean recovery. Consumption improved, and essential goods began to trade, but neither result came close to the no-shortage goal.

| Turn | Population | End-of-round wealth | Essential demand | Essential consumed | Essential produced | End-of-round essential stock |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 9,338 | 2,464 | 1,184 | 1,162 | 1,145 | 1,156 |
| 2 | 9,154 | 681 | 1,195 | 192 | 1,601 | 2,565 |
| 10 | 7,787 | 622 | 1,016 | 161 | 1,375 | 13,663 |
| 50 | 3,489 | 712 | 457 | 70 | 101 | 25,044 |
| 100 | 1,606 | 32 | 203 | 20 | 1 | 26,107 |

Demand is reconstructed from each city's rounded per-item balance centers; wealth comes from end-of-round snapshots. Aggregate essential fulfillment includes bread, ale, wine, two cloth types and medicines. It is not a direct measure of food intake, and the saved history does not record per-city consumption of each item.

| City | Initial population | Turn 100 population | Turn 100 fulfillment | Turn 100 wealth | First turn at floor |
|---|---:|---:|---:|---:|---:|
| Venice | 1,400 | 200 | 0.0% | 0 | 99 |
| Genoa | 1,200 | 200 | 0.0% | 2 | 91 |
| Constantinople | 1,500 | 206 | 0.0% | 5 | Not reached |
| Alexandria | 1,300 | 200 | 38.5% | 0 | 96 |
| Barcelona | 1,000 | 200 | 16.0% | 7 | 82 |
| Naples | 1,100 | 200 | 19.2% | 2 | 88 |
| Tunis | 900 | 200 | 0.0% | 16 | 77 |
| Ragusa | 800 | 200 | 4.0% | 0 | 71 |

## What worked and what did not

| Essential | Test1 demand | Produced | Consumed | Traded | Turn 100 stock |
|---|---:|---:|---:|---:|---:|
| Bread / Hardtack | 20,465 | 6,814 | 5,183 | 1,909 | 2,083 |
| Ale | 10,259 | 8 | 233 | 0 | 0 |
| Wine | 8,756 | 24,407 | 1,902 | 671 | 22,698 |
| Wool Cloth | 5,863 | 2,300 | 1,103 | 345 | 1,326 |
| Linen Cloth / Sailcloth | 5,263 | 142 | 258 | 1 | 0 |
| Medicines & Salves | 2,591 | 7 | 65 | 4 | 0 |

Consumption includes initial stock. Global production, consumption and closing inventory are not a complete material balance because recipe inputs are not included in household consumption.

**Capacity was the intended lever, and it did increase output.** Grain generation was exactly 900,000 over 100 turns versus 9,000 in test0; the logs also show full 100-unit workshop batches and partial batches. Bread production rose from 309 to 6,814 units and bread was sold to all seven other cities. Nevertheless, cumulative bread consumption covered only about 25% of bread demand, and no data here proves every city received enough food on every turn.

**Abundance was highly uneven.** At the end, all 2,083 remaining bread units were in Alexandria, all 22,698 wine units in Naples, and all 1,326 remaining wool cloth units in Barcelona. Those three goods account for all 26,107 essential units in stock. Ale, linen cloth and medicines had no remaining global stock. There was plenty of wine but almost no ale production; goods cannot be treated as interchangeable by simply summing inventory.

**Intermediate supply chains remained bottlenecked.** Constantinople ended with 298,894 barley, but only 310 malt and 8 ale were produced across the entire run. Tunis ended with 119,462 flax, but only 137 linen thread and 142 linen cloth were produced. Ragusa ended with 99,681 herbs, while only 144 dried herbs and 7 medicines were produced. Intermediate goods were distributed sparingly: just 2 malt, no linen thread, and 2 dried herbs were traded. By contrast Alexandria accumulated 94,489 flour. Raw generation alone does not ensure the right intermediate goods reach their final-product workshops.

**Purchasing and production rules help explain the mismatch, but their individual causal contribution needs a controlled test.** Trade requires a seller above its upper target, buyers able to pay, and buyer purchases are capped by current stock targets ([buying](../engine.py#L219), [trade](../engine.py#L170)). The production AI uses local need and relative item value rather than a global shortage or guaranteed food priority ([production](../engine.py#L261)); 100-unit actions can overshoot local targets, and the positive priority floor still permits production above target. These mechanisms are consistent with large producer stockpiles alongside shortages elsewhere, but this run alone does not isolate which is decisive.

**Liquidity also collapsed.** Initial wealth of 5,000 plus 62,578 tax coins was reduced by 39,385 paid upkeep, 15,500 upgrade costs and 12,661 wealth decay, leaving 32 at the end. There were 262 city-turns with unpaid upkeep and 255 PP penalties. Bread trades cost 24-53 coins per unit, while a city at population 200 receives 30 tax coins per turn before other costs; affordability can constrain purchases even with stock available. More production did not resolve this money-flow problem.

## Suggested next experiment

Do not treat 100x as a stabilized setting. First add per-city per-item demand, consumption and unmet-demand measurements and show recipe-input consumption separately. Then test one distribution or production-priority change at a time with the same seed: for example, reserve inputs for essential chains or compare essential purchases against the current stock-target cap, while measuring affordability and producer inventories. Avoid interpreting aggregate inventory or the population floor as success. Test alternative production multipliers only after identifying bottlenecks, since 100x produced very large surpluses in some chains and almost none in others.

Only after a candidate meets a measurable per-city food-supply criterion for 100 turns should it be checked for 1,000 turns and across multiple seeds. These observations are from one 100-turn run, not evidence of long-term stability.

## Artifacts and limitations

The four run CSVs and generated summary are committed under [`runs/test1_20261218_192439`](../runs/test1_20261218_192439). Full history, event log and eight charts remain available locally in that directory but are ignored by Git; rerun the command to regenerate them. The generated summary's wealth column is recorded after each city's turn and can differ from end-of-round wealth, so this report uses snapshot balances instead.
