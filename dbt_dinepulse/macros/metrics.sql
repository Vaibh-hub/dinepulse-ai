{% macro safe_divide(numerator, denominator, precision=4) -%}
    ROUND(
        IFF({{ denominator }} = 0 OR {{ denominator }} IS NULL, NULL, ({{ numerator }}::FLOAT / {{ denominator }}::FLOAT)),
        {{ precision }}
    )
{%- endmacro %}
