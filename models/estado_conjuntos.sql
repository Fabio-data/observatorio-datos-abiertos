select
    foto.fecha_foto,
    foto.id,
    foto.nombre,
    foto.entidad,
    foto.sector,
    foto.frecuencia,
    foto.actualizado_el,
    foto.fecha_foto - foto.actualizado_el as dias_sin_cambios,
    regla.dias_maximos,
    case
        when regla.dias_maximos is null then 'sin_frecuencia'
        when foto.fecha_foto - foto.actualizado_el > regla.dias_maximos then 'atrasado'
        else 'al_dia'
    end as estado,
    foto.vistas,
    foto.descargas
from {{ ref('stg_fotos') }} as foto
left join {{ ref('frecuencias') }} as regla on foto.frecuencia = regla.frecuencia
qualify foto.fecha_foto = max(foto.fecha_foto) over ()
