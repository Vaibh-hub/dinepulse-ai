with source as (
    select * from {{ source('bronze', 'raw_orders') }}
),
deduped as (
    select
        trim(order_id) as order_id,
        trim(customer_id) as customer_id,
        trim(restaurant_id) as restaurant_id,
        trim(partner_id) as partner_id,
        trim(city_id) as city_id,
        order_ts::timestamp_ntz as order_ts,
        order_ts::date as order_date,
        delivered_ts::timestamp_ntz as delivered_ts,
        lower(trim(status)) as order_status,
        lower(trim(payment_method)) as payment_method,
        coalesce(subtotal_usd, 0)::number(10, 2) as subtotal_usd,
        coalesce(delivery_fee_usd, 0)::number(10, 2) as delivery_fee_usd,
        coalesce(discount_usd, 0)::number(10, 2) as discount_usd,
        coalesce(tax_usd, 0)::number(10, 2) as tax_usd,
        coalesce(total_usd, 0)::number(10, 2) as total_usd,
        nullif(upper(trim(promo_code)), '') as promo_code,
        updated_at::timestamp_ntz as updated_at,
        _source_file,
        _ingested_at,
        row_number() over (
            partition by trim(order_id)
            order by updated_at desc, _ingested_at desc
        ) as rn
    from source
    where order_id is not null
)
select
    order_id,
    customer_id,
    restaurant_id,
    partner_id,
    city_id,
    order_ts,
    order_date,
    delivered_ts,
    iff(
        delivered_ts is not null,
        datediff('minute', order_ts, delivered_ts),
        null
    ) as delivery_duration_mins,
    order_status,
    payment_method,
    subtotal_usd,
    delivery_fee_usd,
    discount_usd,
    tax_usd,
    total_usd,
    promo_code,
    updated_at,
    _source_file,
    _ingested_at
from deduped
where rn = 1
