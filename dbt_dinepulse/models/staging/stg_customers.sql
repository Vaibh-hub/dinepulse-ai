with source as (
    select * from {{ source('bronze', 'raw_customers') }}
),
deduped as (
    select
        trim(customer_id) as customer_id,
        trim(full_name) as full_name,
        lower(trim(email)) as email,
        trim(phone) as phone,
        trim(city_id) as city_id,
        signup_date::date as signup_date,
        lower(trim(loyalty_tier)) as loyalty_tier,
        coalesce(is_active, false) as is_active,
        _source_file,
        _ingested_at,
        row_number() over (partition by trim(customer_id) order by _ingested_at desc) as rn
    from source
    where customer_id is not null
)
select
    customer_id,
    full_name,
    email,
    phone,
    city_id,
    signup_date,
    loyalty_tier,
    is_active,
    _source_file,
    _ingested_at
from deduped
where rn = 1
