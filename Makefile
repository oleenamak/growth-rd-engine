.PHONY: setup test lint demo site sim eval

setup:            ## install Python 3.11+ deps with uv
	uv sync

test:             ## unit + statistics tests (statsmodels/SciPy as the independent oracle)
	uv run pytest -q

lint:
	uv run ruff check decisions_engine tests

demo:             ## rebuild var/demo.db with the end-to-end run and write the dashboard to site/
	uv run ge demo

site:
	uv run ge --db var/demo.db site

sim:              ## statistical self-checks: A/A, power, SRM detection curve, peeking
	uv run ge --db var/demo.db sim

eval:
	uv run ge --db var/demo.db eval
