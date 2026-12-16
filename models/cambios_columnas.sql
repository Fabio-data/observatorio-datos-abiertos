with historial as (
    select
        fecha_foto,
        id,
        nombre,
        esquema,
        lag(esquema) over (partition by id order by fecha_foto) as esquema_anterior
    from {{ ref('stg_fotos') }}
)

select
    fecha_foto,
    id,
    nombre,
    list_filter(esquema, lambda c: not list_contains(esquema_anterior, c)) as agregadas,
    list_filter(esquema_anterior, lambda c: not list_contains(esquema, c)) as quitadas
from historial
where esquema <> esquema_anterior
