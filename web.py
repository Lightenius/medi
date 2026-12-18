#!/usr/bin/env python3
"""Serve a local full-snapshot playback interface for the simulation."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from flask import Flask, abort, jsonify, render_template, request, send_file

from cli import export_run
from engine import ROOT, Simulation, slugify

RUNS_DIR = ROOT / "runs"
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/assets/<path:filename>")
def asset(filename: str):
    allowed = {"map.png", "ui_box.png", "font.ttf"}
    if filename not in allowed:
        abort(404)
    path = ROOT / "assets" / filename
    if not path.is_file():
        abort(404)
    return send_file(path)


@app.get("/api/runs")
def list_runs():
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    runs_root = RUNS_DIR.resolve()
    histories = []
    for path in RUNS_DIR.rglob("*_history.json"):
        try:
            resolved_path = path.resolve(strict=True)
            relative_path = resolved_path.relative_to(runs_root).as_posix()
        except (OSError, ValueError):
            continue
        if not resolved_path.is_file():
            continue
        histories.append({
            "filename": path.name,
            "name": path.stem.removesuffix("_history"),
            "run": path.parent.name,
            "path": relative_path,
            "modified": resolved_path.stat().st_mtime,
        })
    histories.sort(key=lambda item: item["modified"], reverse=True)
    for history in histories:
        del history["modified"]
    return jsonify(histories)


@app.post("/api/run")
def run():
    body: dict[str, Any] = request.get_json(silent=True) or {}
    try:
        name = slugify(str(body.get("name", "")))
        rounds = int(body.get("rounds", 0))
        seed = int(body.get("seed", 0))
        if rounds <= 0 or rounds > 1000:
            raise ValueError("Rounds must be between 1 and 1000.")
        if not re.fullmatch(r"-?\d{1,15}", str(body.get("seed", 0)).strip()):
            raise ValueError("Seed must be an integer with at most 15 digits.")
        result = Simulation(name, rounds, seed).run()
        output_dir = export_run(result)
    except (TypeError, ValueError, OverflowError) as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"history": result, "saved": output_dir.name})


@app.get("/api/history")
@app.get("/api/history/<path:filename>")
def get_history(filename: str | None = None):
    relative_filename = filename or request.args.get("path", "")
    if (
        not relative_filename.endswith("_history.json")
        or "\\" in relative_filename
    ):
        return jsonify({"error": "Invalid history filename."}), 400
    relative_path = Path(relative_filename)
    if relative_path.is_absolute() or ".." in relative_path.parts:
        return jsonify({"error": "Invalid history filename."}), 400
    runs_root = RUNS_DIR.resolve()
    path = (runs_root / relative_path).resolve()
    try:
        path.relative_to(runs_root)
    except ValueError:
        return jsonify({"error": "Invalid history filename."}), 400
    if not path.is_file():
        return jsonify({"error": "Saved history not found."}), 404
    try:
        with path.open(encoding="utf-8") as source:
            history = json.load(source)
    except (OSError, json.JSONDecodeError) as exc:
        return jsonify({"error": f"Could not load history: {exc}"}), 500
    return jsonify({"history": history, "saved": path.parent.name})


def main() -> None:
    RUNS_DIR.mkdir(exist_ok=True)
    app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
