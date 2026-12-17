select * from {{ ref('airport_weather') }} where observation_count < 0
