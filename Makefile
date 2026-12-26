.PHONY: help install generate generate-sample upload-s3 load-bronze dbt-deps dbt-build dbt-test lint test up down

help:
	@echo "DinePulse AI commands:"
	@echo "  make install          Install Python dependencies"
	@echo "  make generate         Generate full 1,000,000-row dataset (7 CSVs)"
	@echo "  make generate-sample  Generate lightweight 1,000-row sample dataset"
	@echo "  make upload-s3        Upload generated CSVs to Amazon S3"
	@echo "  make load-bronze      Run idempotent COPY INTO into Snowflake Bronze"
	@echo "  make dbt-deps         Install dbt packages"
	@echo "  make dbt-build        Run dbt build (models + tests)"
	@echo "  make dbt-test         Run dbt data quality tests"
	@echo "  make lint             Run ruff lint checks"
	@echo "  make test             Run pytest unit test suite"
	@echo "  make up               Start Airflow + Postgres + Streamlit via Docker Compose"
	@echo "  make down             Stop Docker Compose stack"

install:
	pip install -r requirements.txt

generate:
	python scripts/generate_data.py --scale 1.0 --output-dir data/raw

generate-sample:
	python scripts/generate_data.py --scale 0.001 --output-dir data/raw

upload-s3:
	python scripts/upload_to_s3.py --input-dir data/raw

load-bronze:
	python scripts/load_snowflake_bronze.py

dbt-deps:
	cd dbt_dinepulse && dbt deps

dbt-build:
	cd dbt_dinepulse && dbt build

dbt-test:
	cd dbt_dinepulse && dbt test

lint:
	ruff check .

test:
	pytest

up:
	docker compose up -d --build

down:
	docker compose down
