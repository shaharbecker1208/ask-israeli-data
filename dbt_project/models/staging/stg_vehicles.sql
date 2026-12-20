-- One row per registered vehicle: typed, renamed to English, placeholders turned into NULLs.
select
    mispar_rechev                                   as plate_number,
    case sug_degem when 'P' then 'פרטי' when 'M' then 'מסחרי' end as vehicle_class,
    sug_degem                                       as model_type_code,
    cast(tozeret_cd as integer)                     as manufacturer_code,
    trim(tozeret_nm)                                as manufacturer_name,
    cast(degem_cd as integer)                       as model_code,
    degem_nm                                        as model_designation,
    trim(kinuy_mishari)                             as commercial_name,
    trim(ramat_gimur)                               as trim_level,
    cast(shnat_yitzur as integer)                   as production_year,
    degem_manoa                                     as engine_code,
    trim(sug_delek_nm)                              as fuel_type,
    trim(baalut)                                    as ownership_type,
    trim(tzeva_rechev)                              as color,
    cast(tzeva_cd as integer)                       as color_code,
    try_cast(kvutzat_zihum as integer)              as pollution_group,
    try_cast(ramat_eivzur_betihuty as integer)      as safety_equipment_level,
    -- 1900-01-01 is the source's placeholder for "never tested".
    nullif(try_cast(mivchan_acharon_dt as date), date '1900-01-01') as last_test_date,
    try_cast(tokef_dt as date)                      as license_valid_until,
    -- Published as 'YYYY-M' (e.g. '2025-1'); stored as the first day of that month.
    try_strptime(moed_aliya_lakvish || '-1', '%Y-%m-%d')::date as first_on_road_month,
    zmig_kidmi                                      as front_tire,
    zmig_ahori                                      as rear_tire,
    horaat_rishum                                   as registration_directive,
    nullif(misgeret, '00')                          as vin
from {{ source('raw', 'private_vehicles') }}
