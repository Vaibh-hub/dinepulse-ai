-- =============================================================================
-- DinePulse AI - 05: GenAI Enrichment & Embedding Tables (Idempotent Storage)
-- Stores structured JSON outputs from gpt-4o-mini and vector embeddings from
-- text-embedding-3-small, keyed by REVIEW_ID so Airflow reruns skip processed IDs.
-- =============================================================================

USE ROLE DINEPULSE_TRANSFORM_ROLE;
USE DATABASE DINEPULSE_DB;
USE SCHEMA SILVER;

CREATE TABLE IF NOT EXISTS REVIEW_ENRICHMENTS (
    REVIEW_ID               VARCHAR(32)     NOT NULL,
    ORDER_ID                VARCHAR(32)     NOT NULL,
    RESTAURANT_ID           VARCHAR(32)     NOT NULL,
    SENTIMENT               VARCHAR(24)     NOT NULL,   -- positive | neutral | negative
    SENTIMENT_SCORE         NUMBER(4, 3)    NOT NULL,   -- -1.000 to +1.000
    PRIMARY_TOPIC           VARCHAR(64)     NOT NULL,   -- delivery_speed | food_quality | packaging | pricing | accuracy | service | app_experience
    URGENCY                 VARCHAR(16)     NOT NULL,   -- low | medium | high | critical
    IS_CHURN_RISK           BOOLEAN         NOT NULL,
    KEY_PHRASES             ARRAY,
    SUMMARY                 VARCHAR(1000),
    RECOMMENDED_ACTION      VARCHAR(500),
    RAW_JSON                VARIANT,
    MODEL_NAME              VARCHAR(64)     NOT NULL,
    ENRICHED_AT             TIMESTAMP_NTZ   DEFAULT CURRENT_TIMESTAMP(),
    CONSTRAINT PK_REVIEW_ENRICHMENTS PRIMARY KEY (REVIEW_ID)
);

CREATE TABLE IF NOT EXISTS REVIEW_EMBEDDINGS (
    REVIEW_ID               VARCHAR(32)     NOT NULL,
    RESTAURANT_ID           VARCHAR(32)     NOT NULL,
    RATING                  NUMBER(2, 0),
    REVIEW_TEXT             VARCHAR(4000),
    EMBEDDING_MODEL         VARCHAR(64)     NOT NULL,
    EMBEDDING_DIMENSIONS    NUMBER(6, 0)    NOT NULL,
    EMBEDDING_JSON          VARCHAR(65536)  NOT NULL,   -- JSON float array for universal Snowflake compatibility
    EMBEDDED_AT             TIMESTAMP_NTZ   DEFAULT CURRENT_TIMESTAMP(),
    CONSTRAINT PK_REVIEW_EMBEDDINGS PRIMARY KEY (REVIEW_ID)
);

-- Allow the read-only AI role to query enriched insights and review vectors
USE ROLE SECURITYADMIN;
GRANT SELECT ON TABLE DINEPULSE_DB.SILVER.REVIEW_ENRICHMENTS TO ROLE DINEPULSE_AI_READONLY_ROLE;
GRANT SELECT ON TABLE DINEPULSE_DB.SILVER.REVIEW_EMBEDDINGS TO ROLE DINEPULSE_AI_READONLY_ROLE;
