"""Precios actuales de las gasolineras desde la API pública del Ministerio.

Uso desde la carpeta GasoPredict:  python paso_7/tiempo_real.py
Guarda una copia en paso_7/datos/tiempo_real.csv.gz por si la API no responde durante la demostración.
"""
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd

API = "https://energia.serviciosmin.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestres/"
COPIA = Path(__file__).resolve().parent / "datos/tiempo_real.csv.gz"
LATITUD = (27.5, 44.0)
LONGITUD = (-18.5, 4.5)
COLUMNAS = ["ideess", "rotulo", "provincia", "municipio", "direccion", "horario",
            "latitud", "longitud", "carburante", "precio"]


def _numero(valor):
    texto = str(valor or "").strip().replace(",", ".")
    return float(texto) if texto else None


def convertir(documento):
    """Convierte la respuesta JSON en una fila por estación y carburante.

    Devuelve la tabla y la fecha y hora de publicación de los precios.
    """
    if documento.get("ResultadoConsulta") != "OK" or not documento.get("ListaEESSPrecio"):
        raise ValueError("La API no devolvió precios")
    publicado = datetime.strptime(documento["Fecha"], "%d/%m/%Y %H:%M:%S")
    filas = []
    for registro in documento["ListaEESSPrecio"]:
        # Algunas respuestas codifican los caracteres especiales de las claves como _xNNNN_.
        e = {re.sub(r"_x([0-9a-fA-F]{4})_", lambda m: chr(int(m[1], 16)), k): v for k, v in registro.items()}
        if e.get("Tipo Venta") != "P":
            continue
        lat, lon = _numero(e.get("Latitud")), _numero(e.get("Longitud (WGS84)"))
        if lat is None or lon is None or not (LATITUD[0] <= lat <= LATITUD[1] and LONGITUD[0] <= lon <= LONGITUD[1]):
            continue
        for campo, valor in e.items():
            if not campo.startswith("Precio ") or not str(valor or "").strip():
                continue
            carburante = campo.removeprefix("Precio ")
            if not carburante.startswith(("Gasolina", "Gasoleo", "Gasóleo")):
                continue
            precio = _numero(valor)
            if precio and precio > 0:
                filas.append([str(e.get("IDEESS")).strip(), (e.get("Rótulo") or "SIN RÓTULO").strip().upper(),
                              e.get("Provincia"), e.get("Municipio"), e.get("Dirección"), e.get("Horario"),
                              lat, lon, carburante, precio])
    tabla = pd.DataFrame(filas, columns=COLUMNAS)
    if tabla.empty:
        raise ValueError("La respuesta no contiene precios de venta pública")
    return tabla, publicado


def descargar(timeout=120):
    peticion = Request(API, headers={"Accept": "application/json"})
    with urlopen(peticion, timeout=timeout) as respuesta:
        return convertir(json.loads(respuesta.read().decode("utf-8-sig")))


def guardar(tabla, publicado, destino=COPIA):
    destino.parent.mkdir(exist_ok=True)
    tabla.assign(publicado=publicado.isoformat(sep=" ")).to_csv(destino, index=False)


def leer_copia(origen=COPIA):
    tabla = pd.read_csv(origen, dtype={"ideess": str})
    publicado = datetime.fromisoformat(tabla.pop("publicado").iloc[0])
    return tabla, publicado


if __name__ == "__main__":
    tabla, publicado = descargar()
    guardar(tabla, publicado)
    print(f"Precios publicados el {publicado:%d/%m/%Y %H:%M}: {tabla.ideess.nunique()} estaciones, {len(tabla)} precios")
    print(f"Copia guardada en {COPIA}")
