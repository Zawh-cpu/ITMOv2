.PHONY: up down status logs
up:
	docker compose up -d --build --wait
down:
	docker compose down
status:
	docker compose ps
logs:
	docker compose logs --tail 80
