-- Singular data quality test: fails if any delivered timestamp precedes order_ts.
select
    order_id,
    order_ts,
    delivered_ts
from {{ ref('fct_orders') }}
where delivered_ts is not null
  and delivered_ts < order_ts
