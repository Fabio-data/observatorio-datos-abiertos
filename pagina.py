from html import escape
from pathlib import Path

import duckdb

SALIDA = Path("sitio")
REPO = "https://github.com/Fabio-data/observatorio-datos-abiertos"
MESES = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]

con = duckdb.connect("observatorio.duckdb", read_only=True)


def celda(valor):
    if isinstance(valor, tuple):
        texto, url = valor
        return f'<a href="{escape(url)}">{escape(texto)}</a>'
    if isinstance(valor, float):
        return f"{valor:.1f} %".replace(".", ",")
    if isinstance(valor, int):
        return f"{valor:,}".replace(",", ".")
    return escape(str(valor))


def tabla(titulo, encabezados, filas):
    cabeza = "".join(f'<th scope="col">{escape(e)}</th>' for e in encabezados)
    cuerpo = "".join(
        "<tr>" + "".join(f"<td>{celda(v)}</td>" for v in fila) + "</tr>"
        for fila in filas
    )
    return f"<table><caption>{escape(titulo)}</caption><thead><tr>{cabeza}</tr></thead><tbody>{cuerpo}</tbody></table>"


def desglose(columna):
    return con.sql(f"""
        select coalesce({columna}, 'Sin dato'), count(*),
            count(*) filter (estado = 'atrasado'),
            100 * count(*) filter (estado = 'atrasado') / count(*)
        from estado_conjuntos group by all order by 2 desc
    """).fetchall()


[(dia, total, atrasados)] = con.sql(
    "select max(fecha_foto), count(*), count(*) filter (estado = 'atrasado') from estado_conjuntos"
).fetchall()
fecha = f"{dia.day} de {MESES[dia.month - 1]} de {dia.year}"
porcentaje = celda(100 * atrasados / total)

mas_vistos = [
    ((nombre, f"https://www.datos.gov.co/d/{id}"), entidad, frecuencia, dias, vistas)
    for nombre, id, entidad, frecuencia, dias, vistas in con.sql("""
        select nombre, id, entidad, frecuencia, dias_sin_cambios, vistas
        from estado_conjuntos where estado = 'atrasado' order by vistas desc limit 20
    """).fetchall()
]

cambios = [
    (
        str(fecha_foto),
        (nombre, f"https://www.datos.gov.co/d/{id}"),
        ", ".join(agregadas) or "—",
        ", ".join(quitadas) or "—",
    )
    for fecha_foto, nombre, id, agregadas, quitadas in con.sql("""
        select fecha_foto, nombre, id, agregadas, quitadas from cambios_columnas
        where fecha_foto > (select max(fecha_foto) from estado_conjuntos) - 30
        order by fecha_foto desc, nombre limit 200
    """).fetchall()
]

conteos = ["Conjuntos", "Atrasados", "% atrasado"]
secciones = [
    tabla(
        "Según la frecuencia que prometen",
        ["Frecuencia", *conteos],
        desglose("frecuencia"),
    ),
    tabla("Por sector", ["Sector", *conteos], desglose("sector")),
    tabla(
        "Los 20 conjuntos atrasados que más se consultan",
        ["Conjunto", "Entidad", "Frecuencia", "Días sin cambios", "Vistas"],
        mas_vistos,
    ),
    tabla(
        "Conjuntos que cambiaron sus columnas en los últimos 30 días",
        ["Fecha", "Conjunto", "Agregadas", "Quitadas"],
        cambios,
    )
    if cambios
    else "<h2>Cambios de columnas</h2><p>Ningún conjunto cambió sus columnas en los últimos 30 días.</p>",
]

SALIDA.mkdir(exist_ok=True)
con.sql(f"copy (from estado_conjuntos order by id) to '{SALIDA / 'estado.csv'}'")
(SALIDA / "index.html").write_text(
    f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>¿Se actualizan los datos abiertos de Colombia?</title>
<meta name="description" content="El {porcentaje} de los conjuntos de datos.gov.co lleva más tiempo sin actualizarse del que promete su ficha.">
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
<p class="lead"><strong>{porcentaje}</strong> de los {celda(total)} conjuntos de datos.gov.co lleva más tiempo sin actualizarse del que promete su ficha.</p>
<p>Cada mañana reviso el catálogo completo del portal; esta foto es del {fecha}. Cuento un conjunto como atrasado cuando lleva más días sin cambios de los que dice su ficha, con algo de margen: 2 días si dice «Diaria», 35 si dice «Mensual» y 380 si dice «Anual».</p>
<p>Atrasado no siempre quiere decir roto. Muchos conjuntos se dejaron de publicar y nadie cambió la ficha, pero quien llega a buscarlos no tiene cómo saberlo.</p>
{"".join(secciones)}
</main>
<footer>
<p>Los datos salen del catálogo público de <a href="https://www.datos.gov.co">datos.gov.co</a>. Puedes <a href="estado.csv">descargar el estado de los {celda(total)} conjuntos en CSV</a> o <a href="{REPO}">ver cómo está hecho</a>. Lo hizo <a href="https://fabio-marulanda.netlify.app">Fabio Marulanda</a>.</p>
</footer>
</body>
</html>
""",
    encoding="utf-8",
)
print(f"{SALIDA / 'index.html'}: {atrasados} de {total} conjuntos atrasados")
