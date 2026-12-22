{{
    config(
        materialized='table'
    )
}}

select
    player_id,
    player_name,
    season,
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
from {{ ref('stg_contracts') }}
