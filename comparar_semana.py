"""Evalúa el último precio conocido para gasolina 95 E5 de venta pública."""
import argparse
import csv
import gzip
from datetime import date, timedelta
from math import sqrt
from pathlib import Path
from statistics import mean


def cargar(ruta):
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as fichero:
        return {r["ideess"]: float(r["precio_publicado"]) for r in csv.DictReader(fichero)
                if r["carburante"] == "Gasolina 95 E5" and r["tipo_venta"] == "P"}


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("inicio", type=date.fromisoformat)
parser.add_argument("--datos", type=Path, default=Path("historico"))
args = parser.parse_args()
base = cargar(args.datos / f"{args.inicio}.csv.gz")
print("días,estaciones,MAE_cent_l,RMSE_cent_l")
for plazo in range(1, 8):
    objetivo = args.inicio + timedelta(days=plazo)
    reales = cargar(args.datos / f"{objetivo}.csv.gz")
    comunes = base.keys() & reales.keys()
    if not comunes:
        raise ValueError(f"No hay estaciones comparables el {objetivo}")
    errores = [(base[i] - reales[i]) * 100 for i in comunes]
    print(f"{plazo},{len(errores)},{mean(map(abs, errores)):.3f},"
          f"{sqrt(mean(e ** 2 for e in errores)):.3f}")
