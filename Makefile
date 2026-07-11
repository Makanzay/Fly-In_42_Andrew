PYTHON := python3
MAP ?= maps/example.txt
PATH := $(HOME)/.local/bin:$(PATH)

.PHONY: install run debug clean lint lint-strict test bonus

install:
	$(PYTHON) -m pip install -r requirements.txt

run:
	$(PYTHON) main.py $(MAP)

debug:
	$(PYTHON) -m pdb main.py $(MAP)

clean:
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	rm -rf .mypy_cache .pytest_cache htmlcov .coverage

lint:
	flake8 .
	mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

lint-strict:
	flake8 .
	mypy . --strict

test:
	$(PYTHON) -m pytest

bonus:
	$(PYTHON) benchmark.py
