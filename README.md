# DinePulse AI — Food-Delivery Data Warehouse & GenAI Analytics Platform

![CI](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![Snowflake](https://img.shields.io/badge/Snowflake-Medallion%20DW-29B5E8?logo=snowflake&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-1.8-FF694B?logo=dbt&logoColor=white)
![Airflow](https://img.shields.io/badge/Apache%20Airflow-2.10-017CEE?logo=apacheairflow&logoColor=white)
![OpenAI](https://img.shields.io/badge/OpenAI-gpt--4o--mini%20%7C%20embeddings-412991?logo=openai&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)

An end-to-end **Medallion Architecture** food-delivery data warehouse and **GenAI analytics platform** combining **Amazon S3**, **Snowflake**, **dbt**, **Apache Airflow** (containerized in **Docker**), **OpenAI**, and **Streamlit**.

---

## Architecture

```mermaid
flowchart LR
    GEN["Python Data Generator\n(7 CSVs • 1M Records)"] --> S3["Amazon S3\n(Partitioned Raw Drops)"]
    S3 -->|"Storage Integration\n+ COPY INTO (FORCE=FALSE)"| BRONZE["Snowflake BRONZE\n(7 Raw Tables + Audit Log)"]
    BRONZE -->|"dbt Staging Views\n+ Core Dims & Incremental Facts"| SILVER["Snowflake SILVER\n(5 Dims • 2 Incremental Facts)"]
    SILVER -->|"Airflow + OpenAI gpt-4o-mini\n(Structured JSON, Idempotent)"| ENRICH["SILVER.REVIEW_ENRICHMENTS"]
    SILVER -->|"OpenAI text-embedding-3-small\n(Idempotent Vectors)"| EMBED["SILVER.REVIEW_EMBEDDINGS"]
    ENRICH --> SILVER
    SILVER -->|"dbt Analytical Marts\n(107 Data Quality Tests)"| GOLD["Snowflake GOLD\n(4 Analytical Marts)"]
    GOLD --> ST["Streamlit Dashboard\n(KPIs • Insights • RAG Q&A • Text-to-SQL)"]
    EMBED --> ST
```

---

## Key Highlights

- **1,000,000 Relational Records Across 7 Datasets** (`scripts/generate_data.py`, deterministic via `--seed`, scalable via `--scale`):
  | Dataset | Rows (`scale=1.0`) | Primary Key | Foreign Keys |
  |---|---:|---|---|
  | `cities.csv` | 100 | `city_id` | — |
  | `customers.csv` | 120,000 | `customer_id` | `city_id` |
  | `restaurants.csv` | 5,000 | `restaurant_id` | `city_id` |
  | `menu_items.csv` | 74,900 | `menu_item_id` | `restaurant_id` |
  | `delivery_partners.csv` | 20,000 | `partner_id` | `city_id` |
  | `orders.csv` | 500,000 | `order_id` | `customer_id`, `restaurant_id`, `partner_id`, `city_id` |
  | `reviews.csv` | 280,000 | `review_id` | `order_id`, `customer_id`, `restaurant_id` |
  | **Total** | **1,000,000** | | |

- **Medallion Data Warehouse on Snowflake** (`snowflake/`):
  - IAM-backed **Storage Integration**, CSV file format, and External S3 Stage (`03_storage_integration_s3.sql`).
  - Idempotent **`COPY INTO`** ingestion with `FORCE = FALSE` and load audit logging into `GOVERNANCE.INGESTION_AUDIT_LOG`.
  - Least-privilege RBAC (`02_rbac_roles.sql`): `DINEPULSE_TRANSFORM_ROLE` for ETL/dbt and strictly read-only `DINEPULSE_AI_READONLY_ROLE` (`SELECT` only on curated `SILVER` and `GOLD`, no raw `BRONZE` PII access).

- **dbt Transformation Layer & 107 Data Quality Tests** (`dbt_dinepulse/`):
  - **7 Staging Views** (`stg_*`): trimming, casting, deduplication via `ROW_NUMBER()`.
  - **5 Conformed Dimensions** (`dim_*`) + **2 Incremental Fact Tables** (`fct_orders`, `fct_reviews`) using `merge` strategy and 2-day late-arriving lookback windows.
  - **4 Gold Analytical Marts**: `mart_city_daily_kpis` (incremental), `mart_restaurant_performance`, `mart_customer_rfm`, `mart_review_insights`.
  - **107 Automated Data Quality Tests**: **104 schema tests** (`not_null`, `unique`, `relationships`, `accepted_values`) + **3 singular SQL tests** (`assert_order_total_reconciles`, `assert_delivered_after_ordered`, `assert_no_negative_revenue`).

- **Containerized Airflow Orchestration & Idempotent GenAI** (`airflow/dags/`, `src/genai/`):
  - `dinepulse_batch_pipeline`: verifies S3 stage → `COPY INTO` Bronze → `dbt deps` → `dbt build` → parallel OpenAI review enrichment (`gpt-4o-mini` structured JSON) & vector embedding (`text-embedding-3-small`) → refreshes enriched Gold marts.
  - `dinepulse_data_quality`: scheduled `dbt source freshness`, `dbt test`, and Silver row-count reconciliation.
  - Both OpenAI pipelines anti-join existing `REVIEW_ID`s and use `MERGE ... WHEN NOT MATCHED` so reruns safely **skip already-processed IDs**.

- **Streamlit Analytics Dashboard with RAG & Guarded Text-to-SQL** (`streamlit_app/`, `src/security/sql_guard.py`):
  - **Executive KPIs**: daily GMV, order volume, cancellation rate, on-time SLA (≤45 min), top cities.
  - **Restaurant Insights**: revenue by cuisine, leaderboard, AI-classified complaint topics & sentiment.
  - **RAG Review Q&A**: cosine-similarity retrieval over `text-embedding-3-small` vectors with inline `[review_id]` source citations.
  - **Text-to-SQL Assistant**: defense-in-depth security via a custom lexer-based **SELECT-only SQL guard** (blocks DDL/DML/DCL, stacked queries, `SYSTEM$*`, `FOR UPDATE`, stage references, unauthorized tables, and caps `LIMIT`) + Snowflake **`DINEPULSE_AI_READONLY_ROLE`**.

---

## Repository Structure

```text
dinepulse-ai/
├── .github/workflows/ci.yml        # Lint, unit tests, compile check, Docker Compose validation
├── airflow/dags/                   # Daily Medallion batch & DQ monitoring Airflow DAGs
├── config/settings.py              # Typed environment configuration loader
├── dbt_dinepulse/                  # dbt project (7 staging, 5 dims, 2 inc. facts, 4 marts, 107 tests)
├── scripts/                        # 1M-row generator, S3 uploader, idempotent Snowflake Bronze loader
├── snowflake/                      # Account setup, RBAC, S3 storage integration, Bronze & GenAI DDL
├── src/
│   ├── db.py                       # Snowflake connection factory (transform vs read-only role)
│   ├── genai/                      # Enrichment (gpt-4o-mini), embeddings, RAG Q&A, Text-to-SQL
│   └── security/sql_guard.py       # Strict lexer-based SELECT-only SQL guard
├── streamlit_app/                  # Multi-page Streamlit dashboard (KPIs, Insights, RAG, Text-to-SQL)
├── tests/                          # Unit tests (generator, SQL guard, enrichment, RAG, dbt integrity)
├── docker-compose.yml              # Airflow (webserver, scheduler, init) + Postgres + Streamlit
├── Dockerfile.airflow
├── Dockerfile.streamlit
├── Makefile
└── requirements.txt
```

---

## Quickstart

### 1. Local Verification (No Cloud Credentials Needed)

```bash
git clone https://github.com/Vaibh-hub/dinepulse-ai.git
cd dinepulse-ai
pip install -r requirements.txt

# Generate a lightweight sample (1,000 records) — use --scale 1.0 for full 1,000,000 records
python scripts/generate_data.py --scale 0.001 --output-dir data/raw

# Run unit tests (data generator, SQL guard, idempotent enrichment, RAG, dbt integrity)
pytest -v
```

### 2. Cloud Setup (AWS S3 + Snowflake)

1. Copy `.env.example` → `.env` and fill in AWS S3, Snowflake, and OpenAI values.
2. Copy `dbt_dinepulse/profiles.yml.example` → `dbt_dinepulse/profiles.yml`.
3. Run the SQL scripts in `snowflake/` in order (`01` through `05`) in Snowflake.
   - After `03_storage_integration_s3.sql`, run `DESC INTEGRATION DINEPULSE_S3_INT;` and update your AWS IAM role trust policy.
4. Generate the full 1M dataset and upload to S3:
   ```bash
   make generate
   make upload-s3
   make load-bronze
   ```

### 3. Run the Full Stack with Docker Compose

```bash
docker compose up -d --build
```
- **Airflow UI**: `http://localhost:8080`
- **Streamlit Dashboard**: `http://localhost:8501`

---

## License

MIT License — built by **Vaibhav Mishra** (`vaibhavm4285@gmail.com`).
