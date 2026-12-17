import json
import shutil
from datetime import datetime, timedelta, timezone
from html import escape
from math import log1p
from pathlib import Path

import duckdb

SALIDA = Path("sitio")
ESTATICOS = Path("estaticos")
REPO = "https://github.com/Fabio-data/observatorio-datos-abiertos"
SITIO = "https://fabio-data.github.io/observatorio-datos-abiertos/"
PORTAFOLIO = "https://fabio-marulanda.netlify.app"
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
MARCAS = [
    (0, "hoy", ""),
    (7, "1 semana", "ancho"),
    (30, "1 mes", ""),
    (182, "6 meses", "ancho"),
    (365, "1 año", ""),
    (730, "2 años", "ancho"),
    (1826, "5 años", "ancho"),
    (3652, "10 años", "ancho"),
]
ATAJOS = ["COVID", "IDEAM", "Universidad del Quindío", "Medellín", "Bogotá"]
COLOR = ["var(--n0)", "var(--n1)", "var(--n2)", "var(--n3)"]
FAVICON = (
    "data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'>"
    "<rect width='16' height='16' rx='3' fill='%230d1317'/>"
    "<rect x='3' y='3' width='4.5' height='4.5' rx='1' fill='%23536470'/>"
    "<rect x='8.5' y='3' width='4.5' height='4.5' rx='1' fill='%23b0742c'/>"
    "<rect x='3' y='8.5' width='4.5' height='4.5' rx='1' fill='%23f3a640'/>"
    "<rect x='8.5' y='8.5' width='4.5' height='4.5' rx='1' fill='%23f3a640'/></svg>"
)

con = duckdb.connect("observatorio.duckdb", read_only=True)
# nivel: 0 sin plazo, 1 al día, 2 atrasado, 3 más del triple de su plazo
con.execute("""
    create temp view base as
    select *, case estado when 'sin_frecuencia' then 0 when 'al_dia' then 1
        else 2 + (dias_sin_cambios > 3 * dias_maximos)::int end as nivel
    from estado_conjuntos
""")


def num(n):
    return f"{round(n):,}".replace(",", ".")


def pct(parte, total):
    return f"{100 * parte / total:.1f} %".replace(".", ",")


def veces(dias, plazo):
    x = dias / plazo
    return f"{num(x)}×" if x >= 10 else f"{x:.1f}×".replace(".", ",")


def dias(n):
    return "1 día" if n == 1 else f"{num(n)} días"


def enlace(id, nombre):
    return f'<a href="https://www.datos.gov.co/d/{escape(id)}" target="_blank" rel="noopener">{escape(nombre)}</a>'


def tabla(titulo, columnas, filas):
    cabeza = "".join(f'<th scope="col" class="{c}">{t}</th>' for t, c in columnas)
    cuerpo = "".join(
        "<tr>"
        + "".join(
            f'<td class="{c}">{v}</td>'
            if c == "c"
            else f'<td class="{c}" data-l="{t}">{v}</td>'
            for (t, c), v in zip(columnas, fila, strict=True)
        )
        + "</tr>"
        for fila in filas
    )
    return (
        f'<div class="marco"><table class="tabla"><caption class="sr-only">{titulo}</caption>'
        f"<thead><tr>{cabeza}</tr></thead><tbody>{cuerpo}</tbody></table></div>"
    )


[(dia, fotos, primera)] = con.sql(
    "select max(fecha_foto), count(distinct fecha_foto), min(fecha_foto) from stg_fotos"
).fetchall()
fecha = f"{dia.day} de {MESES[dia.month - 1]} de {dia.year}"
# El informe se genera justo después de la foto. Colombia está en UTC-5 todo el año.
ahora = datetime.now(timezone(timedelta(hours=-5)))
hora = f"{ahora.hour % 12 or 12}:{ahora.minute:02d} {'a.' if ahora.hour < 12 else 'p.'}&nbsp;m."
tomada = f", tomada a las {hora}" if ahora.date() == dia else ""
niveles = dict(con.sql("select nivel, count(*) from base group by nivel").fetchall())
n0, n1, n2, n3 = (niveles.get(i, 0) for i in range(4))
total = n0 + n1 + n2 + n3
porcentaje = pct(n2 + n3, total)

