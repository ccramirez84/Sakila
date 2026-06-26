# Data Warehouse Dimensional sobre Sakila (dbt + DuckDB)

Pipeline completo que transforma la base de datos transaccional **Sakila**
(599 clientes, 16,044 rentas reales) en un modelo dimensional analítico,
usando dbt para las transformaciones y DuckDB como motor de consulta.

No es un ejercicio con datos sintéticos: usa el dataset público completo
de Sakila, incluyendo sus inconsistencias reales (pagos sin renta asociada,
rentas sin devolver), documentadas explícitamente en el código.

## Por qué este proyecto

Muchos ejemplos de "dbt + modelo dimensional" en internet usan tablas ya
limpias. Este proyecto parte de SQL crudo de producción (con sus comentarios,
inconsistencias y casos borde reales) y construye el warehouse completo:

- **Extracción sin servidor de base de datos**: el dump SQL de Sakila se
  parsea directamente a CSV con un script Python, sin necesitar levantar
  un MySQL real.
- **Casos borde documentados, no ocultados**: 5 pagos del dataset original
  no tienen `rental_id` asociado. En vez de descartarlos silenciosamente,
  se documentan en el modelo (`stg_payment.sql`) y se excluyen explícitamente
  de la agregación en `fct_rentals`, preservando la trazabilidad del ajuste.
- **dim_date generada, no hardcodeada**: el rango de fechas de la dimensión
  se calcula a partir del rango real observado en `rental`, no de un rango
  arbitrario "2020-2025".
- **28 tests de dbt**: `unique`, `not_null` y `relationships` verificando
  integridad referencial entre hechos y dimensiones, no solo que las tablas
  "existan".

## Modelo dimensional

```
                    ┌──────────────┐
                    │  dim_customer │
                    └──────┬───────┘
                           │
┌──────────────┐    ┌──────┴───────┐    ┌──────────────┐
│   dim_film    ├────┤ fct_rentals  ├────┤   dim_date   │
└──────────────┘    └──────────────┘    └──────────────┘
                           │
                  ┌────────┴─────────┐
                  │ mart_revenue_by_ │
                  │ category_month   │
                  └──────────────────┘
```

| Modelo | Tipo | Descripción |
|---|---|---|
| `dim_customer` | Dimensión | Clientes con geografía resuelta (ciudad, país) |
| `dim_film` | Dimensión | Películas con categoría resuelta |
| `dim_date` | Dimensión | Calendario generado dinámicamente desde el rango real de rentas |
| `fct_rentals` | Hechos | Una fila por renta, con su pago asociado (si existe) |
| `mart_revenue_by_category_month` | Mart analítico | Ingresos y volumen por categoría/mes, listo para BI |

## Decisión de diseño: pagos sin renta asociada

5 de los 16,049 pagos del dataset original de Sakila tienen `rental_id`
NULL (probablemente cargos administrativos no ligados a un alquiler
específico). Dos formas de manejarlo:

1. Incluirlos en `fct_rentals` inventando o ignorando la falta de llave —
   rompería la granularidad de "una fila por renta".
2. **(elegido)** Excluirlos explícitamente de la agregación de pagos por
   renta, documentando el motivo y el monto exacto excluido ($9.95 USD)
   tanto en el código (`fct_rentals.sql`) como aquí.

Esto es deliberado: el total de `mart_revenue_by_category_month`
($67,406.56) difiere del total crudo de la tabla `payment` ($67,416.51) en
exactamente esos $9.95 — la diferencia está identificada, no perdida.

## Requisitos

- Python 3.11+
- pip

No requiere Docker ni una base de datos externa: DuckDB corre embebido.

## Cómo correrlo

```bash
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. Descargar el dataset Sakila (no se versiona por su tamaño)
python scripts/download_sakila.py

# 3. Correr el pipeline completo: extracción -> carga -> dbt build
export DBT_PROFILES_DIR=./dbt_project   # En Windows (PowerShell): $env:DBT_PROFILES_DIR="./dbt_project"
python scripts/run_pipeline.py
```

Esto genera `sakila.duckdb` con todos los modelos materializados y corre
los 28 tests de calidad automáticamente.

### Explorar los resultados

```bash
python3 -c "
import duckdb
con = duckdb.connect('sakila.duckdb')
print(con.execute('SELECT * FROM main_marts.mart_revenue_by_category_month LIMIT 10').df())
"
```

O con la CLI de DuckDB:

```bash
duckdb sakila.duckdb -c "SELECT category_name, SUM(total_revenue) FROM main_marts.mart_revenue_by_category_month GROUP BY 1 ORDER BY 2 DESC LIMIT 5;"
```

## Tests

```bash
cd dbt_project
export DBT_PROFILES_DIR=$(pwd)
dbt test
```

28 tests: `unique` y `not_null` en todas las llaves primarias de staging y
marts, más `relationships` verificando que `fct_rentals.customer_id` y
`fct_rentals.film_id` siempre apunten a un registro válido en sus
dimensiones correspondientes.

## Bug real encontrado durante el desarrollo

`dim_date.sql` usa un CTE recursivo para generar el calendario día por día
entre la fecha mínima y máxima de `rental`. La primera versión usaba `WITH`
en vez de `WITH RECURSIVE`, y DuckDB la rechazó con:

```
Binder Error: Circular reference to CTE "date_spine", use WITH RECURSIVE
to use recursive CTEs.
```

A diferencia de Postgres o Snowflake (donde `WITH` recursivo a veces se
infiere), DuckDB requiere la palabra clave explícita. Queda documentado en
el propio archivo `dim_date.sql`.

## Estructura del repo

```
.
├── scripts/
│   ├── download_sakila.py     # Descarga el SQL crudo de Sakila
│   ├── extract_all_tables.py   # Parsea el SQL a CSV (sin servidor MySQL)
│   ├── load_to_duckdb.py        # Carga los CSV a DuckDB (esquema raw)
│   └── run_pipeline.py            # Orquesta los 3 pasos + dbt build
├── dbt_project/
│   ├── models/
│   │   ├── staging/             # Limpieza y normalización 1:1 con las tablas fuente
│   │   └── marts/                 # Dimensiones, hechos y mart analítico
│   ├── dbt_project.yml
│   └── profiles.yml
└── data/
    ├── raw/                      # SQL crudo de Sakila (no versionado)
    └── seeds/                     # CSV extraído (no versionado, se regenera)
```

## Fuente de datos

[Sakila Sample Database](https://github.com/jOOQ/sakila) — base de datos
de ejemplo de MySQL AB, licencia BSD.
