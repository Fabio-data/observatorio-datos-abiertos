with history as (
    select
        snapshot_date,
        id,
        name,
        schema,
        lag(schema) over (partition by id order by snapshot_date) as previous_schema
    from {{ ref('stg_snapshots') }}
)

select
    snapshot_date,
    id,
    name,
    list_filter(schema, lambda c: not list_contains(previous_schema, c)) as added,
    list_filter(previous_schema, lambda c: not list_contains(schema, c)) as removed
from history
where schema <> previous_schema
