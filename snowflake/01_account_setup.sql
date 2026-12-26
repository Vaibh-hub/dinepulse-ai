-- =============================================================================
-- DinePulse AI - 01: Account-Level Warehouse, Database & Medallion Schemas
-- Run once as ACCOUNTADMIN / SYSADMIN.
-- =============================================================================

USE ROLE SYSADMIN;

-- Compute warehouse for ETL / dbt transformations
CREATE WAREHOUSE IF NOT EXISTS DINEPULSE_WH
    WAREHOUSE_SIZE = 'XSMALL'
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    INITIALLY_SUSPENDED = TRUE
    COMMENT = 'Compute warehouse for DinePulse AI S3 ingestion and dbt transforms';

-- Dedicated lightweight warehouse for read-only GenAI / Streamlit analytics
CREATE WAREHOUSE IF NOT EXISTS DINEPULSE_AI_WH
    WAREHOUSE_SIZE = 'XSMALL'
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    INITIALLY_SUSPENDED = TRUE
    STATEMENT_TIMEOUT_IN_SECONDS = 30
    COMMENT = 'Read-only warehouse for Streamlit dashboard, RAG, and Text-to-SQL';

-- Primary database
CREATE DATABASE IF NOT EXISTS DINEPULSE_DB
    DATA_RETENTION_TIME_IN_DAYS = 7
    COMMENT = 'DinePulse AI Food-Delivery Data Warehouse (Medallion Architecture)';

-- Medallion Architecture schemas
CREATE SCHEMA IF NOT EXISTS DINEPULSE_DB.BRONZE
    COMMENT = 'Raw immutable ingested datasets from Amazon S3 + ingestion audit logs';

CREATE SCHEMA IF NOT EXISTS DINEPULSE_DB.SILVER
    COMMENT = 'Cleaned staging views, conformed dimensions, incremental facts, and AI enrichment tables';

CREATE SCHEMA IF NOT EXISTS DINEPULSE_DB.GOLD
    COMMENT = 'Business-ready analytical marts and executive KPI aggregations';

CREATE SCHEMA IF NOT EXISTS DINEPULSE_DB.GOVERNANCE
    COMMENT = 'Audit logs, monitoring views, and data quality metadata';
