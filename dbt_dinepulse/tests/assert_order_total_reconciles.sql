-- Singular data quality test: fails if any order total deviates from
-- subtotal + delivery_fee + tax - discount by more than $0.05 rounding tolerance.
select
    order_id,
    subtotal_usd,
    delivery_fee_usd,
    tax_usd,
    discount_usd,
    total_usd,
    round(greatest(0, subtotal_usd + delivery_fee_usd + tax_usd - discount_usd), 2) as expected_total_usd
from {{ ref('fct_orders') }}
where abs(
    total_usd - round(greatest(0, subtotal_usd + delivery_fee_usd + tax_usd - discount_usd), 2)
) > 0.05
