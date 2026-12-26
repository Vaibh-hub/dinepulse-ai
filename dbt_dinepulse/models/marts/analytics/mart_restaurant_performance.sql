with order_metrics as (
    select
        restaurant_id,
        count(*) as total_orders,
        count_if(is_delivered) as delivered_orders,
        count_if(is_cancelled) as cancelled_orders,
        round(sum(iff(is_delivered, total_usd, 0)), 2) as total_revenue_usd,
        round(avg(iff(is_delivered, total_usd, null)), 2) as avg_order_value_usd,
        round(avg(iff(is_delivered, delivery_duration_mins, null)), 2) as avg_delivery_mins,
        count(distinct customer_id) as unique_customers
    from {{ ref('fct_orders') }}
    group by 1
),
review_metrics as (
    select
        restaurant_id,
        count(*) as total_reviews,
        round(avg(rating), 2) as avg_rating,
        count_if(is_ai_enriched) as enriched_reviews,
        round(avg(sentiment_score), 3) as avg_sentiment_score,
        count_if(sentiment = 'negative') as negative_reviews,
        count_if(is_churn_risk = true) as churn_risk_reviews
    from {{ ref('fct_reviews') }}
    group by 1
)
select
    r.restaurant_id,
    r.restaurant_name,
    r.cuisine_type,
    r.city_id,
    r.city_name,
    r.state,
    r.price_tier,
    r.is_cloud_kitchen,
    r.total_menu_items,
    coalesce(o.total_orders, 0) as total_orders,
    coalesce(o.delivered_orders, 0) as delivered_orders,
    coalesce(o.cancelled_orders, 0) as cancelled_orders,
    coalesce(o.total_revenue_usd, 0) as total_revenue_usd,
    o.avg_order_value_usd,
    o.avg_delivery_mins,
    {{ safe_divide('o.cancelled_orders', 'o.total_orders', 4) }} as cancellation_rate,
    coalesce(o.unique_customers, 0) as unique_customers,
    coalesce(rv.total_reviews, 0) as total_reviews,
    rv.avg_rating,
    coalesce(rv.enriched_reviews, 0) as enriched_reviews,
    rv.avg_sentiment_score,
    coalesce(rv.negative_reviews, 0) as negative_reviews,
    coalesce(rv.churn_risk_reviews, 0) as churn_risk_reviews,
    current_timestamp() as dbt_loaded_at
from {{ ref('dim_restaurants') }} r
left join order_metrics o
    on r.restaurant_id = o.restaurant_id
left join review_metrics rv
    on r.restaurant_id = rv.restaurant_id
