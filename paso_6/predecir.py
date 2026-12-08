"""Genera previsiones de gasolina 95 E5 al cierre de un día del histórico."""
import argparse
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from entrenar import BASE, FECHAS, panel, mercado, variables


def predecir(fecha, destino):
    if not np.datetime64("2026-09-01") <= fecha <= FECHAS[-1]:
        raise ValueError("Fecha de emisión fuera del periodo posterior al ajuste")
    t = int((fecha - FECHAS[0]).astype(int))
    precios, estaciones = panel()
    precios = precios[:t+1]
    i = np.flatnonzero(np.isfinite(precios[t]))
    if not len(i):
        raise ValueError("No hay precios públicos de gasolina 95 E5 para esa fecha")
    paquete = joblib.load(BASE/"modelo.joblib")
    x = variables(precios, mercado(precios), t, i)
    cambio = paquete["peso_modelo"] * paquete["modelo"].predict(x)
    pd.DataFrame({"emision": str(fecha), "objetivo": str(fecha+7), "ideess": estaciones[i],
                  "precio_emision_eur_l": precios[t,i]/1000,
                  "prevision_eur_l": precios[t,i]/1000+cambio/100}).to_csv(destino,index=False,float_format="%.5f")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fecha", type=date.fromisoformat, default=date(2026,12,7))
    parser.add_argument("--salida", type=Path, default=BASE/"previsiones.csv")
    args = parser.parse_args()
    with threadpool_limits(limits=2):
        predecir(np.datetime64(args.fecha), args.salida)
