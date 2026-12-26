with source as (
    select * from {{ source('bronze', 'raw_delivery_partners') }}
),
deduped as (
    select
        trim(partner_id) as partner_id,
        trim(full_name) as full_name,
        trim(city_id) as city_id,
        lower(trim(vehicle_type)) as vehicle_type,
        joined_date::date as joined_date,
        rating_baseline::number(4, 2) as rating_baseline,
        coalesce(is_active, false) as is_active,
        _source_file,
        _ingested_at,
        row_number() over (partition by trim(partner_id) order by _ingested_at desc) as rn
    from source
    where partner_id is not null
)
select
    partner_id,
    full_name,
    city_id,
    vehicle_type,
    joined_date,
    rating_baseline,
    is_active,
    _source_file,
    _ingested_at
from deduped
where rn = 1
