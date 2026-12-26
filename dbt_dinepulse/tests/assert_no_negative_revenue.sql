-- Singular data quality test: fails if any order contains negative financial values.
select
    order_id,
    subtotal_usd,
    delivery_fee_usd,
    discount_usd,
    tax_usd,
    total_usd
from {{ ref('fct_orders') }}
where subtotal_usd < 0
   or delivery_fee_usd < 0
   or discount_usd < 0
   or tax_usd < 0
   or total_usd < 0
