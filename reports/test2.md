# Test 2: essential purchases targeted to round demand

## Experiment

Test 1 suggested measuring per-city item flows before changing one distribution
rule. This experiment compares the existing lower-stock purchase target with a
target equal to the current round's demand for each essential item.

```powershell
.\.venv\Scripts\python.exe cli.py --name test2_control --rounds 100 --seed 888035835 --config .vars.example
.\.venv\Scripts\python.exe cli.py --name test2_demand --rounds 100 --seed 888035835 --config .vars.example --essential-demand-target
```

Both use the test 1 input data and configuration, including raw generation and
workshop batch multipliers of 100. The experimental flag affects both
buyer-initiated and seller-initiated essential trades. A buyer can purchase up
to `max(0, round_demand - current_stock)` rather than
`max(0, ceil(lower_bound - current_stock))`. Demand is calculated at the start
of the round, even if a seller acts after the buyer has consumed. Nonessential
targets, seller surplus thresholds, affordability, prices, production,
taxes, and population rules are unchanged. The flag is off by default.

The instrumented control exactly reproduces test 1's saved snapshots, trades,
upgrades, logs, city and global histories, inputs, and configuration. Both test
2 runs also reproduced exactly on rerun. A shared seed makes each run
reproducible, but behavior changes can alter subsequent random draws; this is
not proof that every random event remains paired.

## Result

**Raising the essential purchase target did not prevent collapse in this
100-round, single-seed test.** Aggregate essential consumption fell slightly,
and seven cities still ended at the population floor. This result does not
establish that purchase targets never matter under different conditions.

| Metric | Control | Demand target |
|---|---:|---:|
| Final population, all cities | 1,606 | 1,606 |
| Cities at population floor at round 100 | 7 of 8 | 7 of 8 |
| Final end-of-round wealth | 32 | 15 |
| Essential demand | 53,197 | 53,197 |
| Essential household consumption | 8,744 | 8,706 |
| Essential unmet demand | 44,453 | 44,491 |
| City-rounds with any essential unmet | 800 / 800 | 799 / 800 |
| Essential units traded | 2,930 | 2,899 |
| All trade transactions | 7,490 | 7,505 |

Unmet demand is calculated separately for each city, item and round. An
aggregate essential shortage includes clothing and medicine; it is not the
same as a food-only shortage. Every city had unmet demand for at least one of
bread, ale or wine in **99 or 100 rounds** under the demand-target rule.

| Essential | Demand | Consumed: control | Consumed: demand target | Unmet city-rounds: control | Unmet city-rounds: demand target |
|---|---:|---:|---:|---:|---:|
| Bread / Hardtack | 20,465 | 5,183 | 5,170 | 697 | 689 |
| Ale | 10,259 | 233 | 233 | 794 | 794 |
| Wine | 8,756 | 1,902 | 1,884 | 689 | 680 |
| Wool Cloth | 5,863 | 1,103 | 1,103 | 685 | 685 |
| Linen Cloth / Sailcloth | 5,263 | 258 | 251 | 795 | 794 |
| Medicines & Salves | 2,591 | 65 | 65 | 792 | 792 |

Demand happens to match between these two runs. Lower unmet *city-round*
counts for bread and wine do not imply higher total consumption: they count
whether any shortage occurred, not its size.

| City | Essential consumption: control | Essential consumption: demand target | Final population: both |
|---|---:|---:|---:|
| Venice | 353 | 353 | 200 |
| Genoa | 439 | 432 | 200 |
| Constantinople | 427 | 433 | 206 |
| Alexandria | 3,328 | 3,323 | 200 |
| Barcelona | 1,365 | 1,345 | 200 |
| Naples | 1,847 | 1,854 | 200 |
| Tunis | 598 | 591 | 200 |
| Ragusa | 387 | 375 | 200 |

## Affordability and inventories

The new purchase-attempt export records **buyer-initiated tier-1 essential
offers** only, at the time the buyer encounters an eligible seller with
positive excess. It records the offered quantity, unit price, buyer wealth,
affordable quantity and actual purchase. Seller-initiated offers and cases
without an eligible seller are not included. Multiple offers can concern the
same outstanding need, so they are not independent shortages.

| Buyer-initiated essential offers | Control | Demand target |
|---|---:|---:|
| Offers observed | 2,048 | 2,056 |
| Offers limited by buyer wealth | 2,041 | 2,049 |
| Offers where buyer could afford zero units | 1,472 | 1,470 |
| Units actually purchased in these offers | 1,232 | 1,225 |

The demand-target offers had unit prices from 22 to 128 coins, with median
73.5; their buyers could afford no units in 1,470 of 2,056 observations.
These observations support affordability as an important constraint for these
eligible offers, but cannot quantify all unmet demand caused by affordability
or rule out supply and distribution constraints.

| Producer and essential item | Round 100 stock: control | Round 100 stock: demand target |
|---|---:|---:|
| Alexandria: Bread / Hardtack | 2,083 | 2,096 |
| Naples: Wine | 22,698 | 22,444 |
| Barcelona: Wool Cloth | 1,326 | 1,426 |

Stocks are end-of-round snapshots, after other cities may have traded; they
are not the earlier end-of-city-turn records. Large producer inventories
coexist with unmet demand elsewhere, but the experiment does not isolate a
single cause of that imbalance.

The new flow measurements also separate household consumption from recipe
inputs. For example, in the demand-target run households consumed 1,472 flour
and workshops consumed 6,814 flour as recipe input; 93,711 flour remained
globally at round 100. Households consumed 836 barley, workshops consumed 322,
and 298,879 remained. These flows are not interchangeable with global
production or the earlier household-consumption export.

## Measurements and artifacts

Each run exports `city_items.csv` with one row per city, item and round:
demand, household consumption, unmet demand, recipe input and output, raw
generation, and end-of-round stock. `essential_purchase_attempts.csv` contains
the buyer-initiated observations described above. Trades remain in the
separate trades CSV. Automated tests reconcile each recorded city inventory
against its prior stock, production, both consumption types and trades.

The CSVs and generated summaries for the
[control](../runs/test2_control_20261218_194001) and
[demand-target run](../runs/test2_demand_20261218_194001) are committed with
this report. Full history JSON, logs and charts remain locally in those run
folders but are ignored by Git; rerun the commands above to recreate them.
The [optimization report](optimization-20261218/report.html) is preserved
separately, without the optimizer program.

## Suggested next experiment

The target change alone is not a successful balancing fix. With the new
measurements, test one liquidity or essential-supply intervention at a time
against this control, keeping prices and the other rules fixed. Measure
per-item local shortages, affordability and producer inventories again. Do
not infer long-term stability from these 100 rounds; only test longer horizons
and additional seeds after a candidate meets an explicit per-city supply
criterion.
