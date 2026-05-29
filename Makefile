.PHONY: docker-up docker-up-hw docker-down docker-logs

docker-up:
	docker compose up -d --build

docker-up-hw:
	docker compose -f docker-compose.yml -f docker-compose.hardware.yml up -d --build

docker-down:
	docker compose -f docker-compose.yml -f docker-compose.hardware.yml down || docker compose down

docker-logs:
	docker compose logs -f --tail=200
