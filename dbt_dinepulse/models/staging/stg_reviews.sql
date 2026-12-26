with source as (
    select * from {{ source('bronze', 'raw_reviews') }}
),
deduped as (
    select
        trim(review_id) as review_id,
        trim(order_id) as order_id,
        trim(customer_id) as customer_id,
        trim(restaurant_id) as restaurant_id,
        rating::number(2, 0) as rating,
        trim(review_text) as review_text,
        review_ts::timestamp_ntz as review_ts,
        review_ts::date as review_date,
        updated_at::timestamp_ntz as updated_at,
        _source_file,
        _ingested_at,
        row_number() over (
            partition by trim(review_id)
            order by updated_at desc, _ingested_at desc
        ) as rn
    from source
    where review_id is not null
)
select
    review_id,
    order_id,
    customer_id,
    restaurant_id,
    rating,
    review_text,
    review_ts,
    review_date,
    updated_at,
    _source_file,
    _ingested_at
from deduped
where rn = 1
