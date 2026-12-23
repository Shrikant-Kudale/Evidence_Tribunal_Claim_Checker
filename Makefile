.PHONY: setup run test eval build

setup:
	python -m pip install -r requirements-dev.txt
	cd frontend && npm ci

run:
	python dev.py

test:
	python -m pytest -q

eval:
	python -m eval.run_offline
	python -m eval.select_rules
	python -m eval.benchmarks.latency
	python eval/make_plots.py
	python scripts/export_demo_data.py

build:
	cd frontend && npm run build
