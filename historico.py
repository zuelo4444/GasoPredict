"""Descarga diaria del histórico de carburantes. Python 3.9 o posterior."""
import argparse
import csv
import gzip
import json
import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

API = "https://energia.serviciosmin.gob.es/ServiciosRESTCarburantes/PreciosCarburantes/EstacionesTerrestresHist/"
COLUMNAS = ["fecha", "ideess", "rotulo", "provincia", "municipio", "latitud",
            "longitud", "tipo_venta", "carburante", "precio_publicado"]


def filas(documento, dia):
    if documento.get("ResultadoConsulta") != "OK" or not documento.get("ListaEESSPrecio"):
        raise ValueError(f"Consulta vacía o fallida para {dia}")
    fecha_fuente = datetime.strptime(documento["Fecha"].split()[0], "%d/%m/%Y").date()
    if fecha_fuente != dia:
        raise ValueError(f"Se solicitó {dia} y la fuente devolvió {fecha_fuente}")
    vistas = set()
    for registro in documento["ListaEESSPrecio"]:
        estacion = {re.sub(r"_x([0-9a-fA-F]{4})_", lambda m: chr(int(m[1], 16)), k): v
                    for k, v in registro.items()}
        codigo = str(estacion.get("IDEESS") or "").strip()
        if not codigo or codigo in vistas:
            raise ValueError(f"IDEESS ausente o repetido en {dia}: {codigo!r}")
        vistas.add(codigo)
        for campo, valor in estacion.items():
            if not campo.startswith("Precio ") or valor in (None, ""):
                continue
            precio = Decimal(str(valor).replace(",", "."))
            if not precio.is_finite() or precio <= 0:
                raise ValueError(f"Precio inválido en {dia}, estación {codigo}, {campo}")
            yield [dia, codigo, estacion.get("Rótulo"), estacion.get("Provincia"),
                   estacion.get("Municipio"), str(estacion.get("Latitud") or "").replace(",", "."),
                   str(estacion.get("Longitud (WGS84)") or "").replace(",", "."),
                   estacion.get("Tipo Venta"), campo.removeprefix("Precio "), precio]


def guardar_dia(dia, carpeta):
    carpeta.mkdir(exist_ok=True, parents=True)
    destino = carpeta / f"{dia}.csv.gz"
    if destino.exists():
        print(f"{dia}: ya procesado")
        return
    peticion = Request(API + dia.strftime("%d-%m-%Y"), headers={"Accept": "application/json"})
    with urlopen(peticion, timeout=90) as respuesta:
        documento = json.loads(respuesta.read().decode("utf-8-sig"))
    with NamedTemporaryFile(dir=carpeta, delete=False) as archivo:
        temporal = Path(archivo.name)
    try:
        with gzip.open(temporal, "wt", encoding="utf-8", newline="") as salida:
            escritor = csv.writer(salida)
            escritor.writerow(COLUMNAS)
            cantidad = 0
            for fila in filas(documento, dia):
                escritor.writerow(fila)
                cantidad += 1
        if not cantidad:
            raise ValueError(f"Sin precios para {dia}")
        temporal.replace(destino)
        print(f"{dia}: {cantidad} precios")
    finally:
        temporal.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inicio", type=date.fromisoformat)
    parser.add_argument("fin", type=date.fromisoformat)
    parser.add_argument("--salida", type=Path, default=Path("historico"))
    args = parser.parse_args()
    if args.fin < args.inicio:
        parser.error("La fecha final debe ser igual o posterior a la inicial")
    dia = args.inicio
    while dia <= args.fin:
        if dia in {date(2025, 5, 21), date(2025, 5, 22)}:
            print(f"{dia}: sin datos publicados por parada técnica del Ministerio")
        else:
            guardar_dia(dia, args.salida)
        dia += timedelta(days=1)
