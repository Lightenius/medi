# Project: 15th-Century Mediterranean Economy Simulation (CLI + Web UI)

Build a deterministic, round-based **Mediterranean Trade & Economy Simulation** with two modes:
1. **Mode 1 (CLI Runner):** Headless simulation runner that logs every decision and transaction, exports structured CSV/JSON datasets, and generates diagnostic charts.
2. **Mode 2 (Web UI):** Interactive, step-forward/step-backward visualizer styled like a Google Maps overlay using my provided static assets (`map.png`, `ui_box.png`, `font.ttf`).

Use **Python 3** (with `matplotlib` and `numpy`/`pandas` if helpful) for the core simulation engine, CLI, and chart generation, and a lightweight **Flask + vanilla HTML/CSS/JS (with inline SVG)** web server so both modes execute the exact same Python simulation engine with identical deterministic results.

---

## 1. Reproducibility & Naming (Both Modes)
- Every simulation run accepts:
  - **`name`** (string, sanitized to filesystem-safe slug, e.g. `baseline_test`)
  - **`rounds`** (integer > 0)
  - **`seed`** (integer; same `seed` + same `.vars`/`.json` configs MUST produce bit-for-bit identical simulation results in both CLI and Web UI)
- Use a dedicated `random.Random(seed)` instance passed through the engine—never use global `random`.
- All CLI output files must include the simulation `name` in both the folder and filenames:
  - Folder: `runs/<name>_<YYYYMMDD_HHMMSS>/`
  - Files: `<name>_simulation.log`, `<name>_city_history.csv`, `<name>_global_items.csv`, `<name>_trades.csv`, `<name>_workshop_upgrades.csv`, `<name>_summary_report.md`, `<name>_history.json`, and `charts/*.png`.
- In Mode 2 (Web UI), allow the user to enter `name`, `rounds`, and `seed` to run/load a simulation, and also allow loading any saved `*_history.json` from `runs/`.

---

## 2. Project File Structure
```text
/
├── .vars                       # All tunable simulation constants
├── data/
│   ├── items.json              # 50 unique items
│   ├── workshops.json          # 16 unique workshops, recipes, and shared upgrade table
│   ├── cities.json             # 8 cities, workshops, native raws, initial map (x, y) coords
│   └── distances.json          # Symmetric 8x8 sea-distance matrix
├── assets/
│   ├── map.png                 # 1280x720 Mediterranean map background (provided by user)
│   ├── ui_box.png              # Scalable square 9-slice UI frame (provided by user)
│   └── font.ttf                # Primary UI font (provided by user)
├── engine.py                   # Core deterministic simulation engine + config loader
├── cli.py                      # Mode 1: CLI runner, logging, CSV/MD export, matplotlib charts
├── web.py                      # Mode 2: Local Flask server serving Web UI + API
├── static/
│   ├── app.js
│   └── style.css
├── templates/
│   └── index.html
└── runs/                       # Output directory for named CLI/UI runs
```

*(If `assets/map.png`, `assets/ui_box.png`, or `assets/font.ttf` are not yet present during setup, gracefully fall back to CSS styling/system font so the app still runs without crashing.)*

---

## 3. Configuration File (`.vars`)
Load all constants dynamically from `.vars` (simple `KEY=VALUE` format with `#` comments):
```ini
# Consumption Tier Multipliers (kept separate from BaseBalance)
TIER_MULT_RAW=1
TIER_MULT_PRIMARY=3
TIER_MULT_FINAL=7

# Balance Bounds & Random Demand Swing
BALANCE_LOWER_MULT=0.9
BALANCE_UPPER_MULT=1.3
SWING_RANGE=0.08

# Population, Taxes & Production Points
TAX_PER_POP=0.15
PP_DIVISOR=20
POP_MIN=200
POP_MAX=5000
GROWTH_THRESHOLD=0.90
GROWTH_RATE=0.015
SHRINK_THRESHOLD=0.60
SHRINK_RATE=0.02

# Pricing & Distance
PRICE_MIN_MULT=0.5
PRICE_MAX_MULT=2.5
K_DIST=0.0005

# Production Priority
NEED_FACTOR_FLOOR=0.1

# Coin Sinks (no flat city upkeep; no global inflation)
WORKSHOP_UPKEEP_PER_LEVEL=12
WEALTH_DECAY_RATE=0.04
UNPAID_UPKEEP_PP_PENALTY=0.25

# Upgrade AI
UPGRADE_LEVEL_ALPHA=1.0
UPGRADE_BUFFER_TAX_MULTS=2
```

---

## 4. Seed Data (Generate Initial JSON Files)