frecuencias = con.sql("""
    select frecuencia, dias_maximos, count(*), count(*) filter (nivel >= 2), median(dias_sin_cambios)
    from base where nivel > 0 group by frecuencia, dias_maximos order by dias_maximos
""").fetchall()
fila_de = {f: i for i, (f, *_) in enumerate(frecuencias)}

# El orden llena el tanque desde abajo: primero los más atrasados respecto a su plazo.
entidades = {}
conjuntos = [
    [
        id,
        nombre,
        entidades.setdefault(entidad, len(entidades)),
        fila_de.get(frecuencia, -1),
        d,
        nivel,
        vistas,
    ]
    for id, nombre, entidad, frecuencia, d, nivel, vistas in con.sql("""
        select id, nombre, entidad, frecuencia, dias_sin_cambios, nivel, vistas from base
        order by nivel = 0, nivel desc, dias_sin_cambios / dias_maximos desc, vistas desc, id
    """).fetchall()
]
dmax = max(3652, *(c[4] for c in conjuntos)) * 1.02


def x(d):
    return f"{log1p(d) / log1p(dmax):.4f}"


filas_franjas = "".join(
    f'<div class="f-nombre" style="grid-row:{i}"><b>{escape(f)}</b><span>{num(n)} conjuntos</span></div>'
    f'<div class="f-pista" style="grid-row:{i}"><span class="plazo{" al-final" if log1p(p) / log1p(dmax) > 0.6 else ""}"'
    f' style="--x:{x(p)}"><span>plazo {p} d</span></span></div>'
    f'<div class="f-dato" style="grid-row:{i}"><b>{pct(a, n)}</b><span>atrasado</span></div>'
    for i, (f, p, n, a, _) in enumerate(frecuencias, 1)
)
marcas = "".join(
    f'<span class="{c}" style="--x:{x(d)}" data-t="{t}"></span>' for d, t, c in MARCAS
)

sectores = con.sql("""
    select coalesce(sector, 'Sin sector en la ficha'), count(*), count(*) filter (nivel = 3),
        count(*) filter (nivel = 2), count(*) filter (nivel = 1), count(*) filter (nivel = 0)
    from base group by 1 order by 2 desc, 1
""").fetchall()
visibles = sectores[:12]
if resto := sectores[12:]:
    visibles.append(
        (
            f"Otros {len(resto)} sectores",
            *(sum(c) for c in list(zip(*resto, strict=True))[1:]),
        )
    )
tope = max(s[1] for s in visibles)
barras = "".join(
    f'<li tabindex="0" data-s="{escape(s)}" data-n="{n},{a3},{a2},{a1}">'
    f'<span class="b-nombre">{escape(s)}</span>'
    f'<span class="sr-only">: {num(n)} conjuntos; atrasados:</span>'
    f'<span class="b-barra" style="width:{100 * (n - a0) / tope:.2f}%" aria-hidden="true">'
    + "".join(
        f'<i style="flex-grow:{v};background:{COLOR[k]}"></i>'
        for k, v in ((3, a3), (2, a2), (1, a1))
        if v
    )
    + f'</span><span class="b-dato">{pct(a3 + a2, n)}</span></li>'
    for s, n, a3, a2, a1, a0 in visibles
)

consultados = con.sql("""
    select id, nombre, entidad, frecuencia, dias_sin_cambios, dias_maximos, vistas
    from base where nivel >= 2 order by vistas desc limit 20
""").fetchall()

cambios = con.sql("""
    select id, nombre, fecha_foto, agregadas, quitadas from cambios_columnas
    where fecha_foto > (select max(fecha_foto) from estado_conjuntos) - 30
    order by fecha_foto desc, nombre limit 200
""").fetchall()
if fotos < 2:
    bloque_cambios = (
        '<div class="vacio"><p><strong>Todavía no hay con qué comparar.</strong></p>'
        f"<p>Este registro compara cada foto del catálogo con la anterior, y por ahora hay una sola: la del {fecha}. "
        "Desde la segunda, cada conjunto que agregue o quite columnas aparecerá aquí.</p></div>"
    )
