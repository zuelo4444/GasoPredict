"""Convierte los CSV diarios del proyecto a Parquet y permite reconstruirlos."""
import argparse
import calendar
import csv
import gzip
from datetime import date, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

import duckdb

INICIO = date(2024, 12, 8)
FIN = date(2026, 12, 7)
CAMPOS = ("fecha", "ideess", "rotulo", "provincia", "municipio", "latitud",
          "longitud", "tipo_venta", "carburante", "precio_publicado")


def meses():
    inicio = INICIO
    while inicio <= FIN:
        ultimo = calendar.monthrange(inicio.year, inicio.month)[1]
        fin = min(inicio.replace(day=ultimo), FIN)
        yield inicio, fin
        inicio = fin + timedelta(days=1)


SIN_DATOS_MITECO = {date(2025, 5, 21), date(2025, 5, 22)}


def dias(inicio, fin):
    periodo = (inicio + timedelta(days=i) for i in range((fin - inicio).days + 1))
    return [dia for dia in periodo if dia not in SIN_DATOS_MITECO]


def comprimir(con, origen, destino, fechas):
    fuentes = [str(origen / f"{dia}.csv.gz") for dia in fechas]
    # Se conserva la representación decimal exacta del CSV original.
    datos = con.read_csv(fuentes, header=True, all_varchar=True)
    if tuple(datos.columns) != CAMPOS:
        raise ValueError(f"Cabecera inesperada en {fuentes[0]}")
    datos.order("ideess, carburante, fecha").write_parquet(str(destino), compression="zstd")


def restaurar(con, origen, carpeta, fechas):
    for dia in fechas:
        salida = carpeta / f"{dia}.csv.gz"
        with NamedTemporaryFile(dir=carpeta, delete=False) as tmp:
            temporal = Path(tmp.name)
        try:
            registros = con.execute("SELECT * FROM read_parquet(?) WHERE fecha = ?",
                                    [str(origen), dia.isoformat()])
            cantidad = 0
            with gzip.open(temporal, "wt", encoding="utf-8", newline="") as f:
                escritor = csv.writer(f)
                escritor.writerow(CAMPOS)
                while bloque := registros.fetchmany(8192):
                    escritor.writerows(bloque)
                    cantidad += len(bloque)
            if not cantidad:
                raise ValueError(f"Fecha ausente en {origen}: {dia}")
            temporal.replace(salida)
        finally:
            temporal.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("accion", choices=["comprimir", "restaurar"])
    parser.add_argument("--csv", type=Path, default=Path("historico"))
    parser.add_argument("--parquet", type=Path, default=Path("paso_4/parquet"))
    args = parser.parse_args()
    args.csv.mkdir(parents=True, exist_ok=True)
    args.parquet.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(config={"threads": 2, "memory_limit": "512MB"}) as con:
        for principio, final in meses():
            ruta = args.parquet / f"{principio:%Y-%m}.parquet"
            fechas = dias(principio, final)
            if args.accion == "restaurar":
                restaurar(con, ruta, args.csv, fechas)
            else:
                temporal = ruta.with_suffix(".tmp")
                comprimir(con, args.csv, temporal, fechas)
                temporal.replace(ruta)