### A. `data/items.json` (50 Unique Items)
Essential goods (used for Population Fulfillment & Buy Tier 1): `Bread / Hardtack`, `Wine`, `Ale`, `Medicines & Salves`, `Wool Cloth`, `Linen Cloth / Sailcloth`.
- **Olive Oil** is a **1-step Final Product** (`tier: "final"`).

| Item | Tier | Chain | baseValue | baseBalance | isEssential |
| :--- | :--- | :--- | :---: | :---: | :---: |
| Clay | raw | Pottery | 3 | 0.0040 | false |
| Linen Rags | raw | Paper | 3 | 0.0030 | false |
| Grain | raw | Grain / Bread | 4 | 0.0060 | false |
| Limestone | raw | Mortar | 4 | 0.0035 | false |
| Barley | raw | Ale | 5 | 0.0040 | false |
| Grapes | raw | Wine | 7 | 0.0035 | false |
| Timber | raw | Timber / Hull | 8 | 0.0040 | false |
| Wool | raw | Wool Cloth | 9 | 0.0030 | false |
| Flax | raw | Linen / Sailcloth | 10 | 0.0025 | false |
| Iron Ore | raw | Iron | 10 | 0.0025 | false |
| Olives | raw | Olive Oil | 10 | 0.0040 | false |
| Raw Hide | raw | Leather | 11 | 0.0025 | false |
| Herbs | raw | Medicines | 12 | 0.0020 | false |
| Copper Ore | raw | Copper | 14 | 0.0020 | false |
| Tin & Copper | raw | Bronze | 20 | 0.0010 | false |
| Raw Silk | raw | Silk | 35 | 0.0008 | false |
| Silver Ore | raw | Silver | 45 | 0.0006 | false |
| Flour | primary | Grain / Bread | 8 | 0.0035 | false |
| Raw Vessels | primary | Pottery | 8 | 0.0020 | false |
| Quicklime | primary | Mortar | 9 | 0.0020 | false |
| Malt | primary | Ale | 10 | 0.0025 | false |
| Paper Pulp | primary | Paper | 10 | 0.0015 | false |
| Must | primary | Wine | 15 | 0.0020 | false |
| Planks | primary | Timber / Hull | 18 | 0.0025 | false |
| Yarn | primary | Wool Cloth | 20 | 0.0020 | false |
| Wrought Iron | primary | Iron | 22 | 0.0018 | false |
| Linen Thread | primary | Linen / Sailcloth | 22 | 0.0018 | false |
| Dried Herbs | primary | Medicines | 24 | 0.0015 | false |
| Leather | primary | Leather | 24 | 0.0015 | false |
| Copper | primary | Copper | 30 | 0.0012 | false |
| Bronze | primary | Bronze | 45 | 0.0008 | false |
| Silk Thread | primary | Silk | 75 | 0.0005 | false |
| Silver | primary | Silver | 95 | 0.0004 | false |
| Bread / Hardtack | final | Grain / Bread | 15 | 0.0070 | true |
| Mortar | final | Mortar | 16 | 0.0018 | false |
| Ale | final | Ale | 18 | 0.0035 | true |
| Pottery / Amphorae | final | Pottery | 18 | 0.0022 | false |
| Paper | final | Paper | 26 | 0.0012 | false |
| Olive Oil | final | Olive Oil | 28 | 0.0028 | false |
| Wine | final | Wine | 34 | 0.0030 | true |
| Wool Cloth | final | Wool Cloth | 36 | 0.0020 | true |
| Furniture & Hull Parts | final | Timber / Hull | 38 | 0.0018 | false |
| Iron Tools | final | Iron | 42 | 0.0015 | false |
| Linen Cloth / Sailcloth | final | Linen / Sailcloth | 44 | 0.0018 | true |
| Boots & Saddles | final | Leather | 48 | 0.0012 | false |
| Pots & Kettles | final | Copper | 54 | 0.0010 | false |
| Medicines & Salves | final | Medicines | 65 | 0.0009 | true |
| Cannons & Bells | final | Bronze | 140 | 0.0003 | false |
| Silk Cloth | final | Silk | 160 | 0.0004 | false |
| Silverware / Coins | final | Silver | 185 | 0.0003 | false |

