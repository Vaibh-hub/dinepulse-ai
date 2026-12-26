with source as (
    select * from {{ source('bronze', 'raw_cities') }}
),
deduped as (
    select
        trim(city_id) as city_id,
        trim(city_name) as city_name,
        trim(state) as state,
        trim(country) as country,
        trim(timezone) as timezone,
        lower(trim(delivery_zone_tier)) as delivery_zone_tier,
        lower(trim(population_band)) as population_band,
        _source_file,
        _ingested_at,
        row_number() over (partition by trim(city_id) order by _ingested_at desc) as rn
    from source
    where city_id is not null
)
select
    city_id,
    city_name,
    state,
    country,
    timezone,
    delivery_zone_tier,
    population_band,
    _source_file,
    _ingested_at
from deduped
where rn = 1
