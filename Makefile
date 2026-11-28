.PHONY: install run demo test fetch-data build-frontend clean

PYTHON ?= python3

install:
	cd backend && $(PYTHON) -m pip install -r requirements.txt
	cd frontend && npm install --legacy-peer-deps

build-frontend:
	cd frontend && npm run build

run:
	$(PYTHON) run.py

demo:
	bash scripts/demo.sh

test:
	cd backend && $(PYTHON) -m pytest -v

fetch-data:
	$(PYTHON) scripts/fetch_data.py
