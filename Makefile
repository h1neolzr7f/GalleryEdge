.PHONY: test bench docker-up docker-down clean

test:
	pytest -q

bench:
	python3 tools/bench_core.py

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down -v

clean:
	rm -rf .pytest_cache build dist *.egg-info
