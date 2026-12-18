# Mediterranean Trade & Economy Simulation

A deterministic, seeded Python simulation with a command-line exporter and a local Flask playback UI. The UI and CLI share the same simulation engine.

## Setup

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .vars.example .vars
```

`.vars` is a local, ignored copy of the tunable constants in `.vars.example`. If it is absent, the engine uses `.vars.example`.

## Run the CLI

```bash
python cli.py --name baseline_v1 --rounds 100 --seed 42
```

Each run is written to a timestamped folder under `runs/`, including the event log, CSV exports, Markdown report, full history JSON, and diagnostic charts.

## Run the web UI

```bash
python web.py
```

Open <http://127.0.0.1:5000>. Runs are computed in full before playback; the saved-run menu discovers histories recursively under timestamped folders in `runs/`. Select a city to see its current local item prices alongside stock. The global economy panel reports cumulative production-to-consumption coverage on a 0–1 scale.

## Reproducibility

Run names are normalized to filesystem-safe slugs. The simulation uses a dedicated `random.Random(seed)` generator; a fixed seed, configuration, and input data produce deterministic history. Output directory timestamps and generated PNG metadata are intentionally not part of simulation state.

## Assets and data

The supplied map, UI frame, and font are used when present in `assets/`; the interface has CSS/system-font fallbacks. Simulation seed data and sea distances are in `data/`.
