PYTHON ?= python3

.PHONY: install test lint chat eval record-examples

install:
	$(PYTHON) -m pip install -e ".[dev]"

lint:
	$(PYTHON) -m ruff check emporio tests eval server.py
	$(PYTHON) -m ruff format --check emporio tests eval server.py

test:
	$(PYTHON) -m pytest -q

chat:
	$(PYTHON) -m emporio.cli

eval:
	$(PYTHON) -m eval.run_eval

record-examples:
	python3 -m emporio.record_examples