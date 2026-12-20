-- The model catalogue with how many of each model are on the road today.
-- Use for questions about models and specs (including models with few or no cars left).
with on_road as (
    select model_type_code, manufacturer_code, model_code, production_year,
           count(*) as vehicles_on_road
    from {{ ref('stg_vehicles') }}
    group by all
)

select
    m.*,
    coalesce(r.vehicles_on_road, 0) as vehicles_on_road
from {{ ref('stg_car_models') }} as m
left join on_road as r
    using (model_type_code, manufacturer_code, model_code, production_year)
