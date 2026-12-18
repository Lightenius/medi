#!/usr/bin/env python3
"""Run the simulation and export logs, tables, history, and charts."""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from engine import ROOT, Simulation


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _chart_exports(result: dict[str, Any], chart_dir: Path) -> None:
    chart_dir.mkdir(parents=True, exist_ok=True)
    cities = [city["name"] for city in result["cities"]]
    city_rows = result["city_history"]
    rounds = list(range(1, result["rounds"] + 1))

    def line_chart(field: str, title: str, ylabel: str, filename: str) -> None:
        fig, ax = plt.subplots(figsize=(11, 5.5))
        for city in cities:
            data = [row[field] for row in city_rows if row["city"] == city]
            ax.plot(rounds, data, label=city, linewidth=1.6)
        ax.set(title=title, xlabel="Round", ylabel=ylabel)
        ax.grid(alpha=0.25)
        ax.legend(ncol=4, fontsize=8)
        fig.tight_layout()
        fig.savefig(chart_dir / f"{result['name']}_{filename}", dpi=130)
        plt.close(fig)

    line_chart("wealth", "City Wealth Over Time", "Coins", "wealth_over_time.png")
    line_chart("population", "City Population Over Time", "Population", "population_over_time.png")

    fulfillment = np.array([
        [next(row["fulfillment"] for row in city_rows if row["city"] == city and row["round"] == r)
         for r in rounds]
        for city in cities
    ])
    fig, ax = plt.subplots(figsize=(12, 4.5))
    image = ax.imshow(fulfillment, aspect="auto", interpolation="nearest", vmin=0, vmax=1, cmap="RdYlGn")
    ax.set(title="Essential Fulfillment", xlabel="Round", ylabel="City")
    ax.set_yticks(range(len(cities)), cities)
    tick_rounds = np.linspace(0, len(rounds) - 1, min(10, len(rounds)), dtype=int)
    ax.set_xticks(tick_rounds, [str(rounds[index]) for index in tick_rounds])
    fig.colorbar(image, ax=ax, label="Fulfillment")
    fig.tight_layout()
    fig.savefig(chart_dir / f"{result['name']}_fulfillment_heatmap.png", dpi=130)
    plt.close(fig)

    global_by_round: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for row in result["global_history"]:
        global_by_round[row["round"]].append(row)
    fig, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True)
    for ax, tier in zip(axes, ("raw", "primary", "final")):
        for item in result["items"]:
            if item["tier"] != tier:
                continue
            values = [
                next(row["stock"] for row in global_by_round[r] if row["item"] == item["name"])
                for r in rounds
            ]
            ax.plot(rounds, values, label=item["name"], linewidth=1)
        ax.set_ylabel(f"{tier.title()} stock")
        ax.grid(alpha=0.2)
    axes[0].set_title("Global Stock Trends")
    axes[-1].set_xlabel("Round")
    axes[0].legend(ncol=5, fontsize=6)
    fig.tight_layout()
    fig.savefig(chart_dir / f"{result['name']}_global_stock_trends.png", dpi=130)
    plt.close(fig)

    final_items = [item["name"] for item in result["items"] if item["tier"] == "final"]
    produced = defaultdict(int)
    consumed = defaultdict(int)
    for row in result["global_history"]:
        produced[row["item"]] += row["produced"]
        consumed[row["item"]] += row["consumed"]
    x = np.arange(len(final_items))
    fig, ax = plt.subplots(figsize=(14, 5.5))
    ax.bar(x - 0.2, [produced[name] for name in final_items], 0.4, label="Produced")
    ax.bar(x + 0.2, [consumed[name] for name in final_items], 0.4, label="Consumed")
    ax.set(title="Final Products: Cumulative Production vs Consumption", ylabel="Units")
    ax.set_xticks(x, final_items, rotation=60, ha="right", fontsize=8)
    ax.legend()
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    fig.savefig(chart_dir / f"{result['name']}_prod_vs_cons_final.png", dpi=130)
    plt.close(fig)

    selected_rounds = sorted(set(
        int(round(value))
        for value in np.linspace(1, result["rounds"], min(20, result["rounds"]))
    ))
    item_names = [item["name"] for item in result["items"]]
    ratios = np.full((len(item_names), len(selected_rounds)), np.nan)
    for item_index, item_name in enumerate(item_names):
        for round_index, round_number in enumerate(selected_rounds):
            row = next(
                row for row in result["global_history"]
                if row["item"] == item_name and row["round"] == round_number
            )
            if row["price_ratio"] is not None:
                ratios[item_index, round_index] = row["price_ratio"]
    fig, ax = plt.subplots(figsize=(13, 9))
    image = ax.imshow(ratios, aspect="auto", interpolation="nearest", cmap="coolwarm", vmin=0.5, vmax=2.5)
    ax.set(title="Average Transaction Price / Base Value", xlabel="Sampled round", ylabel="Item")
    ax.set_yticks(range(len(item_names)), item_names, fontsize=7)
    ax.set_xticks(range(len(selected_rounds)), selected_rounds)
    fig.colorbar(image, ax=ax, label="Price ratio")
    fig.tight_layout()
    fig.savefig(chart_dir / f"{result['name']}_price_ratio_heatmap.png", dpi=130)
    plt.close(fig)

    coin_matrix = np.zeros((len(cities), len(cities)))
    city_index = {city: index for index, city in enumerate(cities)}
    for trade in result["trades"]:
        coin_matrix[city_index[trade["seller"]], city_index[trade["buyer"]]] += (
            trade["qty"] * trade["unit_tx_price"]
        )
    fig, ax = plt.subplots(figsize=(7, 6))
    image = ax.imshow(coin_matrix, cmap="Blues")
    ax.set(title="Trade Value: Seller → Buyer", xlabel="Buyer", ylabel="Seller")
    ax.set_xticks(range(len(cities)), cities, rotation=45, ha="right")
    ax.set_yticks(range(len(cities)), cities)
    fig.colorbar(image, ax=ax, label="Coins transferred")
    fig.tight_layout()
    fig.savefig(chart_dir / f"{result['name']}_trade_volume_matrix.png", dpi=130)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(12, 7))
    history_lookup = {
        (row["round"], row["city"]): json.loads(row["workshop_levels"])
        for row in city_rows
    }
    for city in cities:
        for workshop in result["cities"][city_index[city]]["workshops"]:
            values = [
                history_lookup[(round_number, city)][workshop]
                for round_number in rounds
            ]
            ax.step(rounds, values, where="post", label=f"{city} — {workshop}", linewidth=1.2)
    ax.set(title="Workshop Levels", xlabel="Round", ylabel="Level")
    ax.set_yticks(range(1, 6))
    ax.grid(alpha=0.2)
    ax.legend(ncol=3, fontsize=6)
    fig.tight_layout()
    fig.savefig(chart_dir / f"{result['name']}_workshop_levels_timeline.png", dpi=130)
    plt.close(fig)