elif not cambios:
    bloque_cambios = (
        '<div class="vacio"><p><strong>Ningún conjunto cambió sus columnas en los últimos 30 días.</strong></p>'
        f"<p>Comparo cada foto con la anterior desde el {primera.day} de {MESES[primera.month - 1]} de {primera.year}.</p></div>"
    )
else:
    bloque_cambios = tabla(
        "Conjuntos que cambiaron sus columnas en los últimos 30 días",
        [("Conjunto", "c"), ("Fecha", "r"), ("Agregadas", ""), ("Quitadas", "")],
        [
            (
                enlace(i, nom),
                f"{f.day}/{f.month}",
                escape(", ".join(ag)) or "—",
                escape(", ".join(qu)) or "—",
            )
            for i, nom, f, ag, qu in cambios
        ],
    )

descripcion = (
    f"{porcentaje} de los {num(total)} conjuntos de datos.gov.co lleva más tiempo sin actualizarse "
    "del que promete su propia ficha. Un informe que se renueva cada día."
)
css = (ESTATICOS / "estilo.css").read_text(encoding="utf-8")
js = (ESTATICOS / "app.js").read_text(encoding="utf-8")

SALIDA.mkdir(exist_ok=True)
shutil.copytree(
    ESTATICOS,
    SALIDA,
    ignore=shutil.ignore_patterns("*.css", "*.js"),
    dirs_exist_ok=True,
)
con.sql(
    f"copy (select * exclude (nivel) from base order by id) to '{SALIDA / 'estado.csv'}'"
)
(SALIDA / "datos.json").write_text(
    json.dumps(
        {
            "entidades": list(entidades),
            "frecuencias": [[f, p] for f, p, *_ in frecuencias],
            "conjuntos": conjuntos,
            "dmax": dmax,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    ),
    encoding="utf-8",
)
(SALIDA / "index.html").write_text(
    f"""<!DOCTYPE html>
<html lang="es-CO">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>¿Se actualizan los datos abiertos de Colombia?</title>
<meta name="description" content="{descripcion}">
<meta name="theme-color" content="#0d1317">
<link rel="canonical" href="{SITIO}">
<link rel="icon" href="{FAVICON}">
<meta property="og:type" content="website">
<meta property="og:locale" content="es_CO">
<meta property="og:title" content="¿Se actualizan los datos abiertos de Colombia?">
<meta property="og:description" content="{descripcion}">
<meta property="og:url" content="{SITIO}">
<meta property="og:image" content="{SITIO}og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Una cuadrícula de miles de cuadros, casi toda en ámbar: cada cuadro es un conjunto de datos.gov.co y el ámbar marca los atrasados.">
<meta name="twitter:card" content="summary_large_image">
<link rel="preload" href="fuentes/instrument-sans.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="fuentes/martian-mono.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="datos.json" as="fetch" crossorigin>
<style>{css}</style>
</head>
<body>
<a class="skip" href="#contenido">Saltar al informe</a>
<header class="wrap top">
<a class="brand" href="{PORTAFOLIO}">fabio<span>.refinery</span></a>
<nav aria-label="Enlaces del informe">
<a href="#metodo">Método</a>
<a href="estado.csv" download>CSV</a>
<a href="{REPO}">Código</a>
</nav>
</header>
<main id="contenido">
<section class="wrap hero" aria-labelledby="titulo">
<div class="hero-texto">
<h1 id="titulo">¿Se actualizan los datos abiertos de Colombia?</h1>
<p class="respuesta">La mayoría, no. <strong id="cifra">{porcentaje}</strong> de los {num(total)} conjuntos de datos.gov.co lleva más tiempo sin actualizarse del que promete su propia ficha.</p>
<ul class="leyenda" aria-label="Cómo se reparten los {num(total)} conjuntos">
<li><i class="m n3"></i><span>Más del triple de su plazo</span><b>{num(n3)}</b></li>
<li><i class="m n2"></i><span>Atrasado, menos del triple</span><b>{num(n2)}</b></li>
<li><i class="m n1"></i><span>Al día</span><b>{num(n1)}</b></li>
<li><i class="m n0"></i><span>Sin frecuencia en la ficha</span><b>{num(n0)}</b></li>
</ul>
<p class="pulso"><span class="punto" aria-hidden="true"></span><span>Foto del {fecha}{tomada} · se renueva una vez al día</span></p>
</div>
<div class="tanque">
<div class="campo">
<label class="sr-only" for="q">Busca un conjunto o una entidad</label>
<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
<input id="q" type="search" placeholder="Busca un conjunto o una entidad" autocomplete="off" spellcheck="false">
</div>
<div class="atajos"><span>Prueba con</span>{"".join(f'<button type="button" data-q="{a}" aria-pressed="false">{a}</button>' for a in ATAJOS)}</div>
<p class="resumen" id="resumen" aria-live="polite"></p>
<figure>
<div class="lienzo" aria-busy="true">
<canvas id="cuadricula" data-n="{total}" role="img" aria-label="Cuadrícula de {num(total)} cuadros, uno por conjunto, llena desde abajo: {num(n3)} llevan más del triple de su plazo, {num(n2)} están atrasados, {num(n1)} al día y {num(n0)} no declaran frecuencia."></canvas>
</div>
<p class="aviso" id="sin-datos" hidden>No pude cargar el detalle de cada conjunto. Las cifras de esta página siguen valiendo y puedes <a href="estado.csv">descargarlas en CSV</a>.</p>
<figcaption>Cada cuadro es un conjunto de datos. Los más atrasados respecto a su plazo quedan abajo. <span class="con-cursor">Pasa el cursor para ver cuál es; haz clic para abrirlo en datos.gov.co.</span><span class="con-dedo">Toca un cuadro para ver cuál es y tócalo otra vez para abrirlo.</span></figcaption>
</figure>
<ol class="lista" id="lista" aria-label="Conjuntos que coinciden"></ol>
<button class="mas" id="mas" type="button" hidden></button>
</div>
</section>

<section class="wrap bloque" aria-labelledby="t-promesas">
<div class="cabeza">
<h2 id="t-promesas">Lo que prometen contra lo que pasa</h2>
<p>Cada punto es un conjunto, puesto según los días que lleva sin cambios. La línea de cada fila marca el plazo que permite su frecuencia: lo que queda a su derecha está atrasado.</p>
</div>
<div class="franjas" style="--filas:{len(frecuencias)}">
{filas_franjas}
<canvas id="franjas" role="img" aria-label="Puntos por frecuencia prometida según los días sin cambios; el detalle está en la tabla que sigue."></canvas>
<div class="f-capa" aria-hidden="true">{marcas}</div>
</div>
<p class="nota">La escala de días es logarítmica: cada tramo hacia la derecha cubre más tiempo que el anterior. Así caben en una misma fila los que van un día tarde y los que llevan una década quietos.</p>
<details>
<summary>Ver los números de cada frecuencia</summary>
{tabla("Conjuntos por frecuencia prometida", [("Frecuencia", "c"), ("Plazo", "n"), ("Conjuntos", "n"), ("Mediana sin cambios", "n"), ("Atrasados", "n"), ("% atrasado", "n")], [(escape(f), dias(p), num(n), dias(m), num(a), pct(a, n)) for f, p, n, a, m in frecuencias])}
</details>
</section>

<section class="wrap bloque" aria-labelledby="t-sectores">
<div class="cabeza">
<h2 id="t-sectores">Por sector</h2>
<p>El largo de cada barra es cuántos conjuntos publica el sector; el color, en qué estado están. A la derecha, el porcentaje de atrasados.</p>
</div>
<ul class="clave" aria-hidden="true"><li><i class="m n3"></i>Más del triple de su plazo</li><li><i class="m n2"></i>Atrasado, menos del triple</li><li><i class="m n1"></i>Al día</li></ul>
<ol class="barras">{barras}</ol>
<details>
<summary>Ver los {len(sectores)} sectores</summary>
{tabla("Conjuntos por sector", [("Sector", "c"), ("Conjuntos", "n"), ("Atrasados", "n"), ("% atrasado", "n"), ("Más del triple", "n")], [(escape(s), num(n), num(a3 + a2), pct(a3 + a2, n), num(a3)) for s, n, a3, a2, _, _ in sectores])}
</details>
</section>

<section class="wrap bloque" aria-labelledby="t-consultados">
<div class="cabeza">
<h2 id="t-consultados">Los más consultados siguen atrasados</h2>
<p>Los 20 conjuntos atrasados con más visitas en el portal. Quien llega a ellos encuentra datos más viejos de lo que dice su ficha.</p>
</div>
{tabla("Los 20 conjuntos atrasados con más vistas", [("Conjunto", "c"), ("Promete", "r"), ("Sin cambios", "n"), ("Veces su plazo", "n"), ("Vistas", "n")], [(enlace(i, nom) + f'<span class="ent">{escape(ent or "")}</span>', escape(f), dias(d), f"<b>{veces(d, p)}</b>", num(v)) for i, nom, ent, f, d, p, v in consultados])}
</section>

<section class="wrap bloque" aria-labelledby="t-cambios">
<div class="cabeza">
<h2 id="t-cambios">Columnas que cambiaron</h2>
<p>Cuando un conjunto agrega o quita columnas, quien lo usa en un análisis se entera tarde. Aquí quedan los cambios de los últimos 30 días.</p>
</div>
{bloque_cambios}
</section>

<section class="wrap bloque" id="metodo" aria-labelledby="t-metodo">
<div class="cabeza"><h2 id="t-metodo">Cómo lo mido</h2></div>
<div class="metodo">
<div>
<p>Cada día descargo el catálogo completo de datos.gov.co en una sola llamada a su API y guardo la foto en el repositorio. De cada conjunto miro dos datos de su ficha: la frecuencia con la que dice actualizarse y la fecha de su último cambio.</p>
<p>Un conjunto está atrasado cuando lleva más días sin cambios de los que permite su frecuencia, con algo de margen (está en la tabla). Si lleva más del triple, lo marco aparte: ahí ya no se trata de un retraso, sino de un conjunto que nadie está actualizando.</p>
<p>Atrasado no siempre quiere decir roto. Muchos conjuntos se dejaron de publicar y nadie cambió la ficha, pero quien llega a buscarlos no tiene cómo saberlo.</p>
<p>Los {num(n0)} conjuntos que no declaran frecuencia cuentan en el total, pero no como atrasados.</p>
</div>
<div>
<p class="plazos-titulo">Frecuencia en la ficha → días de plazo</p>
<dl class="plazos">{"".join(f"<dt>{escape(f)}</dt><dd>{dias(p)}</dd>" for f, p, *_ in frecuencias)}</dl>
</div>
</div>
</section>
</main>
<footer class="wrap pie">
<p>Los datos salen del catálogo público de <a href="https://www.datos.gov.co">datos.gov.co</a>. Puedes <a href="estado.csv" download>descargar el estado de los {num(total)} conjuntos en CSV</a> o <a href="{REPO}">ver cómo está hecho</a>.</p>
<p>Lo hizo <a href="{PORTAFOLIO}">Fabio Marulanda</a>.</p>
</footer>
<div class="tt" id="tt" aria-hidden="true"><p class="tt-titulo"></p><p class="tt-sub"></p><dl></dl><p class="tt-estado"></p><p class="tt-pista"></p></div>
<script>{js}</script>
</body>
</html>
""",
    encoding="utf-8",
)
print(f"{SALIDA / 'index.html'}: {n2 + n3} de {total} conjuntos atrasados")
