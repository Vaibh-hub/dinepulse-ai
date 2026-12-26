{{
    config(
        materialized='incremental',
        unique_key='review_id',
        incremental_strategy='merge',
        cluster_by=['review_date', 'restaurant_id'],
        on_schema_change='sync_all_columns'
    )
}}

with reviews as (
    select *
    from {{ ref('stg_reviews') }}
    {% if is_incremental() %}
        where updated_at >= (
            select dateadd('day', -2, coalesce(max(updated_at), '1900-01-01'::timestamp_ntz))
            from {{ this }}
        )
    {% endif %}
),
enrichments as (
    select
        review_id,
        sentiment,
        sentiment_score,
        primary_topic,
        urgency,
        is_churn_risk,
        summary,
        recommended_action,
        model_name,
        enriched_at
    from {{ source('silver_genai', 'review_enrichments') }}
)
select
    r.review_id,
    r.order_id,
    r.customer_id,
    r.restaurant_id,
    r.rating,
    r.review_text,
    r.review_ts,
    r.review_date,
    e.sentiment,
    e.sentiment_score,
    e.primary_topic,
    e.urgency,
    e.is_churn_risk,
    e.summary as ai_summary,
    e.recommended_action,
    e.model_name as enrichment_model,
    e.enriched_at,
    iff(e.review_id is not null, true, false) as is_ai_enriched,
    r.updated_at,
    current_timestamp() as dbt_loaded_at
from reviews r
left join enrichments e
    on r.review_id = e.review_id
