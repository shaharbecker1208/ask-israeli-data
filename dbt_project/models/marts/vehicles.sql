-- One row per vehicle on the road, enriched with its model's specs and emissions.
-- This is the main table for questions about "cars in Israel".
select
    v.plate_number,
    v.vehicle_class,
    m.brand,
    v.commercial_name,
    v.manufacturer_name,
    m.manufacturer_country,
    v.production_year,
    v.fuel_type,
    m.propulsion_technology,
    m.body_type,
    v.ownership_type,
    v.color,
    v.trim_level,
    m.engine_cc,
    m.horsepower,
    m.total_weight_kg,
    m.seats,
    m.doors,
    m.is_automatic,
    m.drive_type,
    m.co2_wltp_g_km,
    m.green_index,
    v.pollution_group,
    m.safety_score,
    v.safety_equipment_level,
    m.airbags,
    e.tow_hook,
    v.first_on_road_month,
    v.last_test_date,
    v.license_valid_until,
    v.front_tire,
    v.manufacturer_code,
    v.model_code,
    v.model_designation
from {{ ref('stg_vehicles') }} as v
left join {{ ref('stg_vehicle_extras') }} as e
    on e.plate_number = v.plate_number
-- About 0.03% of vehicles have no catalogue entry; they keep NULL model specs.
left join {{ ref('stg_car_models') }} as m
    on  m.model_type_code   = v.model_type_code
    and m.manufacturer_code = v.manufacturer_code
    and m.model_code        = v.model_code
    and m.production_year   = v.production_year