def _summary_report(result: dict[str, Any], path: Path) -> None:
    cities = [city["name"] for city in result["cities"]]
    city_rows = result["city_history"]
    first = {row["city"]: row for row in city_rows if row["round"] == 1}
    final = {row["city"]: row for row in city_rows if row["round"] == result["rounds"]}
    dead = [
        item["name"]
        for item in result["items"]
        if all(
            snapshot["global_items"][item["name"]]["stock"] == 0
            for snapshot in result["snapshots"]
        )
    ]
    trade_totals: dict[str, int] = defaultdict(int)
    for trade in result["trades"]:
        trade_totals[trade["item"]] += trade["qty"]
    ordered = sorted(trade_totals.items(), key=lambda row: (-row[1], row[0]))
    most = ", ".join(f"{name} ({qty})" for name, qty in ordered[:5]) or "None"
    least = ", ".join(f"{name} ({qty})" for name, qty in ordered[-5:]) or "None"
    lines = [
        f"# Simulation Summary: {result['name']}",
        "",
        f"- Rounds: {result['rounds']}",
        f"- Seed: {result['seed']}",
        f"- Essential purchase target: {'round demand' if result['essential_demand_target'] else 'lower stock bound'}",
        f"- Trades: {len(result['trades'])}",
        f"- Workshop upgrades: {len(result['upgrades'])}",
        "",
        "## City outcomes",
        "",
        "| City | Wealth (R1 → Final) | Population (R1 → Final) | Fulfillment (R1 → Final) |",
        "|---|---:|---:|---:|",
    ]
    for city in cities:
        lines.append(
            f"| {city} | {first[city]['wealth']} → {final[city]['wealth']} "
            f"| {first[city]['population']} → {final[city]['population']} "
            f"| {first[city]['fulfillment']:.1%} → {final[city]['fulfillment']:.1%} |"
        )
    lines.extend([
        "",
        "## Stock and trade diagnostics",
        "",
        f"- Items with zero global stock in every recorded round: {', '.join(dead) or 'None'}",
        f"- Most traded: {most}",
        f"- Least traded (among traded items): {least}",
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8")


def export_run(result: dict[str, Any], output_root: Path = ROOT / "runs") -> Path:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = output_root / f"{result['name']}_{timestamp}"
    suffix = 1
    while run_dir.exists():
        run_dir = output_root / f"{result['name']}_{timestamp}_{suffix}"
        suffix += 1
    run_dir.mkdir(parents=True)

    (run_dir / f"{result['name']}_simulation.log").write_text(
        "\n".join(result["logs"]) + "\n", encoding="utf-8"
    )
    _write_csv(
        run_dir / f"{result['name']}_city_history.csv",
        result["city_history"],
        [
            "round", "city", "wealth", "population", "fulfillment", "pp_available",
            "pp_used", "population_delta", "consumed", "workshop_levels",
        ],
    )
    _write_csv(
        run_dir / f"{result['name']}_city_items.csv",
        result["city_item_history"],
        [
            "round", "city", "item", "demand", "household_consumed", "unmet_demand",
            "recipe_input_consumed", "recipe_output", "raw_generated", "end_of_round_stock",
        ],
    )
    _write_csv(
        run_dir / f"{result['name']}_essential_purchase_attempts.csv",
        result["essential_purchase_attempts"],
        [
            "round", "buyer", "seller", "item", "offered", "unit_price",
            "buyer_wealth", "affordable", "purchased",
        ],
    )
    item_tiers = {item["name"]: item["tier"] for item in result["items"]}
    previous_stock: dict[str, int] = defaultdict(int)
    global_rows = []
    for row in result["global_history"]:
        global_rows.append({
            "round": row["round"],
            "item": row["item"],
            "tier": item_tiers[row["item"]],
            "stock": row["stock"],
            "produced": row["produced"],
            "consumed": row["consumed"],
            "net_delta": row["stock"] - previous_stock[row["item"]],
            "traded_volume": row["traded"],
            "avg_tx_price": row["avg_tx_price"],
            "avg_price_base_ratio": row["price_ratio"],
        })
        previous_stock[row["item"]] = row["stock"]
    _write_csv(
        run_dir / f"{result['name']}_global_items.csv",
        global_rows,
        [
            "round", "item", "tier", "stock", "produced", "consumed", "net_delta",
            "traded_volume", "avg_tx_price", "avg_price_base_ratio",
        ],
    )
    _write_csv(
        run_dir / f"{result['name']}_trades.csv",
        result["trades"],
        [
            "round", "seller", "buyer", "item", "qty", "unit_tx_price",
            "distance_km", "transport_mult",
        ],
    )
    _write_csv(
        run_dir / f"{result['name']}_workshop_upgrades.csv",
        result["upgrades"],
        [
            "round", "city", "workshop", "old_level", "new_level", "cost",
            "step1_pct", "step2_pct",
        ],
    )
    _summary_report(result, run_dir / f"{result['name']}_summary_report.md")
    history_path = run_dir / f"{result['name']}_history.json"
    history_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False),
        encoding="utf-8",
    )
    _chart_exports(result, run_dir / "charts")
    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="Name used in the run folder and exports")
    parser.add_argument("--rounds", required=True, type=int, help="Number of rounds (> 0)")
    parser.add_argument("--seed", required=True, type=int, help="Deterministic RNG seed")
    parser.add_argument("--config", type=Path, help="Optional KEY=VALUE config file")
    parser.add_argument(
        "--essential-demand-target", action="store_true",
        help="Experiment: target current-round demand rather than the lower bound for essential trades",
    )
    args = parser.parse_args()
    result = Simulation(
        args.name, args.rounds, args.seed, config_path=args.config,
        essential_demand_target=args.essential_demand_target,
    ).run()
    output = export_run(result)
    print(f"Completed {result['rounds']} rounds; exported {len(result['trades'])} trades to {output}")


if __name__ == "__main__":
    main()
