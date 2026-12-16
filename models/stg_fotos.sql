select
    fecha_foto,
    id,
    nombre,
    entidad,
    sector,
    frecuencia,
    (datos_actualizados_en at time zone 'America/Bogota')::date as actualizado_el,
    vistas,
    descargas,
    list_sort(list_transform(list_zip(columnas, tipos), lambda c: c[1] || ':' || c[2])) as esquema
from {{ source('datos_gov_co', 'fotos') }}
