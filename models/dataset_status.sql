select
    s.snapshot_date,
    s.id,
    s.name,
    s.entity,
    s.sector,
    s.frequency,
    s.data_updated_on,
    s.snapshot_date - s.data_updated_on as days_since_update,
    f.max_days,
    case
        when f.max_days is null then 'sin_frecuencia'
        when s.snapshot_date - s.data_updated_on > f.max_days then 'atrasado'
        else 'al_dia'
    end as status,
    s.views,
    s.downloads
from {{ ref('stg_snapshots') }} as s
left join {{ ref('frequencies') }} as f on s.frequency = f.frequency
qualify s.snapshot_date = max(s.snapshot_date) over ()
