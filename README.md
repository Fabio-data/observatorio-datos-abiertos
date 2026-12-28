# ¿Se actualizan los datos abiertos de Colombia?

Cada día reviso los cerca de 8.500 conjuntos de [datos.gov.co](https://www.datos.gov.co) y comparo la última vez que cambiaron con la frecuencia que promete su ficha. También anoto cuándo a un conjunto le agregan o le quitan columnas, porque eso es lo que rompe los procesos de quienes lo usan.

Lo hice pensando en periodistas de datos, investigadores y cualquier equipo que dependa de datos abiertos y necesite saber si lo que descarga está al día.

**[Ver el informe](https://fabio-data.github.io/observatorio-datos-abiertos/)** · [Descargar el estado de cada conjunto (CSV)](https://fabio-data.github.io/observatorio-datos-abiertos/estado.csv)

![diario](https://github.com/Fabio-data/observatorio-datos-abiertos/actions/workflows/diario.yml/badge.svg)
![pruebas](https://github.com/Fabio-data/observatorio-datos-abiertos/actions/workflows/pruebas.yml/badge.svg)

## Lo que encontré en la primera foto

El 15 de diciembre de 2026, **el 80,2 % de los conjuntos llevaba más tiempo sin actualizarse del que promete su ficha**. Entre los que dicen actualizarse cada año, el caso típico llevaba 855 días quieto.

El ejemplo que más me llamó la atención es *Casos positivos de COVID-19 en Colombia*. Sigue marcado como diario, lleva 1.062 días sin cambios y aun así es el conjunto atrasado que más se consulta en todo el portal.

Atrasado no siempre quiere decir roto. Muchos conjuntos se dejaron de publicar y nadie cambió la ficha. El problema es que quien llega a buscarlos no tiene cómo saberlo.

## Cómo funciona

![Cada día ingesta.py descarga el catálogo de datos.gov.co y guarda una foto en Parquet; dbt y DuckDB calculan qué conjuntos están atrasados y qué columnas cambiaron, y pagina.py publica el informe en GitHub Pages.](docs/arquitectura.svg)

| Modelo | Una fila por |
|---|---|
| `stg_fotos` | conjunto y día de foto |
| `estado_conjuntos` | conjunto en la foto más reciente, con los días que lleva sin cambios y su estado |
| `cambios_columnas` | conjunto y día en que cambiaron sus columnas o los tipos de sus columnas |

La regla para decidir si un conjunto está atrasado vive en [`seeds/frecuencias.csv`](seeds/frecuencias.csv): la frecuencia declarada más un margen, por ejemplo 2 días para «Diaria» y 380 para «Anual». Si el margen no te convence, ese es el archivo que hay que cambiar.

## Cómo corre

GitHub Actions lo programa para las 6:17 a. m., hora de Colombia, pero GitHub puede retrasar varias horas las tareas programadas cuando tiene mucha carga. Por eso el informe muestra la hora real de cada foto.

- `ingesta.py` trae el catálogo completo en una sola llamada a la [API de Socrata](https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&only=dataset&limit=1) y lo guarda en `datos/fotos/<fecha>.parquet`. Si corre dos veces el mismo día, la segunda foto reemplaza a la primera, así que repetir no daña nada.
- Si la descarga falla, la corrida lo intenta otras dos veces, con cinco minutos de espera.
- Si la API entrega menos conjuntos de los que dice tener, la corrida falla en vez de guardar una foto a medias.
- La foto se sube al repositorio antes de correr dbt. Si una prueba falla, el día no se pierde, y eso importa porque una foto del catálogo no se puede tomar después.
- dbt reconstruye todos los modelos desde las fotos en cada corrida, así que no hay estado intermedio que se pueda dañar.

## Pruebas

`dbt build` corre en cada push y todos los días:

- Pruebas unitarias de la regla de atraso, incluido el día límite, y de la comparación de columnas.
- `unique` y `not_null` sobre el id del conjunto, y `accepted_values` sobre el estado.
- Toda frecuencia declarada debe tener su plazo en `seeds/frecuencias.csv`. Si el portal estrena una, la corrida falla hasta que le ponga plazo.
- La página se genera completa.

## Decisiones

- **Las fotos se guardan en git.** Cada una pesa unos 0,7 MB, unos 260 MB al año. Es simple, no cuesta nada y queda todo versionado. Cuando el repositorio se acerque a 1 GB, las paso a un almacenamiento de objetos.
- **Una sola llamada a la API, sin paginar.** El portal tiene unos 8.500 conjuntos y una llamada trae hasta 10.000. Si el portal crece más que eso, la verificación de la ingesta lo detecta y la corrida falla.
- **DuckDB lee la API directamente.** No hace falta un cliente HTTP ni pandas: `read_json` sobre HTTPS y luego `COPY` a Parquet.

## Lo que se ha roto

Aquí anoto cada incidente: qué pasó, por qué, cómo lo arreglé y si se perdieron datos.

- **15 de diciembre de 2026.** Las dos primeras corridas fallaron en el primer paso porque `astral-sh/setup-uv` no publica la etiqueta `v10`. Fijé la acción por commit, como indica su documentación. No se perdieron datos.

## Costo: US$0

GitHub Actions y GitHub Pages son gratis en repositorios públicos.

## Correrlo en tu computador

```sh
uv sync
uv run python ingesta.py
uv run dbt build
uv run python pagina.py
```

Usa Python 3.12, DuckDB 2.0, dbt Core 1.12 con dbt-duckdb, GitHub Actions y GitHub Pages. Lo hizo [Fabio Marulanda](https://fabio-marulanda.netlify.app).

## Licencia

El código está bajo licencia [MIT](LICENSE). Los datos son del catálogo público de datos.gov.co.
