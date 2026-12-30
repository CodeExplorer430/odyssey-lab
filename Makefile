.PHONY: install verify format lint typecheck test report-pdf defense-deck clean

PYTHON ?= uv run --no-sync python

install:
	uv pip install -e ".[dev,documents,gui]"

verify:
	QT_QPA_PLATFORM=offscreen $(PYTHON) scripts/verify.py

format:
	uv run --no-sync ruff format src tests scripts

lint:
	uv run --no-sync ruff check src tests scripts

typecheck:
	uv run --no-sync mypy src tests

test:
	QT_QPA_PLATFORM=offscreen uv run --no-sync pytest -W error -v

report-pdf:
	$(PYTHON) scripts/build_report_pdf.py

defense-deck:
	$(PYTHON) scripts/build_defense_deck.py

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage dist build *.egg-info src/*.egg-info
