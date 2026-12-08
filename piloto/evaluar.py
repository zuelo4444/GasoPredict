"""Evaluación por fechas exactas de la regla del último precio."""
import csv
from datetime import date, timedelta
from math import sqrt
from pathlib import Path
from statistics import mean

with Path(__file__).with_name("precios.csv").open(encoding="utf-8") as archivo:
    precios = {date.fromisoformat(r["fecha"]): float(r["precio_eur_l"])
               for r in csv.DictReader(archivo)}

print("Horizonte (días) | Pares | MAE (cént/l) | RMSE (cént/l)")
for dias in range(1, 8):
    salto = timedelta(days=dias)
    errores = [(precio - precios[fecha + salto]) * 100 for fecha, precio in precios.items()
               if fecha + salto in precios]
    print(f"{dias:16} | {len(errores):5} | {mean(map(abs, errores)):12.3f} | "
          f"{sqrt(mean(e ** 2 for e in errores)):13.3f}")
