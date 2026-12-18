"""Shared deterministic simulation engine for the CLI and web UI."""

from __future__ import annotations

import json
import math
import random
import re
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", normalized).strip("_-").lower()
    if not slug:
        raise ValueError("Simulation name must contain at least one letter or number.")
    return slug[:80]


def load_config(path: Path | None = None) -> dict[str, float]:
    config_path = path or (ROOT / ".vars")
    if not config_path.is_file():
        config_path = ROOT / ".vars.example"
    values: dict[str, float] = {}
    with config_path.open(encoding="utf-8") as source:
        for line_number, raw in enumerate(source, 1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            if "=" not in line:
                raise ValueError(f"Invalid config entry on line {line_number}: expected KEY=VALUE")
            key, raw_value = (part.strip() for part in line.split("=", 1))
            try:
                values[key] = float(raw_value)
            except ValueError as exc:
                raise ValueError(f"Invalid numeric value for {key} on line {line_number}") from exc
    return values


def load_data(data_dir: Path = ROOT / "data") -> dict[str, Any]:
    def read_json(filename: str) -> Any:
        with (data_dir / filename).open(encoding="utf-8") as source:
            return json.load(source)

    items = read_json("items.json")
    workshops = read_json("workshops.json")
    cities = read_json("cities.json")
    distances = read_json("distances.json")
    if len(items) != 50 or len({item["name"] for item in items}) != 50:
        raise ValueError("data/items.json must contain exactly 50 unique items.")
    city_names = {city["name"] for city in cities}
    if len(cities) != 8:
        raise ValueError("data/cities.json must contain exactly 8 cities.")
    for city in cities:
        for name in city["workshops"]:
            if name not in {workshop["name"] for workshop in workshops["workshops"]}:
                raise ValueError(f"Unknown workshop {name!r} in city {city['name']}.")
    for source in city_names:
        for destination in city_names:
            if distances[source][destination] != distances[destination][source]:
                raise ValueError(f"Distance matrix is not symmetric for {source}, {destination}.")
    known_items = {item["name"] for item in items}
    for workshop in workshops["workshops"]:
        for input_name, output_name, _ in workshop["recipes"]:
            if input_name not in known_items or output_name not in known_items:
                raise ValueError(f"Unknown item in {workshop['name']} recipe.")
    return {
        "items": items,
        "workshops": workshops["workshops"],
        "upgrade_levels": workshops["upgradeLevels"],
        "cities": cities,
        "distances": distances,
    }


class Simulation:
    def __init__(
        self,
        name: str,
        rounds: int,
        seed: int,
        config_path: Path | None = None,
        data_dir: Path = ROOT / "data",
        essential_demand_target: bool = False,
    ):
        if rounds <= 0:
            raise ValueError("rounds must be greater than zero.")
        self.name = slugify(name)
        self.rounds = rounds
        self.seed = seed
        self.essential_demand_target = essential_demand_target
        self.rng = random.Random(seed)
        self.config = load_config(config_path)
        multipliers = {}
        for key in ("RAW_GENERATION_MULT", "WORKSHOP_BATCH_SIZE"):
            value = self.config.get(key, 1)
            if not math.isfinite(value) or value < 1 or not float(value).is_integer():
                raise ValueError(f"{key} must be a positive integer.")
            multipliers[key] = int(value)
        self.raw_generation_mult = multipliers["RAW_GENERATION_MULT"]
        self.workshop_batch_size = multipliers["WORKSHOP_BATCH_SIZE"]
        self.data = load_data(data_dir)
        self.items = self.data["items"]
        self.item_by_name = {item["name"]: item for item in self.items}
        self.workshop_by_name = {w["name"]: w for w in self.data["workshops"]}
        self.levels = {row["level"]: row for row in self.data["upgrade_levels"]}
        self.tier_multipliers = {
            "raw": self.config["TIER_MULT_RAW"],
            "primary": self.config["TIER_MULT_PRIMARY"],
            "final": self.config["TIER_MULT_FINAL"],
        }
        self.cities: dict[str, dict[str, Any]] = {}
        self.snapshots: list[dict[str, Any]] = []
        self.trades: list[dict[str, Any]] = []
        self.upgrades: list[dict[str, Any]] = []
        self.logs: list[str] = []
        self.city_history: list[dict[str, Any]] = []
        self.city_item_history: list[dict[str, Any]] = []
        self.essential_purchase_attempts: list[dict[str, Any]] = []
        self.global_history: list[dict[str, Any]] = []
        self._initialize_cities()

    def _initialize_cities(self) -> None:
        for raw in self.data["cities"]:
            population = int(raw["population"])
            stocks = {
                item["name"]: max(
                    0,
                    round(
                        population
                        * item["baseBalance"]
                        * self.tier_multipliers[item["tier"]]
                    ),
                )
                for item in self.items
            }
            self.cities[raw["name"]] = {
                **raw,
                "population": population,
                "wealth": int(raw["wealth"]),
                "stocks": stocks,
                "levels": {workshop: 1 for workshop in raw["workshops"]},
                "unpaid_upkeep": False,
                "last_upgrade": None,
                "last_fulfillment": 0.0,
            }

    def _say(self, message: str) -> None:
        self.logs.append(message)

    def _center(self, city_name: str, item_name: str) -> float:
        city = self.cities[city_name]
        item = self.item_by_name[item_name]
        return (
            city["population"]
            * item["baseBalance"]
            * self.tier_multipliers[item["tier"]]
            * self.swing[city_name][item_name]
        )

    def _price(self, seller: str, buyer: str, item_name: str) -> tuple[int, float]:
        item = self.item_by_name[item_name]
        source_stock = max(1, self.cities[seller]["stocks"][item_name])
        buyer_stock = max(1, self.cities[buyer]["stocks"][item_name])
        low = self.config["PRICE_MIN_MULT"]
        high = self.config["PRICE_MAX_MULT"]
        source_mult = min(high, max(low, self._center(seller, item_name) / source_stock))
        buyer_mult = min(high, max(low, self._center(buyer, item_name) / buyer_stock))
        source_price = item["baseValue"] * source_mult
        buyer_price = item["baseValue"] * buyer_mult
        distance = self.data["distances"][seller][buyer]
        transport = 1 + distance * self.config["K_DIST"]
        return max(1, round(((source_price + buyer_price) / 2) * transport)), transport

    def _trade(self, round_number: int, seller: str, buyer: str, item_name: str, qty: int) -> int:
        if qty <= 0:
            return 0
        unit_price, transport = self._price(seller, buyer, item_name)
        affordable = self.cities[buyer]["wealth"] // unit_price
        qty = min(qty, affordable, self.cities[seller]["stocks"][item_name])
        if qty <= 0:
            return 0
        total = qty * unit_price
        self.cities[seller]["stocks"][item_name] -= qty
        self.cities[buyer]["stocks"][item_name] += qty
        self.cities[buyer]["wealth"] -= total
        self.cities[seller]["wealth"] += total
        trade = {
            "round": round_number,
            "seller": seller,
            "buyer": buyer,
            "item": item_name,
            "qty": qty,
            "unit_tx_price": unit_price,
            "distance_km": self.data["distances"][seller][buyer],
            "transport_mult": round(transport, 6),
        }
        self.trades.append(trade)
        self.round_trade_volume[item_name] += qty
        self.round_trade_value[item_name] += unit_price * qty
        self.round_trade_count[item_name] += qty
        self._say(
            f"  TRADE {seller} -> {buyer}: {qty} {item_name} @ {unit_price} "
            f"(distance={trade['distance_km']}km, transport={transport:.3f})"
        )
        return qty

    def _seller_order(self, buyer: str, item_name: str) -> list[tuple[int, str]]:
        candidates = []
        for seller, city in self.cities.items():
            if seller == buyer or city["stocks"][item_name] <= self.bounds[seller][item_name]["upper"]:
                continue
            price, _ = self._price(seller, buyer, item_name)
            candidates.append((price, seller))
        return sorted(candidates)

    def _buy_phase(
        self, round_number: int, city_name: str, pp: int, quotas: dict[str, int],
        demands: dict[str, int],
    ) -> None:
        city = self.cities[city_name]
        essentials = [item["name"] for item in self.items if item["isEssential"]]
        workshop_inputs: dict[str, int] = defaultdict(int)
        for workshop_name in city["workshops"]:
            workshop = self.workshop_by_name[workshop_name]
            for input_name, _, cost in workshop["recipes"]:
                workshop_inputs[input_name] += min(
                    quotas[workshop_name] // cost,
                    pp // cost,
                ) * self.workshop_batch_size
        for tier, item_names in (
            (1, essentials),
            (2, list(workshop_inputs)),
            (3, [item["name"] for item in self.items if item["name"] not in essentials]),
        ):
            for item_name in item_names:
                stock = city["stocks"][item_name]
                lower = self.bounds[city_name][item_name]["lower"]
                upper = self.bounds[city_name][item_name]["upper"]
                if tier == 2:
                    requested = max(0, workshop_inputs[item_name] - stock)
                    requested = min(requested, max(0, math.ceil(upper - stock)))
                elif tier == 1 and self.essential_demand_target:
                    requested = max(0, demands[item_name] - stock)
                else:
                    requested = max(0, math.ceil(lower - stock))
                for _, seller in self._seller_order(city_name, item_name):
                    seller_excess = max(
                        0,
                        math.floor(
                            self.cities[seller]["stocks"][item_name]
                            - self.bounds[seller][item_name]["upper"]
                        ),
                    )
                    offered = min(requested, seller_excess)
                    if tier == 1 and offered > 0:
                        unit_price, _ = self._price(seller, city_name, item_name)
                        wealth = city["wealth"]
                        affordable = wealth // unit_price
                    bought = self._trade(round_number, seller, city_name, item_name, offered)
                    if tier == 1 and offered > 0:
                        self.essential_purchase_attempts.append({
                            "round": round_number,
                            "buyer": city_name,
                            "seller": seller,
                            "item": item_name,
                            "offered": offered,
                            "unit_price": unit_price,
                            "buyer_wealth": wealth,
                            "affordable": affordable,
                            "purchased": bought,
                        })
                    if bought:
                        self._say(f"  BUY T{tier} {city_name}: {bought} {item_name} from {seller}")
                        requested -= bought
                    if requested <= 0:
                        break

    def _production_phase(
        self, round_number: int, city_name: str, pp: int, quotas: dict[str, int],
        recipe_inputs: dict[str, int] | None = None,
        recipe_outputs: dict[str, int] | None = None,
    ) -> int:
        city = self.cities[city_name]
        used = 0
        while pp >= 2:
            best: tuple[float, str, str, str, int] | None = None
            for workshop_name in city["workshops"]:
                if quotas[workshop_name] <= 0:
                    continue
                workshop = self.workshop_by_name[workshop_name]
                for input_name, output_name, cost in workshop["recipes"]:
                    if (
                        pp < cost
                        or quotas[workshop_name] < cost
                        or city["stocks"][input_name] < 1
                    ):
                        continue
                    center = max(1, self._center(city_name, output_name))
                    need = max(
                        self.config["NEED_FACTOR_FLOOR"],
                        (self.bounds[city_name][output_name]["upper"]
                         - city["stocks"][output_name]) / center,
                    )
                    value_ratio = self.item_by_name[output_name]["baseValue"] / max(
                        1, self.item_by_name[input_name]["baseValue"]
                    )
                    score = need * value_ratio
                    if best is None or score > best[0]:
                        best = (score, workshop_name, input_name, output_name, cost)
            if best is None:
                break
            score, workshop_name, input_name, output_name, cost = best
            qty = min(self.workshop_batch_size, city["stocks"][input_name])
            city["stocks"][input_name] -= qty
            city["stocks"][output_name] += qty
            pp -= cost
            used += cost
            quotas[workshop_name] -= cost
            self.round_produced[output_name] += qty
            if recipe_inputs is not None:
                recipe_inputs[input_name] = recipe_inputs.get(input_name, 0) + qty
            if recipe_outputs is not None:
                recipe_outputs[output_name] = recipe_outputs.get(output_name, 0) + qty
            self._say(
                f"  PRODUCE {city_name}: {workshop_name} crafted {qty} {output_name} "
                f"from {input_name} (priority={score:.4f}, PP={cost})"
            )
        return used

    def _sell_phase(
        self, round_number: int, seller_name: str, demands: dict[str, dict[str, int]]
    ) -> None:
        seller = self.cities[seller_name]
        for item in self.items:
            item_name = item["name"]
            excess = max(
                0,
                math.floor(
                    seller["stocks"][item_name]
                    - self.bounds[seller_name][item_name]["upper"]
                ),
            )
            if not excess:
                continue
            buyers: list[tuple[int, str]] = []
            for buyer, city in self.cities.items():
                target = (
                    demands[buyer][item_name]
                    if self.essential_demand_target and item["isEssential"]
                    else self.bounds[buyer][item_name]["lower"]
                )
                if buyer == seller_name or city["stocks"][item_name] >= target:
                    continue
                price, _ = self._price(seller_name, buyer, item_name)
                if city["wealth"] >= price:
                    buyers.append((price, buyer))
            for _, buyer in sorted(buyers, reverse=True):
                target = (
                    demands[buyer][item_name]
                    if self.essential_demand_target and item["isEssential"]
                    else self.bounds[buyer][item_name]["lower"]
                )
                need = max(
                    0,
                    math.ceil(target - self.cities[buyer]["stocks"][item_name]),
                )
                sold = self._trade(
                    round_number, seller_name, buyer, item_name, min(excess, need)
                )
                excess -= sold
                if sold:
                    self._say(f"  SELL {seller_name}: {sold} {item_name} to {buyer}")
                if excess <= 0:
                    break

    def _upgrade(self, round_number: int, city_name: str, tax_income: int) -> None:
        city = self.cities[city_name]
        eligible: list[tuple[str, int, float]] = []
        max_level = max(self.levels)
        buffer = tax_income * self.config["UPGRADE_BUFFER_TAX_MULTS"]
        for workshop_name in city["workshops"]:
            level = city["levels"][workshop_name]
            if level >= max_level:
                continue
            cost = int(self.levels[level + 1]["cost"])
            if city["wealth"] - cost < buffer:
                continue
            recipe_scores = []
            for input_name, output_name, _ in self.workshop_by_name[workshop_name]["recipes"]:
                abundance = city["stocks"][input_name] / max(1, self._center(city_name, input_name))
                added_value = (
                    self.item_by_name[output_name]["baseValue"]
                    - self.item_by_name[input_name]["baseValue"]
                )
                recipe_scores.append(abundance * added_value)
            raw_score = sum(recipe_scores) / max(1, len(recipe_scores))
            eligible.append((workshop_name, cost, raw_score))
        if not eligible:
            self._say(f"  UPGRADE {city_name}: none affordable with reserve buffer")
            return
        total = sum(row[2] for row in eligible)
        initial = [row[2] / total for row in eligible] if total > 0 else [
            1 / len(eligible)
        ] * len(eligible)
        weighted = [
            probability
            / (city["levels"][row[0]] ** self.config["UPGRADE_LEVEL_ALPHA"])
            for row, probability in zip(eligible, initial)
        ]
        weighted_total = sum(weighted)
        final = [value / weighted_total for value in weighted]
        roll = self.rng.random()
        selected_index = len(eligible) - 1
        cumulative = 0.0
        for index, probability in enumerate(final):
            cumulative += probability
            if roll < cumulative:
                selected_index = index
                break
        workshop_name, cost, _ = eligible[selected_index]
        step1 = initial[selected_index]
        step2 = final[selected_index]
        self._say(
            f"  UPGRADE AI {city_name}: "
            + ", ".join(
                f"{row[0]} step1={first:.1%} step2={last:.1%}"
                for row, first, last in zip(eligible, initial, final)
            )
            + f"; roll={roll:.5f} -> {workshop_name}"
        )
        old_level = city["levels"][workshop_name]
        city["levels"][workshop_name] += 1
        city["wealth"] -= cost
        upgrade = {
            "round": round_number,
            "city": city_name,
            "workshop": workshop_name,
            "old_level": old_level,
            "new_level": old_level + 1,
            "cost": cost,
            "step1_pct": round(step1 * 100, 4),
            "step2_pct": round(step2 * 100, 4),
        }
        self.upgrades.append(upgrade)
        city["last_upgrade"] = upgrade
        self._say(f"  UPGRADED {workshop_name} to level {old_level + 1} for {cost} coins")

    def _snapshot_city(self, name: str, pp_available: int, pp_used: int) -> dict[str, Any]:
        city = self.cities[name]
        quotas = {
            workshop: self.levels[level]["quota"]
            for workshop, level in city["levels"].items()
        }
        return {
            "name": name,
            "population": city["population"],
            "wealth": city["wealth"],
            "pp_available": pp_available,
            "pp_used": pp_used,
            "fulfillment": round(city["last_fulfillment"], 6),
            "workshops": [
                {
                    "name": workshop,
                    "level": city["levels"][workshop],
                    "quota": quotas[workshop],
                    "upkeep": city["levels"][workshop]
                    * self.config["WORKSHOP_UPKEEP_PER_LEVEL"],
                    "last_upgrade": city["last_upgrade"]
                    if city["last_upgrade"]
                    and city["last_upgrade"]["workshop"] == workshop
                    else None,
                }
                for workshop in city["workshops"]
            ],
            "stocks": dict(city["stocks"]),
        }

    def run(self) -> dict[str, Any]:
        for round_number in range(1, self.rounds + 1):
            self.round_produced = defaultdict(int)
            self.round_consumed = defaultdict(int)
            self.round_trade_volume = defaultdict(int)
            self.round_trade_value = defaultdict(int)
            self.round_trade_count = defaultdict(int)
            self.swing: dict[str, dict[str, float]] = {}
            self.bounds: dict[str, dict[str, dict[str, float]]] = {}
            demands: dict[str, dict[str, int]] = {}
            for city_name, city in self.cities.items():
                self.swing[city_name] = {}
                self.bounds[city_name] = {}
                demands[city_name] = {}
                for item in self.items:
                    item_name = item["name"]
                    swing = self.rng.uniform(
                        1 - self.config["SWING_RANGE"], 1 + self.config["SWING_RANGE"]
                    )
                    center = (
                        city["population"]
                        * item["baseBalance"]
                        * self.tier_multipliers[item["tier"]]
                        * swing
                    )
                    self.swing[city_name][item_name] = swing
                    self.bounds[city_name][item_name] = {
                        "lower": self.config["BALANCE_LOWER_MULT"] * center,
                        "upper": self.config["BALANCE_UPPER_MULT"] * center,
                    }
                    demands[city_name][item_name] = round(center)
            turn_order = list(self.cities)
            self.rng.shuffle(turn_order)
            self._say(f"\n===== ROUND {round_number} =====")
            self._say(f"Turn order: {', '.join(turn_order)}")
            round_city_stats: dict[str, dict[str, Any]] = {}
            for city_name in turn_order:
                city = self.cities[city_name]
                event_start = len(self.logs)
                population_at_turn_start = city["population"]
                self._say(
                    f"\nTURN {city_name}: wealth={city['wealth']} population={city['population']} "
                    f"workshops={city['levels']}"
                )
                pp_available = math.floor(city["population"] / self.config["PP_DIVISOR"])
                if city["unpaid_upkeep"]:
                    pp_available = math.floor(
                        pp_available * (1 - self.config["UNPAID_UPKEEP_PP_PENALTY"])
                    )
                    self._say(f"  PP penalty applied: {pp_available} available")
                key_items = {
                    item["name"] for item in self.items if item["isEssential"]
                } | set(city["rawGeneration"])
                for workshop_name in city["workshops"]:
                    key_items.update(
                        recipe[0]
                        for recipe in self.workshop_by_name[workshop_name]["recipes"]
                    )
                key_stock_summary = ", ".join(
                    f"{item['name']}={city['stocks'][item['name']]}"
                    for item in self.items
                    if item["name"] in key_items
                )
                self._say(
                    f"  TURN START SNAPSHOT: PP={pp_available}; "
                    f"key stocks: {key_stock_summary}"
                )
                for item_name, qty in city["rawGeneration"].items():
                    qty *= self.raw_generation_mult
                    city["stocks"][item_name] += qty
                    self.round_produced[item_name] += qty
                    self._say(f"  RAW {city_name}: +{qty} {item_name}")
                tax_income = round(city["population"] * self.config["TAX_PER_POP"])
                city["wealth"] += tax_income
                self._say(f"  TAX {city_name}: +{tax_income}")
                quotas = {
                    workshop: self.levels[level]["quota"]
                    for workshop, level in city["levels"].items()
                }
                self._buy_phase(round_number, city_name, pp_available, quotas, demands[city_name])
                recipe_inputs: dict[str, int] = defaultdict(int)
                recipe_outputs: dict[str, int] = defaultdict(int)
                pp_used = self._production_phase(
                    round_number, city_name, pp_available, quotas, recipe_inputs, recipe_outputs
                )
                self._sell_phase(round_number, city_name, demands)
                essential_demand = 0
                essential_consumed = 0
                consumed_total = 0
                household_consumption = {}
                for item in self.items:
                    item_name = item["name"]
                    consumed = min(city["stocks"][item_name], demands[city_name][item_name])
                    city["stocks"][item_name] -= consumed
                    self.round_consumed[item_name] += consumed
                    household_consumption[item_name] = consumed
                    consumed_total += consumed
                    if item["isEssential"]:
                        essential_demand += demands[city_name][item_name]
                        essential_consumed += consumed
                fulfillment = essential_consumed / max(1, essential_demand)
                city["last_fulfillment"] = fulfillment
                old_population = city["population"]
                if fulfillment >= self.config["GROWTH_THRESHOLD"]:
                    city["population"] += max(
                        1, round(city["population"] * self.config["GROWTH_RATE"])
                    )
                elif fulfillment < self.config["SHRINK_THRESHOLD"]:
                    city["population"] -= max(
                        1, round(city["population"] * self.config["SHRINK_RATE"])
                    )
                city["population"] = min(
                    int(self.config["POP_MAX"]),
                    max(int(self.config["POP_MIN"]), city["population"]),
                )
                population_delta = city["population"] - old_population
                self._say(
                    f"  CONSUMED {city_name}: {consumed_total} total; "
                    f"essential fulfillment={fulfillment:.1%}"
                )
                self._say(
                    f"  POPULATION {city_name}: {old_population} -> {city['population']} "
                    f"({population_delta:+d})"
                )
                upkeep = sum(
                    level * self.config["WORKSHOP_UPKEEP_PER_LEVEL"]
                    for level in city["levels"].values()
                )
                paid = min(city["wealth"], upkeep)
                city["wealth"] -= paid
                city["unpaid_upkeep"] = paid < upkeep
                before_decay = city["wealth"]
                city["wealth"] = math.floor(
                    city["wealth"] * (1 - self.config["WEALTH_DECAY_RATE"])
                )
                self._say(
                    f"  UPKEEP {city_name}: due={upkeep:.0f} paid={paid}; "
                    f"unpaid={city['unpaid_upkeep']}; decay {before_decay}->{city['wealth']}"
                )
                self._upgrade(round_number, city_name, tax_income)
                round_city_stats[city_name] = {
                    "wealth": city["wealth"],
                    "population": city["population"],
                    "fulfillment": fulfillment,
                    "pp_available": pp_available,
                    "pp_used": pp_used,
                    "population_delta": population_delta,
                    "consumed": consumed_total,
                    "workshop_levels": dict(city["levels"]),
                    "stocks": dict(city["stocks"]),
                    "events": self.logs[event_start:],
                    "population_at_turn_start": population_at_turn_start,
                    "household_consumption": household_consumption,
                    "recipe_inputs": recipe_inputs,
                    "recipe_outputs": recipe_outputs,
                }
            global_items = {}
            for item in self.items:
                item_name = item["name"]
                global_stock = sum(
                    city["stocks"][item_name] for city in self.cities.values()
                )
                global_items[item_name] = {
                    "stock": global_stock,
                    "produced": self.round_produced[item_name],
                    "consumed": self.round_consumed[item_name],
                    "traded": self.round_trade_volume[item_name],
                    "avg_tx_price": (
                        self.round_trade_value[item_name] / self.round_trade_count[item_name]
                        if self.round_trade_count[item_name]
                        else None
                    ),
                }
                self.global_history.append(
                    {
                        "round": round_number,
                        "item": item_name,
                        **global_items[item_name],
                        "price_ratio": (
                            global_items[item_name]["avg_tx_price"] / item["baseValue"]
                            if global_items[item_name]["avg_tx_price"] is not None
                            else None
                        ),
                    }
                )
            round_cities = {
                name: self._snapshot_city(
                    name,
                    round_city_stats[name]["pp_available"],
                    round_city_stats[name]["pp_used"],
                )
                for name in self.cities
            }
            for name, city_snapshot in round_cities.items():
                city_snapshot["events"] = round_city_stats[name]["events"]
                city_snapshot["balance_centers"] = {
                    item["name"]: (
                        round_city_stats[name]["population_at_turn_start"]
                        * item["baseBalance"]
                        * self.tier_multipliers[item["tier"]]
                        * self.swing[name][item["name"]]
                    )
                    for item in self.items
                }
            self.snapshots.append(
                {
                    "round": round_number,
                    "turn_order": turn_order,
                    "cities": round_cities,
                    "global_items": global_items,
                    "trades": [trade for trade in self.trades if trade["round"] == round_number],
                }
            )
            for name in self.cities:
                stat = round_city_stats[name]
                for item in self.items:
                    item_name = item["name"]
                    demand = demands[name][item_name]
                    consumed = stat["household_consumption"][item_name]
                    self.city_item_history.append({
                        "round": round_number,
                        "city": name,
                        "item": item_name,
                        "demand": demand,
                        "household_consumed": consumed,
                        "unmet_demand": demand - consumed,
                        "recipe_input_consumed": stat["recipe_inputs"].get(item_name, 0),
                        "recipe_output": stat["recipe_outputs"].get(item_name, 0),
                        "raw_generated": (
                            self.cities[name]["rawGeneration"].get(item_name, 0)
                            * self.raw_generation_mult
                        ),
                        "end_of_round_stock": round_cities[name]["stocks"][item_name],
                    })
                self.city_history.append(
                    {
                        "round": round_number,
                        "city": name,
                        **{key: stat[key] for key in (
                            "wealth", "population", "fulfillment", "pp_available",
                            "pp_used", "population_delta", "consumed",
                        )},
                        "workshop_levels": json.dumps(stat["workshop_levels"], sort_keys=True),
                    }
                )
        return {
            "name": self.name,
            "seed": self.seed,
            "rounds": self.rounds,
            "items": self.items,
            "cities": self.data["cities"],
            "snapshots": self.snapshots,
            "trades": self.trades,
            "upgrades": self.upgrades,
            "city_history": self.city_history,
            "city_item_history": self.city_item_history,
            "essential_purchase_attempts": self.essential_purchase_attempts,
            "global_history": self.global_history,
            "logs": self.logs,
            "config": self.config,
            "essential_demand_target": self.essential_demand_target,
        }


def run_simulation(name: str, rounds: int, seed: int) -> dict[str, Any]:
    return Simulation(name, rounds, seed).run()
