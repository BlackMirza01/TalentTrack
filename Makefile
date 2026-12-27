.PHONY: install lint test security frontend check

PYTHON ?= python3

install:
	$(PYTHON) -m pip install -r requirements-dev.txt
	cd frontend && npm ci

lint:
	ruff check .

test:
	PYTHONPATH=backend python -m pytest -q

security:
	bandit -q -r backend -c pyproject.toml -ll
	# Pillow CVE-2026-137940: no fixed release yet; this app never calls ImageMath
	pip-audit -r requirements.txt --ignore-vuln CVE-2026-137940

frontend:
	cd frontend && npm run build

# Everything CI runs, in the same order.
check: lint test security frontend
