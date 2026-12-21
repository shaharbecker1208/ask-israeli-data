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
    -- 0 means "not reported" for these physical measures. Values that cannot be
    -- true are set to NULL as well (see the data-cleaning notes in README.md):
    -- an engine size on an electric car, or a few cc on any car.
    case when trim(technologiat_hanaa_nm) <> 'רכב חשמלי' and try_cast(nefah_manoa as integer) >= 50
         then try_cast(nefah_manoa as integer) end  as engine_cc,
    -- The field holds 3 digits, so 999 means "999 or more" (e.g. Ferrari SF90,
    -- about 1,000 hp in reality): not a real figure.
    case when try_cast(koah_sus as integer) between 1 and 998
         then try_cast(koah_sus as integer) end     as horsepower,
    -- Gross weight under 600 kg (an Audi Q7 at 286 kg) is a typo, not a car.
    case when try_cast(mishkal_kolel as integer) >= 600
         then try_cast(mishkal_kolel as integer) end as total_weight_kg,
    nullif(try_cast(mispar_dlatot as integer), 0)   as doors,
    nullif(try_cast(mispar_moshavim as integer), 0) as seats,
    automatic_ind = '1'                             as is_automatic,
    try_cast(mispar_kariot_avir as integer)         as airbags,
    -- Electric cars emit no CO2 at the tailpipe; a handful are reported with a value.
    -- Under 5 g/km is below even the cleanest plug-in hybrid.
    case when trim(technologiat_hanaa_nm) <> 'רכב חשמלי' and try_cast(CO2_WLTP as double) >= 5
         then try_cast(CO2_WLTP as double) end      as co2_wltp_g_km,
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