### B. `data/workshops.json` (16 Unique Workshops + Shared Upgrade Table)
Default PP costs per unit crafted: `primary = 2 PP`, `final (1-step or secondary) = 4 PP`, `luxury (Apothecary, Mint, Cannon Foundry, Silk Weaver) = 6 PP`.
- **Mill:** Grain → Flour; Barley → Malt; Herbs → Dried Herbs
- **Smelter:** Iron Ore → Wrought Iron; Copper Ore → Copper; Silver Ore → Silver; Tin & Copper → Bronze
- **Sawmill:** Timber → Planks
- **Spinner:** Wool → Yarn; Flax → Linen Thread; Raw Silk → Silk Thread
- **Tannery:** Raw Hide → Leather; Leather → Boots & Saddles
- **Kiln:** Clay → Raw Vessels; Raw Vessels → Pottery / Amphorae; Limestone → Quicklime; Quicklime → Mortar
- **Presshouse:** Grapes → Must; Olives → Olive Oil; Linen Rags → Paper Pulp; Paper Pulp → Paper
- **Bakery:** Flour → Bread / Hardtack
- **Winery / Brewery:** Must → Wine; Malt → Ale
- **Smithy:** Wrought Iron → Iron Tools; Copper → Pots & Kettles
- **Carpenter / Shipyard:** Planks → Furniture & Hull Parts
- **Weaver:** Yarn → Wool Cloth; Linen Thread → Linen Cloth / Sailcloth
- **Apothecary:** Dried Herbs → Medicines & Salves *(Luxury)*
- **Mint:** Silver → Silverware / Coins *(Luxury)*
- **Cannon Foundry:** Bronze → Cannons & Bells *(Luxury)*
- **Silk Weaver:** Silk Thread → Silk Cloth *(Luxury)*

**Shared Upgrade Table:**
| Level | Production Quota (PP/turn) | Upgrade Cost (to reach level) |
| :---: | :---: | :---: |
| 1 | 20 | 0 (starting) |
| 2 | 35 | 400 |
| 3 | 55 | 900 |
| 4 | 80 | 1800 |
| 5 | 110 | 3200 |

