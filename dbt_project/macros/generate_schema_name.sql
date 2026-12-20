{#
  Use the configured schema name as-is ("staging", "marts") instead of dbt's
  default "<target>_<custom>" (e.g. "main_marts"). Short, stable names matter
  here because the LLM writes SQL against them.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- else -%}
        {{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
