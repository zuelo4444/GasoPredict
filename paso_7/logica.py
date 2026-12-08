"""Funciones de búsqueda y recomendación, separadas de la interfaz para poder probarlas."""
import numpy as np
import pandas as pd

RADIO_TIERRA_KM = 6371.0088
UMBRAL_CENT = 1.0  # cambio mínimo previsto, en céntimos por litro, para recomendar algo distinto
LITROS_DEPOSITO = 50


def num(valor, decimales=2):
    """Número con formato español: coma decimal y punto de millares."""
    texto = f"{valor:,.{decimales}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def distancia_km(lat, lon, latitudes, longitudes):
    """Distancia de Haversine desde un punto a uno o varios puntos."""
    f1, f2 = np.radians(lat), np.radians(np.asarray(latitudes, dtype=float))
    df = f2 - f1
    dl = np.radians(np.asarray(longitudes, dtype=float) - lon)
    a = np.sin(df / 2) ** 2 + np.cos(f1) * np.cos(f2) * np.sin(dl / 2) ** 2
    return 2 * RADIO_TIERRA_KM * np.arcsin(np.sqrt(a))


def validar_punto(lat, lon):
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Coordenadas fuera de rango")


def cercanas(estaciones, lat, lon, carburante, radio_km, limite=10):
    """Estaciones del carburante elegido dentro del radio, de la más barata a la más cara.

    A igualdad de precio va primero la más próxima.
    """
    validar_punto(lat, lon)
    if radio_km <= 0:
        raise ValueError("El radio debe ser positivo")
    if limite < 1:
        raise ValueError("El número de resultados debe ser al menos 1")
    datos = estaciones[estaciones["carburante"] == carburante].copy()
    datos["distancia_km"] = distancia_km(lat, lon, datos["latitud"], datos["longitud"])
    datos = datos[datos["distancia_km"] <= radio_km]
    return datos.sort_values(["precio", "distancia_km", "ideess"]).head(limite).reset_index(drop=True)


def centro(estaciones, provincia, municipio=None):
    """Punto medio de las estaciones de una provincia o de un municipio."""
    datos = estaciones[estaciones["provincia"] == provincia]
    if municipio:
        datos = datos[datos["municipio"] == municipio]
    if datos.empty:
        raise ValueError("No hay estaciones para esa ubicación")
    return float(datos["latitud"].mean()), float(datos["longitud"].mean())


def recomendacion(precio_hoy, prevision, mae_cent, umbral_cent=UMBRAL_CENT):
    """Decide si conviene repostar hoy a partir del cambio previsto a siete días."""
    if precio_hoy <= 0 or prevision <= 0:
        raise ValueError("Los precios deben ser positivos")
    cambio = round((prevision - precio_hoy) * 100, 2)
    if cambio <= -umbral_cent:
        accion = "esperar"
        texto = f"Se prevé una bajada de {num(-cambio, 1)} céntimos/l en siete días. Si no necesitas repostar, puedes esperar."
    elif cambio >= umbral_cent:
        accion = "repostar"
        texto = f"Se prevé una subida de {num(cambio, 1)} céntimos/l en siete días. Conviene repostar hoy."
    else:
        accion = "repostar"
        texto = "No se prevén cambios relevantes en siete días. Reposta cuando lo necesites en la más barata cercana."
    texto += f" Error medio del modelo en la prueba: ±{num(mae_cent, 1)} céntimos/l."
    return {"accion": accion, "cambio_cent": cambio, "texto": texto}


def ahorro(precio_barato, precio_referencia, litros=LITROS_DEPOSITO):
    """Ahorro en euros al llenar `litros` en la estación barata frente a la de referencia."""
    if litros <= 0:
        raise ValueError("Los litros deben ser positivos")
    return round((precio_referencia - precio_barato) * litros, 2)


def color_precio(precio, precios_zona):
    """Verde para el tercio más barato de la zona, naranja para el medio y rojo para el caro."""
    serie = pd.Series(precios_zona, dtype=float)
    if serie.empty:
        return "gray"
    bajo, alto = serie.quantile([1 / 3, 2 / 3])
    if precio <= bajo:
        return "green"
    if precio <= alto:
        return "orange"
    return "red"
