from pathlib import Path

import duckdb

URL = "https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&only=dataset&limit=10000"
CARPETA = Path("datos/fotos")

con = duckdb.connect()
[(dia,)] = con.sql("select (now() at time zone 'America/Bogota')::date").fetchall()
con.sql(
    f"create table crudo as select unnest(results) as r, resultSetSize as total from read_json('{URL}', maximum_object_size=1000000000)"
)

[(recibidos, total)] = con.sql(
    "select count(distinct r.resource.id), any_value(total) from crudo"
).fetchall()
if recibidos != total:
    # atajo: una llamada trae como máximo 10.000 conjuntos; si el portal pasa de ahí, hay que paginar con offset.
    raise SystemExit(
        f"Llegaron {recibidos} de {total} conjuntos. No guardo una foto incompleta."
    )

CARPETA.mkdir(parents=True, exist_ok=True)
con.sql(f"""
copy (
    select
        date '{dia}' as fecha_foto,
        r.resource.id,
        r.resource.name as nombre,
        r.classification.domain_category as categoria,
        md['Información-de-la-Entidad_Nombre-de-la-Entidad'] as entidad,
        md['Información-de-la-Entidad_Sector'] as sector,
        md['Información-de-Datos_Frecuencia-de-Actualización'] as frecuencia,
        r.resource.data_updated_at as datos_actualizados_en,
        r.resource.metadata_updated_at as ficha_actualizada_en,
        r.resource.createdAt as creado_en,
        r.resource.columns_field_name as columnas,
        r.resource.columns_datatype as tipos,
        r.resource.download_count as descargas,
        r.resource.page_views.page_views_total as vistas
    from (select r, map_from_entries(r.classification.domain_metadata) as md from crudo)
) to '{CARPETA / f"{dia}.parquet"}' (compression zstd, compression_level 19)
""")
print(f"{dia}: {total} conjuntos")
