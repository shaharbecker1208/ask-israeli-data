-- Extra per-vehicle columns published in a separate "continuation" file.
select
    mispar_rechev                       as plate_number,
    trim(grira_nm)                      as tow_hook,
    kod_omes_tzmig_kidmi                as front_tire_load_index,
    kod_omes_tzmig_ahori                as rear_tire_load_index,
    kod_mehirut_tzmig_kidmi             as front_tire_speed_rating,
    kod_mehirut_tzmig_ahori             as rear_tire_speed_rating
from {{ source('raw', 'private_vehicles_extra') }}
