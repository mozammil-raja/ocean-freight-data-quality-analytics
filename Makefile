# ====================================================================
# Ocean Freight Data Quality & Analytics Pipeline
# Makefile for one-command developer workflow
# ====================================================================

.PHONY: help install run test lint typecheck dashboard pipeline clean-all

help:
	@echo "===================================================="
	@echo " Ocean Freight Data Quality & Analytics Makefile"
	@echo "===================================================="
	@echo ""
	@echo "  make install       Install all pinned dependencies"
	@echo "  make run           Execute full end-to-end pipeline (ingest -> db -> features)"
	@echo "  make test          Run full pytest suite"
	@echo "  make lint          Run ruff linter on src/, dashboard/, tests/"
	@echo "  make typecheck     Run mypy static type checks"
	@echo "  make dashboard     Launch Streamlit telemetry console"
	@echo "  make clean         Remove generated caches and pycache"
	@echo ""

install:
	python -m pip install -r requirements.txt

run:
	python -m src.pipeline --full

test:
	python -m pytest -v

lint:
	python -m ruff check src/ dashboard/ tests/ config/

typecheck:
	python -m mypy src/ --ignore-missing-imports

dashboard:
	streamlit run dashboard/app.py

clean:
	@python -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in pathlib.Path('.').rglob('__pycache__')]"
	@python -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ['.pytest_cache', '.mypy_cache', '.ruff_cache']]"
	@echo "Cleaned caches."
