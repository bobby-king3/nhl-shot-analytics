with source as (
    select * from {{ source('nhl', 'raw_contracts') }}
)

select
    player_id,
    player_name,
    season_id as season,
    contract_id,
    team_abbrev,
    position,
    aav_usd,
    base_salary_usd,
    signing_bonus_usd,
    total_salary_usd,
    contract_status,
    expiry_status,
    start_season,
    end_season,
    two_way
from source
where not is_projected
