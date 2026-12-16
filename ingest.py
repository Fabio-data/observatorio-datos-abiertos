from pathlib import Path

import duckdb

URL = "https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&only=dataset&limit=10000"
OUT = Path("data/snapshots")

con = duckdb.connect()
[(day,)] = con.sql("select (now() at time zone 'America/Bogota')::date").fetchall()
con.sql(
    f"create table raw as select unnest(results) as r, resultSetSize as total from read_json('{URL}', maximum_object_size=1000000000)"
)

[(got, total)] = con.sql(
    "select count(distinct r.resource.id), any_value(total) from raw"
).fetchall()
if got != total:
    # shortcut: one request returns at most 10,000 datasets, paginate with offset once the portal passes that.
    raise SystemExit(f"Got {got} of {total} datasets, not saving a partial snapshot.")

OUT.mkdir(parents=True, exist_ok=True)
con.sql(f"""
copy (
    select
        date '{day}' as snapshot_date,
        r.resource.id,
        r.resource.name,
        r.classification.domain_category as category,
        md['Información-de-la-Entidad_Nombre-de-la-Entidad'] as entity,
        md['Información-de-la-Entidad_Sector'] as sector,
        md['Información-de-Datos_Frecuencia-de-Actualización'] as frequency,
        r.resource.data_updated_at,
        r.resource.metadata_updated_at,
        r.resource.createdAt as created_at,
        r.resource.columns_field_name as columns,
        r.resource.columns_datatype as datatypes,
        r.resource.download_count as downloads,
        r.resource.page_views.page_views_total as views
    from (select r, map_from_entries(r.classification.domain_metadata) as md from raw)
) to '{OUT / f"{day}.parquet"}' (compression zstd, compression_level 19)
""")
print(f"{day}: {total} datasets")
