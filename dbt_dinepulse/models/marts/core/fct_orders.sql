{{
    config(
        materialized='incremental',
        unique_key='order_id',
        incremental_strategy='merge',
        cluster_by=['order_date', 'city_id'],
        on_schema_change='sync_all_columns'
    )
}}

with orders as (
    select *
    from {{ ref('stg_orders') }}
    {% if is_incremental() %}
        where updated_at >= (
            select dateadd('day', -2, coalesce(max(updated_at), '1900-01-01'::timestamp_ntz))
            from {{ this }}
        )
    {% endif %}
)
select
    o.order_id,
    o.customer_id,
    o.restaurant_id,
    o.partner_id,
    o.city_id,
    o.order_ts,
    o.order_date,
    o.delivered_ts,
    o.delivery_duration_mins,
    iff(o.order_status = 'delivered' and o.delivery_duration_mins <= 45, true, false) as is_on_time_delivery,
    iff(o.order_status = 'delivered', true, false) as is_delivered,
    iff(o.order_status = 'cancelled', true, false) as is_cancelled,
    iff(o.order_status = 'refunded', true, false) as is_refunded,
    o.order_status,
    o.payment_method,
    o.subtotal_usd,
    o.delivery_fee_usd,
    o.discount_usd,
    o.tax_usd,
    o.total_usd,
    o.promo_code,
    iff(o.promo_code is not null, true, false) as has_promo,
    o.updated_at,
    current_timestamp() as dbt_loaded_at
from orders o
