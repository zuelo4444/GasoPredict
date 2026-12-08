"""Carga los CSV diarios en PostgreSQL. Requiere psycopg 3 y DATABASE_URL."""
import argparse
import csv
import gzip
import hashlib
import io
import os
from datetime import date
from pathlib import Path

import psycopg

from historico import COLUMNAS

ESQUEMA = Path(__file__).with_name("db") / "esquema.sql"


def cargar(conexion, archivo):
    dia = date.fromisoformat(archivo.name.removesuffix(".csv.gz"))
    contenido = gzip.decompress(archivo.read_bytes())
    huella = hashlib.sha256(contenido).hexdigest()
    if next(csv.reader(io.StringIO(contenido.decode("utf-8"))), None) != COLUMNAS:
        raise ValueError(f"{archivo}: columnas inesperadas")
    with conexion.transaction(), conexion.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", (dia.toordinal(),))
        cursor.execute("SELECT sha256_csv FROM cargas WHERE fecha = %s", (dia,))
        if cursor.fetchone() == (huella,):
            return "ya cargado"
        cursor.execute("CREATE TEMP TABLE lote (LIKE precios) ON COMMIT DROP")
        with cursor.copy("COPY lote FROM STDIN WITH (FORMAT CSV, HEADER TRUE)") as copia:
            copia.write(contenido)
        cursor.execute("SELECT count(*), min(fecha), max(fecha) FROM lote")
        cantidad, primera, ultima = cursor.fetchone()
        if not cantidad or primera != dia or ultima != dia:
            raise ValueError(f"{archivo}: fecha incorrecta o lote vacío")
        cursor.execute("DELETE FROM precios WHERE fecha = %s", (dia,))
        cursor.execute("INSERT INTO precios SELECT * FROM lote")
        cursor.execute("""
            INSERT INTO cargas (fecha, sha256_csv, filas) VALUES (%s, %s, %s)
            ON CONFLICT (fecha) DO UPDATE SET sha256_csv = EXCLUDED.sha256_csv,
                filas = EXCLUDED.filas, cargado_en = now()
        """, (dia, huella, cantidad))
    return f"{cantidad} filas"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datos", type=Path, default=Path("historico"))
    args = parser.parse_args()
    archivos = sorted(args.datos.glob("*.csv.gz"))
    if not archivos:
        parser.error("No se encontraron archivos diarios")
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conexion:
        conexion.execute(ESQUEMA.read_text(encoding="utf-8"))
        for archivo in archivos:
            print(archivo.name, cargar(conexion, archivo))
