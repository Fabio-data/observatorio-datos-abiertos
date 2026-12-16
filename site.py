from html import escape
from pathlib import Path

import duckdb

OUT = Path("site")
REPO = "https://github.com/Fabio-data/observatorio-datos-abiertos"

con = duckdb.connect("observatorio.duckdb", read_only=True)


def cell(value):
    if isinstance(value, tuple):
        text, url = value
        return f'<a href="{escape(url)}">{escape(text)}</a>'
    if isinstance(value, float):
        return f"{value:.1f} %".replace(".", ",")
    if isinstance(value, int):
        return f"{value:,}".replace(",", ".")
    return escape(str(value))


def table(caption, headers, rows):
    head = "".join(f'<th scope="col">{escape(h)}</th>' for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{cell(v)}</td>" for v in row) + "</tr>" for row in rows
    )
    return f"<table><caption>{escape(caption)}</caption><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def breakdown(column):
    return con.sql(f"""
        select coalesce({column}, 'Sin dato'), count(*),
            count(*) filter (status = 'atrasado'),
            100 * count(*) filter (status = 'atrasado') / count(*)
        from dataset_status group by all order by 2 desc
    """).fetchall()


[(day, total, late)] = con.sql(
    "select max(snapshot_date), count(*), count(*) filter (status = 'atrasado') from dataset_status"
).fetchall()

most_viewed = [
    ((name, f"https://www.datos.gov.co/d/{id}"), entity, frequency, days, views)
    for name, id, entity, frequency, days, views in con.sql("""
        select name, id, entity, frequency, days_since_update, views
        from dataset_status where status = 'atrasado' order by views desc limit 20
    """).fetchall()
]

changes = [
    (
        str(date),
        (name, f"https://www.datos.gov.co/d/{id}"),
        ", ".join(added) or "—",
        ", ".join(removed) or "—",
    )
    for date, name, id, added, removed in con.sql("""
        select snapshot_date, name, id, added, removed from schema_changes
        where snapshot_date > (select max(snapshot_date) from dataset_status) - 30 order by snapshot_date desc, name limit 200
    """).fetchall()
]

headers = ["Conjuntos", "Atrasados", "% atrasado"]
sections = [
    table(
        "Por frecuencia declarada",
        ["Frecuencia", *headers],
        breakdown("frequency"),
    ),
    table("Por sector", ["Sector", *headers], breakdown("sector")),
    table(
        "Los 20 más consultados que están atrasados",
        ["Conjunto", "Entidad", "Frecuencia", "Días sin cambios", "Vistas"],
        most_viewed,
    ),
    table(
        "Cambios de columnas en los últimos 30 días",
        ["Fecha", "Conjunto", "Añadidas", "Quitadas"],
        changes,
    )
    if changes
    else "<h2>Cambios de columnas</h2><p>Ninguno en los últimos 30 días.</p>",
]

OUT.mkdir(exist_ok=True)
con.sql(f"copy (from dataset_status order by id) to '{OUT / 'estado.csv'}'")
(OUT / "index.html").write_text(
    f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>¿Se actualizan los datos abiertos de Colombia?</title>
<meta name="description" content="{cell(late / total * 100)} de los conjuntos de datos.gov.co está atrasado frente a la frecuencia que declara.">
<style>
  body {{ margin: 0 auto; max-width: 72rem; padding: 2rem 1rem; background: #0d1317; color: #eef1e8; font: 16px/1.6 system-ui, sans-serif; }}
  a {{ color: #f3a640; }}
  .lead {{ font-size: 1.4rem; }}
  .lead strong {{ color: #f3a640; font-size: 2.4rem; }}
  table {{ display: block; overflow-x: auto; border-collapse: collapse; margin: 2.5rem 0; }}
  caption {{ text-align: left; font-size: 1.25rem; font-weight: 700; padding-bottom: .5rem; }}
  th, td {{ padding: .4rem .8rem; border-bottom: 1px solid #24323b; text-align: left; vertical-align: top; }}
  th {{ background: #111a20; }}
  footer {{ color: #a9b3ad; font-size: .9rem; }}
</style>
</head>
<body>
<main>
<h1>¿Se actualizan los datos abiertos de Colombia?</h1>
<p class="lead"><strong>{cell(late / total * 100)}</strong> de los {cell(total)} conjuntos de datos.gov.co está atrasado frente a la frecuencia de actualización que declara.</p>
<p>Foto del catálogo del {day}. Un conjunto está atrasado cuando lleva más días sin cambios que su frecuencia declarada más un margen: 2 días para «Diaria», 35 para «Mensual», 380 para «Anual». Muchos están descontinuados sin que su ficha lo diga, así que atrasado no siempre significa roto.</p>
{"".join(sections)}
</main>
<footer>
<p>Fuente: catálogo de <a href="https://www.datos.gov.co">datos.gov.co</a>, consultado cada día. <a href="estado.csv">Estado de los {cell(total)} conjuntos (CSV)</a> · <a href="{REPO}">Código</a></p>
</footer>
</body>
</html>
""",
    encoding="utf-8",
)
print(f"{OUT / 'index.html'}: {late} of {total} late")
