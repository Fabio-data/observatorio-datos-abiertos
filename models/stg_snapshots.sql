select
    snapshot_date,
    id,
    name,
    entity,
    sector,
    frequency,
    (data_updated_at at time zone 'America/Bogota')::date as data_updated_on,
    views,
    downloads,
    list_sort(list_transform(list_zip(columns, datatypes), lambda c: c[1] || ':' || c[2])) as schema
from {{ source('datos_gov_co', 'snapshots') }}
