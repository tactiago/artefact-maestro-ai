.PHONY: install test lint chat eval record-examples

install:
	python -m pip install -e ".[dev]"

lint:
	ruff check emporio tests eval
	ruff format --check emporio tests eval

test:
	pytest -q

chat:
	python -m emporio.cli

eval:
	python -m eval.run_eval

record-examples:
	python3 -m emporio.record_examples