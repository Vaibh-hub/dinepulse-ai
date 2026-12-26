-- =============================================================================
-- DinePulse AI - 03: Amazon S3 Storage Integration, File Format & External Stage
-- Replace AWS account ID, IAM role ARN, and S3 bucket with your own values.
-- Run as ACCOUNTADMIN for STORAGE INTEGRATION creation.
-- =============================================================================

USE ROLE ACCOUNTADMIN;

CREATE STORAGE INTEGRATION IF NOT EXISTS DINEPULSE_S3_INT
    TYPE = EXTERNAL_STAGE
    STORAGE_PROVIDER = 'S3'
    ENABLED = TRUE
    STORAGE_AWS_ROLE_ARN = 'arn:aws:iam::123456789012:role/dinepulse-snowflake-s3-role'
    STORAGE_ALLOWED_LOCATIONS = ('s3://dinepulse-raw-data-bucket/raw/food_delivery/')
    COMMENT = 'Secure IAM-based storage integration between Snowflake and Amazon S3';

-- Inspect STORAGE_AWS_IAM_USER_ARN and STORAGE_AWS_EXTERNAL_ID to update AWS IAM trust policy
DESC INTEGRATION DINEPULSE_S3_INT;

GRANT USAGE ON INTEGRATION DINEPULSE_S3_INT TO ROLE DINEPULSE_TRANSFORM_ROLE;

-- Create CSV File Format & External Stage inside BRONZE schema
USE ROLE DINEPULSE_TRANSFORM_ROLE;
USE DATABASE DINEPULSE_DB;
USE SCHEMA BRONZE;

CREATE OR REPLACE FILE FORMAT CSV_FOOD_DELIVERY_FMT
    TYPE = 'CSV'
    FIELD_DELIMITER = ','
    SKIP_HEADER = 1
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    NULL_IF = ('', 'NULL', 'null', 'NaN', 'None')
    EMPTY_FIELD_AS_NULL = TRUE
    TRIM_SPACE = TRUE
    ERROR_ON_COLUMN_COUNT_MISMATCH = TRUE
    DATE_FORMAT = 'YYYY-MM-DD'
    TIMESTAMP_FORMAT = 'YYYY-MM-DD HH24:MI:SS'
    COMMENT = 'Standard CSV format for all 7 DinePulse relational datasets';

CREATE OR REPLACE STAGE S3_FOOD_DELIVERY_STAGE
    STORAGE_INTEGRATION = DINEPULSE_S3_INT
    URL = 's3://dinepulse-raw-data-bucket/raw/food_delivery/'
    FILE_FORMAT = CSV_FOOD_DELIVERY_FMT
    COMMENT = 'External S3 stage holding partitioned daily CSV drops';

-- Verify connectivity once S3 objects are uploaded
LIST @DINEPULSE_DB.BRONZE.S3_FOOD_DELIVERY_STAGE;
