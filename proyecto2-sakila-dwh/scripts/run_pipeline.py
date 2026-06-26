"""
Orquesta el pipeline completo de punta a punta:
  1. Extrae las tablas de Sakila del SQL crudo -> CSV (data/seeds/)
  2. Carga los CSV a DuckDB (sakila.duckdb)
  3. Corre `dbt build` (run + test) sobre el proyecto dbt_project/

Pensado para que cualquiera pueda reproducir el data warehouse completo
con un solo comando: `python scripts/run_pipeline.py`
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent


def run_step(description: str, command: list[str], cwd: Path | None = None) -> None:
    print(f"\n{'=' * 60}\n{description}\n{'=' * 60}")
    result = subprocess.run(command, cwd=cwd or ROOT)
    if result.returncode != 0:
        print(f"\nFALLÓ: {description}", file=sys.stderr)
        sys.exit(result.returncode)


def main():
    run_step(
        "Paso 1/3: Extrayendo tablas de Sakila a CSV",
        [sys.executable, "scripts/extract_all_tables.py"],
    )
    run_step(
        "Paso 2/3: Cargando CSV a DuckDB",
        [sys.executable, "scripts/load_to_duckdb.py"],
    )
    run_step(
        "Paso 3/3: Ejecutando dbt build (run + test)",
        ["dbt", "build"],
        cwd=ROOT / "dbt_project",
    )
    print("\nPipeline completo. Base de datos lista en sakila.duckdb")


if __name__ == "__main__":
    main()