### C. `data/cities.json` (8 Cities × 2 Unique Workshops, ~360 Raw Value/Turn Each)
All workshops start at Level 1. Give each city reasonable initial starting stocks (e.g., `round(BalanceCenter)` per item so Turn 1 doesn't trigger instant mass famine) and editable `(x, y)` coordinates on a `1280x720` map canvas.

| City | Pop | Wealth | Workshops | Local Raw Generation (Units/Turn) |
| :--- | :---: | :---: | :--- | :--- |
| Venice | 1400 | 800 | Carpenter / Shipyard, Mint | Silver Ore: 4, Olives: 18 |
| Genoa | 1200 | 700 | Smelter, Cannon Foundry | Tin & Copper: 9, Grain: 45 |
| Constantinople | 1500 | 850 | Silk Weaver, Apothecary | Raw Silk: 6, Barley: 30 |
| Alexandria | 1300 | 600 | Mill, Bakery | Grain: 45, Copper Ore: 13 |
| Barcelona | 1000 | 550 | Spinner, Weaver | Wool: 20, Raw Hide: 16 |
| Naples | 1100 | 550 | Presshouse, Winery / Brewery | Grapes: 26, Iron Ore: 18 |
| Tunis | 900 | 500 | Tannery, Kiln | Clay: 60, Flax: 12, Linen Rags: 20 |
| Ragusa | 800 | 450 | Sawmill, Smithy | Timber: 23, Herbs: 10, Limestone: 14 |

### D. `data/distances.json` (Symmetric Sea-Distance Matrix in km)
| | Venice | Genoa | Constantinople | Alexandria | Barcelona | Naples | Tunis | Ragusa |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Venice | 0 | 1100 | 1650 | 2150 | 1800 | 950 | 1250 | 550 |
| Genoa | 1100 | 0 | 2050 | 2400 | 750 | 550 | 900 | 1250 |
| Constantinople | 1650 | 2050 | 0 | 1350 | 2450 | 1450 | 1750 | 1150 |
| Alexandria | 2150 | 2400 | 1350 | 0 | 2750 | 1850 | 1700 | 1650 |
| Barcelona | 1800 | 750 | 2450 | 2750 | 0 | 1050 | 850 | 1950 |
| Naples | 950 | 550 | 1450 | 1850 | 1050 | 0 | 550 | 700 |
| Tunis | 1250 | 900 | 1750 | 1700 | 850 | 550 | 0 | 1150 |
| Ragusa | 550 | 1250 | 1150 | 1650 | 1950 | 700 | 1150 | 0 |

---

## 5. Exact Simulation Mechanics & Turn Loop

Each **Round**, shuffle the turn order of the 8 cities using the seeded RNG. For each city's turn:

1. **Recalculate Balance & Demand (all 50 items):**
   - `Swing = rng.uniform(1 - SWING_RANGE, 1 + SWING_RANGE)`
   - `BalanceCenter = Population * BaseBalance * TierMult[tier] * Swing`
   - `LowerBound = BALANCE_LOWER_MULT * BalanceCenter`
   - `UpperBound = BALANCE_UPPER_MULT * BalanceCenter`
   - `Demand = round(BalanceCenter)`

2. **Local Raw Generation & Tax Collection:**
   - Add city's native raw items to inventory.
   - `TaxIncome = round(Population * TAX_PER_POP)`; `Wealth += TaxIncome`.

3. **Compute Available Production Points (Shared Pool):**
   - `PP = floor(Population / PP_DIVISOR)` (if city failed to pay full upkeep last turn, multiply by `1 - UNPAID_UPKEEP_PP_PENALTY`).

4. **Pricing Formula (used in Buy & Sell):**
   - `LocalPrice(city, item) = BaseValue * clamp(BalanceCenter / max(1, Stock), PRICE_MIN_MULT, PRICE_MAX_MULT)`
   - `TransportMult(S, B) = 1 + (Distance[S][B] * K_DIST)`
   - `TxPrice(S, B, item) = max(1, round(((LocalPrice(S, item) + LocalPrice(B, item)) / 2) * TransportMult(S, B)))`
   - **Never mint coins during trade:** transfer exact `qty * TxPrice` from buyer wealth to seller wealth.

5. **Buy Phase (Prioritized):**
   Buy from other cities with `Stock > UpperBound`, sorted by lowest `TxPrice`:
   - **Tier 1 (Essential Goods):** Buy shortages (`Stock < LowerBound`) up to `ceil(LowerBound - Stock)`.
   - **Tier 2 (Workshop Inputs):** For inputs used by the city's 2 workshops, buy up to the amount needed to satisfy remaining workshop capacity (capped by `UpperBound - Stock` if desired, or input need for quota).
   - **Tier 3 (All Other Shortages):** Any other item with `Stock < LowerBound`, buy up to `ceil(LowerBound - Stock)`.

6. **Production Phase (Shared PP Pool, No Skipping):**
   - Do **NOT** skip abundant recipes. Repeat greedily while remaining city `PP > 0`:
     - Filter recipes across the city's workshops where: input stock ≥ 1, workshop remaining quota ≥ recipe PP cost, and city remaining `PP` ≥ recipe PP cost.
     - Score each craftable recipe:
       - `NeedFactor = max(NEED_FACTOR_FLOOR, (UpperBound[out] - Stock[out]) / max(1, BalanceCenter[out]))`
       - `ValueRatio = BaseValue[out] / max(1, BaseValue[in])`
       - `Priority = NeedFactor * ValueRatio`
     - Craft 1 unit (or batch up to limits) of the highest-priority recipe; deduct inputs, city `PP`, and workshop quota; increment output stock and production trackers.

7. **Sell Phase:**
   - For every item where `Stock > UpperBound`, excess is `floor(Stock - UpperBound)`.
   - Find buyer cities with `Stock < LowerBound` and `Wealth >= TxPrice`, sorted by highest `TxPrice`.
   - Transfer `qty = min(excess, buyerNeed, floor(buyerWealth / TxPrice))`.

8. **Consumption & Population Update:**
   - For **ALL 50 items**: `consumed = min(Stock, Demand)`, deduct from stock, record in global/city consumed trackers.
   - Essential Fulfillment Ratio: `Fulfillment = sum(consumed for essentials) / max(1, sum(demand for essentials))`
   - If `Fulfillment >= GROWTH_THRESHOLD`: `Population += max(1, round(Population * GROWTH_RATE))`
   - Else if `Fulfillment < SHRINK_THRESHOLD`: `Population -= max(1, round(Population * SHRINK_RATE))`
   - Clamp `Population` to `[POP_MIN, POP_MAX]`.

9. **Workshop Upkeep & End-of-Round Wealth Decay:**
   - `WorkshopUpkeep = sum(ws.level * WORKSHOP_UPKEEP_PER_LEVEL for ws in city.workshops)`
   - Pay upkeep from `Wealth`; if insufficient, pay down to `0` and set `unpaidUpkeepPenalty = true` for next turn.
   - Apply wealth decay: `Wealth = floor(Wealth * (1 - WEALTH_DECAY_RATE))`.

10. **Weighted Workshop Upgrade AI:**
    - Check if `Wealth - nextLevelCost >= TaxIncome * UPGRADE_BUFFER_TAX_MULTS` for at least one workshop below max level.
    - Step 1 (Raw Score per workshop `w`):
      - For each recipe `r` in `w`: `Abundance_r = Stock[in] / max(1, BalanceCenter[in])`, `AddedValue_r = BaseValue[out] - BaseValue[in]`.
      - `RawScore_w = average(Abundance_r * AddedValue_r)` across `w`'s recipes.
      - Normalize across upgradeable workshops into `P_init[w]` (if sum == 0, uniform split).
    - Step 2 (Level-Priority Weighting):
      - `Weighted_w = P_init[w] / (Level_w ** UPGRADE_LEVEL_ALPHA)`
      - Re-normalize into `P_final[w]`.
    - Roll using seeded `rng` against `P_final` to select one workshop; if affordable (keeping buffer), upgrade it and deduct cost.

---

## 6. Mode 1: CLI Runner (`cli.py`)
Command example:
```bash
python cli.py --name baseline_v1 --rounds 100 --seed 42
```
Generate inside `runs/<name>_<timestamp>/`:
1. `<name>_simulation.log` — Complete chronological event trace: round headers, shuffled turn order, turn-start city snapshots (wealth, pop, PP, workshop levels, key stocks), raw/tax inflows, Tier 1/2/3 buys, production batches, sells (buyer, qty, unit price, distance mult), consumption & fulfillment ratio, upkeep/decay, population delta, and upgrade AI step1%/step2%/roll/result.
2. `<name>_city_history.csv` — Per `(round, city)` stats.
3. `<name>_global_items.csv` — Per `(round, item)` global stock, produced, consumed, net delta, traded volume, avg tx price, `avgPrice / baseValue`.
4. `<name>_trades.csv` — Full trade ledger (`round, seller, buyer, item, qty, unit_tx_price, distance_km, transport_mult`).
5. `<name>_workshop_upgrades.csv` — Every upgrade (`round, city, workshop, old_level, new_level, cost, step1_pct, step2_pct`).
6. `<name>_summary_report.md` — Turn 1 vs Final Turn summary tables (wealth, pop, fulfillment, dead/zero-stock items, most/least traded items).
7. `<name>_history.json` — Full round-by-round snapshot file loadable by the Web UI.
8. `charts/*.png` (via `matplotlib`):
   - `wealth_over_time.png` (line chart per city)
   - `population_over_time.png` (line chart per city)
   - `fulfillment_heatmap.png` (Cities × Rounds heatmap)
   - `global_stock_trends.png` (grouped/faceted Raw, Primary, Final global stock)
   - `prod_vs_cons_final.png` (grouped bar chart: cumulative produced vs consumed for Final Products)
   - `price_ratio_heatmap.png` (Items × sampled Rounds of `avgTxPrice / baseValue`)
   - `trade_volume_matrix.png` (8×8 Seller→Buyer coin/volume heatmap)
   - `workshop_levels_timeline.png` (step chart of workshop levels over time per city)

---

## 7. Mode 2: Web UI (`web.py`)
- Fixed **`1280x720`** Mediterranean map layout (Google Maps-style floating overlay, **no panning/zooming**).
- Apply `assets/map.png` as the background canvas, `assets/ui_box.png` via CSS `border-image` (9-slice scaling) for floating panels/cards/bars, and `assets/font.ttf` via `@font-face`.
- **Top Control Bar:** Inputs for `Simulation Name`, `Rounds`, and `Seed` + **Run Simulation** button (plus a dropdown to load any saved `*_history.json` from `runs/`).
- **Bottom Playback Bar (Not live streaming — full snapshot stepping):**
  - `|< Start`, `< Prev`, `Round Slider (0..N)`, `Next >`, `End >|`
  - Toggle button for **Trade Route Overlay** (curved SVG lines between cities for the selected round's trades, thickness scaled by coin value).
- **City Pins & Clickable City Sidebar:**
  - Cities placed using `(x, y)` coordinates from `data/cities.json`.
  - Clicking a city opens a detail sidebar displaying Wealth, Population, PP used/available, Essential Fulfillment bar, Workshop cards (level, quota, upkeep, last upgrade percentages), Inventory table color-coded (`Red` = `< 0.9x`, `Green` = in balance, `Gold` = `> 1.3x`), and that round's city event log.
- **Collapsible Global Economy Sidebar:**
  - Toggle open/closed button. Displays for the current round: Global Stock, Produced This Round, Consumed This Round, Cumulative Produced/Consumed, and Avg Price vs BaseValue across all 50 items, with `All / Raw / Primary / Final` filter tabs.

---

Build the complete project, verify it runs cleanly with `python cli.py --name smoke_test --rounds 30 --seed 42`, and confirm all CSVs, logs, charts, and the Web UI work properly.