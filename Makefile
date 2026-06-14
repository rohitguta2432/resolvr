.PHONY: setup dev backend frontend test screenshot

setup:
	cd backend && python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt
	cd frontend && npm install

backend:
	cd backend && ./.venv/bin/uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

dev:
	$(MAKE) -j2 backend frontend

test:
	cd backend && ./.venv/bin/python -m pytest

screenshot:
	cd scripts && npm install && node screenshot.mjs
