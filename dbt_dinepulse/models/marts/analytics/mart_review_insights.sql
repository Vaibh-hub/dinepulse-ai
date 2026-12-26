select
    r.review_date,
    rest.city_name,
    rest.cuisine_type,
    coalesce(r.sentiment, 'unenriched') as sentiment,
    coalesce(r.primary_topic, 'unenriched') as primary_topic,
    coalesce(r.urgency, 'unknown') as urgency,
    count(*) as review_count,
    round(avg(r.rating), 2) as avg_rating,
    round(avg(r.sentiment_score), 3) as avg_sentiment_score,
    count_if(r.is_churn_risk = true) as churn_risk_count,
    count_if(r.is_ai_enriched) as ai_enriched_count,
    current_timestamp() as dbt_loaded_at
from {{ ref('fct_reviews') }} r
left join {{ ref('dim_restaurants') }} rest
    on r.restaurant_id = rest.restaurant_id
group by 1, 2, 3, 4, 5, 6
