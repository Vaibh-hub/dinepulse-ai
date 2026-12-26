with customer_orders as (
    select
        customer_id,
        max(order_date) as last_order_date,
        count_if(is_delivered) as order_frequency,
        round(sum(iff(is_delivered, total_usd, 0)), 2) as monetary_value_usd,
        count_if(has_promo) as promo_orders
    from {{ ref('fct_orders') }}
    group by 1
),
ref_date as (
    select max(order_date) as max_order_date
    from {{ ref('fct_orders') }}
),
scored as (
    select
        c.customer_id,
        c.city_id,
        c.city_name,
        c.loyalty_tier,
        c.signup_date,
        co.last_order_date,
        datediff('day', co.last_order_date, rd.max_order_date) as recency_days,
        coalesce(co.order_frequency, 0) as frequency,
        coalesce(co.monetary_value_usd, 0) as monetary_usd,
        coalesce(co.promo_orders, 0) as promo_orders,
        case
            when co.order_frequency is null or co.order_frequency = 0 then 'inactive'
            when datediff('day', co.last_order_date, rd.max_order_date) <= 30
                 and co.order_frequency >= 5
                 and co.monetary_value_usd >= 200 then 'champion'
            when datediff('day', co.last_order_date, rd.max_order_date) <= 60
                 and co.order_frequency >= 3 then 'loyal'
            when datediff('day', co.last_order_date, rd.max_order_date) <= 90 then 'active'
            else 'at_risk'
        end as rfm_segment
    from {{ ref('dim_customers') }} c
    cross join ref_date rd
    left join customer_orders co
        on c.customer_id = co.customer_id
)
select
    *,
    current_timestamp() as dbt_loaded_at
from scored
