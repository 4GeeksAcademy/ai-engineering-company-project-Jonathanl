# `scripts` folder

This folder contains **helper scripts** for the monorepo: development automation, maintenance utilities, repetitive tasks (setup, lint, migrations, data generation, etc.), and internal tooling.

- **Main purpose**: group support tools that do not belong to a specific app, agent, or pipeline but make the team’s work easier.
- **Recommendation**: document each script (what it does, parameters, requirements, usage examples) and keep them reproducible (and safe) across environments.

> _Spanish version: [README.es.md](./README.es.md)._

## Local inventory benchmark

`benchmark_inventory_cache.py` creates varied synthetic inventory rows in a
new SQLite database under the system temporary directory, then measures the
median and p95 HTTP latency of `GET /inventory/products` and
`GET /inventory/orders` before and after seeding. It uses a synthetic user and
does not connect to Supabase. It refuses existing database and TinyDB paths;
choose a fresh SQLite filename for each run.

From the repository root, with the project virtual environment installed:

```bash
.venv/bin/python scripts/benchmark_inventory_cache.py \
	--db-path /tmp/nexova-inventory-benchmark-run1.sqlite3 \
	--assets 200 --entries 1000 --exits 1000 --repetitions 15
```

The default workload has 200 assets, 1,000 inbound movements, and 1,000
outbound movements. Results are local synthetic measurements (including
TestClient and middleware overhead), not production traffic or a performance
guarantee. The database and its companion `*-runtime.json` file are left in
`/tmp` for explicit inspection/removal after the run.
