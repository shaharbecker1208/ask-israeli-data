-- Model catalogue, one row per model type + manufacturer + model code + production year.
-- Only the columns useful for questions are kept (the source has 94).
with source as (
    select * from {{ source('raw', 'car_models') }}
)

select
    sug_degem                                       as model_type_code,
    case sug_degem when 'P' then 'פרטי' when 'M' then 'מסחרי' end as vehicle_class,
    cast(tozeret_cd as integer)                     as manufacturer_code,
    trim(tozeret_nm)                                as manufacturer_name,
    trim(tozar)                                     as brand,
    trim(tozeret_eretz_nm)                          as manufacturer_country,
    cast(degem_cd as integer)                       as model_code,
    degem_nm                                        as model_designation,
    trim(kinuy_mishari)                             as commercial_name,
    trim(ramat_gimur)                               as trim_level,
    cast(shnat_yitzur as integer)                   as production_year,
    trim(merkav)                                    as body_type,
    -- 'לא ידוע קוד' means "unknown code" in the source.
    nullif(trim(delek_nm), 'לא ידוע קוד')           as fuel_type,
    trim(technologiat_hanaa_nm)                     as propulsion_technology,
    nullif(trim(hanaa_nm), 'לא ידוע קוד')           as drive_type,
    -- 0 means "not reported" for these physical measures.
    nullif(try_cast(nefah_manoa as integer), 0)     as engine_cc,
    nullif(try_cast(koah_sus as integer), 0)        as horsepower,
    nullif(try_cast(mishkal_kolel as integer), 0)   as total_weight_kg,
    nullif(try_cast(mispar_dlatot as integer), 0)   as doors,
    nullif(try_cast(mispar_moshavim as integer), 0) as seats,
    automatic_ind = '1'                             as is_automatic,
    try_cast(mispar_kariot_avir as integer)         as airbags,
    try_cast(CO2_WLTP as double)                    as co2_wltp_g_km,
    try_cast(NOX_WLTP as double)                    as nox_wltp_mg_km,
    try_cast(PM_WLTP as double)                     as pm_wltp_mg_km,
    -- 999 is the source's placeholder for "no green index".
    nullif(try_cast(madad_yarok as double), 999)    as green_index,
    try_cast(kvutzat_zihum as integer)              as pollution_group,
    try_cast(nikud_betihut as double)               as safety_score,
    try_cast(ramat_eivzur_betihuty as integer)      as safety_equipment_level,
    nitur_merhak_milfanim_ind = '1'                 as has_distance_monitoring,
    bakarat_stiya_menativ_ind = '1'                 as has_lane_departure_control,
    zihuy_holchey_regel_ind = '1'                   as has_pedestrian_detection,
    bakarat_shyut_adaptivit_ind = '1'               as has_adaptive_cruise_control,
    matzlemat_reverse_ind = '1'                     as has_reverse_camera
from source
