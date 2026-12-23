SHELL := /bin/bash
COMPOSE = docker compose --env-file ../.env --env-file .env.local
.PHONY: init config up server tunnel provision activate export down logs status test backup provision72 test72 report72 gmail
init:
	python3 scripts/config.py
config: init
	$(COMPOSE) config --quiet
up: config
	$(COMPOSE) up -d --build --wait postgres n8n runners fix-checker
server: config
	python3 scripts/server.py
	$(COMPOSE) --profile tunnel stop tunnel
	$(COMPOSE) --profile server up -d --wait
tunnel: up
	$(COMPOSE) --profile tunnel up -d tunnel
	python3 scripts/tunnel.py
provision:
	python3 scripts/provision.py
activate:
	python3 scripts/provision.py --activate
export:
	python3 ../practices/practice_07.1/scripts/export_workflow.py
down:
	$(COMPOSE) --profile server --profile tunnel down
logs:
	$(COMPOSE) logs --tail 100 n8n runners
status:
	$(COMPOSE) --profile server --profile tunnel ps
test:
	docker run --rm --entrypoint node -v $(CURDIR)/../practices/practice_07.1:/tests:ro n8nio/n8n:3.7.5 --test /tests/tests/review_core.test.js
backup:
	python3 scripts/backup.py
provision72:
	python3 ../practices/practice_07.2/scripts/provision.py
test72:
	$(MAKE) -C ../practices/practice_07.2 test
report72:
	python3 ../practices/practice_07.2/scripts/demo.py report
gmail:
	python3 ../practices/practice_07.2/scripts/setup_gmail.py
