.PHONY: api-test web-test lint typecheck e2e seed demo-smoke db-migrate api-ready-check

api-test:
	python -m unittest discover -s apps/api/tests -p "test_*.py"

web-test:
	cd apps/web && npx vitest run $(TEST)

lint:
	python apps/api/scripts/check_command_surface.py lint
	cd apps/web && npm run lint

typecheck:
	python apps/api/scripts/check_command_surface.py typecheck
	cd apps/web && npm run typecheck

e2e:
	python apps/web/scripts/check_command_surface.py e2e

seed:
	python apps/api/scripts/check_command_surface.py seed

demo-smoke:
	python apps/api/scripts/check_command_surface.py demo-smoke

db-migrate:
	python apps/api/scripts/check_command_surface.py db-migrate

api-ready-check:
	python apps/api/scripts/api_ready_check.py
