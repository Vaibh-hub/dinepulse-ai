{{
    config(
        materialized='incremental',
        unique_key=['order_date', 'city_id'],
        incremental_strategy='merge',
        cluster_by=['order_date', 'city_id']
    )
}}

with daily_orders as (
    select
        o.order_date,
        o.city_id,
        ci.city_name,
        ci.state,
        ci.delivery_zone_tier,
        count(*) as total_orders,
        count_if(o.is_delivered) as delivered_orders,
        count_if(o.is_cancelled) as cancelled_orders,
        count_if(o.is_refunded) as refunded_orders,
        count_if(o.is_on_time_delivery) as on_time_orders,
        round(sum(iff(o.is_delivered, o.total_usd, 0)), 2) as gmv_usd,
        round(sum(iff(o.is_delivered, o.discount_usd, 0)), 2) as total_discounts_usd,
        round(avg(iff(o.is_delivered, o.total_usd, null)), 2) as avg_order_value_usd,
        round(avg(iff(o.is_delivered, o.delivery_duration_mins, null)), 2) as avg_delivery_mins,
        count(distinct o.customer_id) as active_customers,
        count(distinct o.restaurant_id) as active_restaurants
    from {{ ref('fct_orders') }} o
    left join {{ ref('dim_cities') }} ci
        on o.city_id = ci.city_id
    {% if is_incremental() %}
        where o.order_date >= (
            select dateadd('day', -3, coalesce(max(order_date), '1900-01-01'::date))
            from {{ this }}
        )
    {% endif %}
    group by 1, 2, 3, 4, 5
)
select
    order_date,
    city_id,
    city_name,
    state,
    delivery_zone_tier,
    total_orders,
    delivered_orders,
    cancelled_orders,
    refunded_orders,
    on_time_orders,
    gmv_usd,
    total_discounts_usd,
    avg_order_value_usd,
    avg_delivery_mins,
    {{ safe_divide('cancelled_orders', 'total_orders', 4) }} as cancellation_rate,
    {{ safe_divide('on_time_orders', 'delivered_orders', 4) }} as on_time_delivery_rate,
    active_customers,
    active_restaurants,
    current_timestamp() as dbt_loaded_at
from daily_orders
