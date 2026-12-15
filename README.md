# EV Explorer

EV Explorer is a React and FastAPI application for comparing electric vehicles by range, efficiency, and operating cost and exploring US charging stations using EPA and AFDC data.

[Live demo](https://ev-explorer.up.railway.app) · [CI checks](https://github.com/evantofu/EV-Explorer/actions)

![EV Explorer showing vehicle filters, an efficiency chart, and a side-by-side comparison](docs/ev-explorer.png)

## Explore the snapshot

- **Compare** two trims by range, efficiency and cost. Expand a model year to see individual trims.
- **Chargers** loads up to 2,000 stations in the visible map area. Zoom in or filter by network and charging speed to narrow the results.
- **Segments** groups vehicles by range and efficiency. **Trends** tracks efficiency by manufacturer.

## Data sources

The bundled **May 22, 2026** snapshot contains **1,274 consumer BEV model-year/trim records** after filtering and **80,203 charging-station locations**. Vehicle years span 2019–2027. These counts do not mean 1,274 distinct models. The map shows locations without live availability.

| Data | Source |
|---|---|
| Fuel economy and range | [EPA vehicle export](https://www.fueleconomy.gov/feg/download.shtml) |
| Station locations | [AFDC API](https://developer.nlr.gov/docs/transportation/alt-fuel-stations-v1/) |
| Partial battery and charging specifications | [OpenEV](https://github.com/open-ev-data/open-ev-data-dataset) |

Model grouping uses a bundled lookup and deterministic fallback. Segments use quantile rules on latest-year base-model averages. Manufacturer trends require at least four years of data and an in-sample R² of 0.3. That fit statistic is not forecast accuracy. Inline cost estimates assume 13,500 miles/year and $0.16/kWh, with a gas comparison of $3.50/gallon at 25 mpg. Enrichment is heuristic, and some specifications are unavailable.

## Local setup

- Python 3.12
- Node.js 22.12 or later
- Git

The application includes a data snapshot, so local setup does not require API keys. Map tiles and address search require internet access.

### 1. Clone the repository

```bash
git clone https://github.com/evantofu/EV-Explorer.git
cd EV-Explorer
```

### 2. Install and start the backend

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r ev-app/backend/requirements.txt
python -m uvicorn main:app --app-dir ev-app/backend --reload --port 8000
```

On Windows, activate the environment with `.venv\Scripts\activate` instead. The API documentation is available at [localhost:8000/docs](http://localhost:8000/docs).

### 3. Install and start the frontend

Open a second terminal from the repository root:

```bash
cd ev-app/frontend
npm ci
npm run dev
```

Open [localhost:5173](http://localhost:5173). Vite forwards API requests to the backend on port 8000.

## Running with Docker

From the repository root:

```bash
docker compose up --build
```

Open [localhost:8000](http://localhost:8000). To stop the containers, run `docker compose down`. For the optional Vite development server, use `docker compose --profile dev up --build`.

## Development and testing

For the folder structure, data methods, refresh commands, configuration, and Python/frontend/browser test commands, see [Data and Development](docs/DATA_AND_DEVELOPMENT.md).

### Benchmarking the nearby-station search

With the backend dependencies installed, run from the repository root:

```bash
python scripts/benchmark_nearby.py
```

The script loads the bundled 80,203-station snapshot and times the `/api/stations/nearby` search (`stations_nearby`, called directly without HTTP) against a plain Python loop that computes the same haversine distances one station at a time. It generates queries near random stations with a fixed seed (mixed 5/25/100 km radii, some DC-fast-only). Before timing, it checks that both versions return the same station records and distances. It then runs 3 untimed warm-up queries per version, times 30 queries, and prints each version's median time and the speedup. Options: `--queries` (minimum 20), `--warmup`, and `--seed`. Results depend on the machine. Both timings include building the JSON-ready response.

The stack includes Python, pandas, NumPy, FastAPI, React, Vite, Zustand, Plotly, Leaflet, Docker, and Railway.

## Troubleshooting

- **Vehicle data does not load:** confirm the backend is running and open [localhost:8000/ready](http://localhost:8000/ready).
- **The map looks incomplete:** zoom in; the interface caps each response at 2,000 locations.
- **A specification is missing:** OpenEV enrichment covers only part of the dataset.
- **You replaced the snapshot files:** restart the backend to refresh its cached DataFrames.
