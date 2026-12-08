"""GasoPredict · aplicación web.

Ejecutar desde la carpeta GasoPredict:  streamlit run paso_7/app.py
"""
import json
from pathlib import Path

import altair as alt
import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from logica import ahorro, centro, cercanas, color_precio, num, recomendacion
from tiempo_real import descargar, guardar, leer_copia

BASE = Path(__file__).resolve().parent
DATOS = BASE / "datos"
PASO_6 = BASE.parent / "paso_6"
G95 = "Gasolina 95 E5"

st.set_page_config(page_title="GasoPredict", page_icon="⛽", layout="wide")


@st.cache_data
def cargar():
    meta = json.loads((DATOS / "metadatos.json").read_text(encoding="utf-8"))
    estaciones = pd.read_csv(DATOS / "estaciones.csv.gz", dtype={"ideess": str})
    estaciones["rotulo"] = estaciones["rotulo"].fillna("SIN RÓTULO")
    previsiones = pd.read_csv(DATOS / "previsiones.csv", dtype={"ideess": str}).set_index("ideess")
    serie = pd.read_csv(DATOS / "serie_g95.csv.gz", dtype={"ideess": str}, parse_dates=["fecha"])
    nacional = pd.read_csv(DATOS / "nacional.csv", parse_dates=["fecha"])
    provincias = pd.read_csv(BASE / "tableau/provincias_mensual.csv")
    return meta, estaciones, previsiones, serie, nacional, provincias


def texto(fila, campo):
    """Valor de texto de una columna opcional; vacío si falta."""
    valor = fila.get(campo)
    return "" if valor is None or pd.isna(valor) else str(valor)


@st.cache_data(ttl=1800, show_spinner="Descargando precios actuales del Ministerio…")
def precios_actuales():
    """Precios en tiempo real. Si la API falla, usa la última copia descargada."""
    try:
        tabla, publicado = descargar()
        guardar(tabla, publicado)
        return tabla, publicado, None
    except Exception as error:  # red caída, API en mantenimiento o respuesta inválida
        if (DATOS / "tiempo_real.csv.gz").exists():
            tabla, publicado = leer_copia()
            return tabla, publicado, f"La API no respondió ({error}). Se muestra la última copia descargada."
        return None, None, f"La API no respondió ({error}) y no hay copia guardada."


MESES = {"2026-09": "Septiembre", "2026-10": "Octubre", "2026-11": "Noviembre", "2026-12": "1-7 diciembre"}


def lineas(datos, x, y, color=None, puntos=False, formato_fecha="%m/%Y"):
    """Gráfica de líneas con el eje de precios ajustado a los datos (sin empezar en cero)."""
    codigo = {
        "x": alt.X(f"{x}:T", title=None, axis=alt.Axis(format=formato_fecha)),
        "y": alt.Y(f"{y}:Q", title="€/l", scale=alt.Scale(zero=False)),
        "tooltip": [alt.Tooltip(f"{x}:T", title="Fecha", format="%d/%m/%Y"),
                    alt.Tooltip(f"{y}:Q", title="€/l", format=".3f")],
    }
    if color:
        codigo["color"] = alt.Color(f"{color}:N", title=None, legend=alt.Legend(orient="bottom"))
        codigo["tooltip"].insert(0, alt.Tooltip(f"{color}:N", title=""))
    return alt.Chart(datos).mark_line(point=puntos).encode(**codigo)


if not (DATOS / "metadatos.json").exists():
    st.error("Faltan los datos. Ejecuta primero:  python paso_7/preparar.py")
    st.stop()

meta, historico, previsiones, serie, nacional, provincias = cargar()

st.title("⛽ GasoPredict")

# ---------- Barra lateral: ubicación y filtros ----------
with st.sidebar:
    st.header("Tu búsqueda")
    fuente = st.radio("Precios", ["Tiempo real", f"Histórico ({meta['fecha_datos']})"])
    if st.button("Actualizar precios", disabled=fuente != "Tiempo real"):
        precios_actuales.clear()

en_vivo = fuente == "Tiempo real"
if en_vivo:
    estaciones, publicado, aviso = precios_actuales()
    if aviso:
        st.warning(aviso)
    if estaciones is None:
        st.info("Se usan los precios del histórico.")
        en_vivo, estaciones = False, historico
else:
    estaciones = historico
if en_vivo:
    st.caption(f"Precios oficiales del Ministerio para la Transición Ecológica · publicados el "
               f"{publicado:%d/%m/%Y a las %H:%M}")
else:
    st.caption(f"Precios oficiales del Ministerio para la Transición Ecológica · datos del {meta['fecha_datos']} · "
               f"previsión para el {meta['fecha_objetivo']}")

# ---------- Barra lateral: ubicación y filtros ----------
with st.sidebar:
    modo = st.radio("Ubicación", ["Provincia y municipio", "Coordenadas"], horizontal=True)
    if modo == "Provincia y municipio":
        provincia = st.selectbox("Provincia", sorted(estaciones.provincia.dropna().unique()),
                                 index=None, placeholder="Elige una provincia")
        municipios = sorted(estaciones.loc[estaciones.provincia == provincia, "municipio"].dropna().unique())
        municipio = st.selectbox("Municipio", municipios, index=None, placeholder="Toda la provincia")
        punto = centro(estaciones, provincia, municipio) if provincia else None
    else:
        lat = st.number_input("Latitud", value=40.4168, min_value=27.5, max_value=44.0, format="%.4f")
        lon = st.number_input("Longitud", value=-3.7038, min_value=-18.5, max_value=4.5, format="%.4f")
        punto = (lat, lon)
    opciones = sorted(estaciones.carburante.unique())
    carburante = st.selectbox("Carburante", opciones, index=opciones.index(G95) if G95 in opciones else 0)
    radio = st.slider("Distancia máxima (km)", 1, 50, 10)
    limite = st.slider("Gasolineras a mostrar", 5, 30, 10)
    st.divider()
    st.caption("[Cuadro de mando en Tableau Public](https://public.tableau.com/app/profile/juan.antonio.cabeuzelo.fructuoso/"
               "viz/GasoPredict-PreciosdecarburantesenEspaa/GasoPredictPreciosdecarburantesenEspaa) · "
               "[Código en GitHub](https://github.com/zuelo4444/GasoPredict)")
    st.caption("Fuente: Ministerio para la Transición Ecológica y el Reto Demográfico, datos abiertos. "
               "Distancias en línea recta.")

buscar, evolucion, fiabilidad = st.tabs(["Buscar gasolinera", "Evolución de precios", "Fiabilidad del modelo"])

# ---------- Pestaña 1: mapa, tabla y recomendación ----------
with buscar:
    if punto is None:
        st.info("Elige una provincia en la barra lateral para empezar.")
    else:
        resultado = cercanas(estaciones, *punto, carburante, radio, limite)
        if resultado.empty:
            st.warning("No hay gasolineras con ese carburante en el radio elegido. Prueba a ampliar la distancia.")
        else:
            barata, cara = resultado.iloc[0], resultado.iloc[-1]
            c1, c2, c3 = st.columns(3)
            c1.metric(f"Más barata: {barata.rotulo}", f"{num(barata.precio, 3)} €/l")
            c2.metric("Distancia", f"{num(barata.distancia_km, 1)} km")
            c3.metric("Ahorro en 50 l frente a la más cara de la lista", f"{num(ahorro(barata.precio, cara.precio))} €")

            if carburante != G95:
                st.caption("La previsión a siete días solo está disponible para gasolina 95 E5.")
            elif en_vivo and meta["peso_modelo"] == 0:
                # Con peso cero la previsión operativa es el último precio conocido: el actual.
                r = recomendacion(barata.precio, barata.precio, meta["mae_prueba_cent"])
                st.success(r["texto"])
            elif not en_vivo and barata.ideess in previsiones.index:
                p = previsiones.loc[barata.ideess]
                r = recomendacion(p.precio_hoy, p.prevision, meta["mae_prueba_cent"])
                (st.success if r["accion"] == "repostar" else st.info)(r["texto"])
            else:
                st.caption("No hay previsión para esta gasolinera.")

            mapa = folium.Map(location=punto, zoom_start=12 if radio <= 10 else 10, tiles="OpenStreetMap")
            folium.Marker(punto, tooltip="Tu ubicación", icon=folium.Icon(color="blue", icon="home")).add_to(mapa)
            folium.Circle(punto, radius=radio * 1000, color="#3388ff", fill=False).add_to(mapa)
            for n, e in resultado.iterrows():
                folium.Marker(
                    (e.latitud, e.longitud),
                    tooltip=f"{n + 1}. {e.rotulo} · {num(e.precio, 3)} €/l",
                    popup=folium.Popup(f"<b>{e.rotulo}</b><br>{texto(e, 'direccion')}<br>{e.municipio}<br>"
                                       f"{num(e.precio, 3)} €/l · {num(e.distancia_km, 1)} km<br>"
                                       f"<small>{texto(e, 'horario')}</small>", max_width=260),
                    icon=folium.Icon(color=color_precio(e.precio, resultado.precio), icon="tint"),
                ).add_to(mapa)
            st_folium(mapa, height=480, use_container_width=True, returned_objects=[])

            columnas = [c for c in ["rotulo", "direccion", "municipio", "horario", "precio", "distancia_km", "ideess"]
                        if c in resultado]
            tabla = resultado[columnas].copy()
            tabla["precio"] = tabla["precio"].map(lambda v: num(v, 3))
            tabla["distancia_km"] = tabla["distancia_km"].map(lambda v: num(v, 1))
            tabla.index = range(1, len(tabla) + 1)
            st.dataframe(tabla.rename(columns={"rotulo": "Rótulo", "direccion": "Dirección", "municipio": "Municipio",
                                               "horario": "Horario", "precio": "€/l",
                                               "distancia_km": "km", "ideess": "IDEESS"}))

# ---------- Pestaña 2: evolución ----------
with evolucion:
    st.subheader("Mediana nacional")
    st.altair_chart(lineas(nacional, "fecha", "mediana", "carburante"))

    st.subheader("Mediana mensual por provincia")
    elegidas = st.multiselect("Provincias", sorted(provincias.provincia.dropna().unique()), max_selections=6,
                              default=[p for p in ["MADRID", "BARCELONA"] if p in set(provincias.provincia)])
    carb = st.radio("Carburante", sorted(provincias.carburante.unique()), horizontal=True, key="carb_provincias")
    if elegidas:
        datos = provincias[(provincias.provincia.isin(elegidas)) & (provincias.carburante == carb)]
        datos = datos.assign(mes=pd.to_datetime(datos.mes))
        st.altair_chart(lineas(datos, "mes", "mediana", "provincia", puntos=True))

    st.subheader("Últimos 90 días de una gasolinera (gasolina 95 E5)")
    codigo = st.text_input("IDEESS (aparece en la tabla de búsqueda)", value="4669").strip()
    datos = serie[serie.ideess == codigo]
    if datos.empty:
        st.caption("No hay precios de gasolina 95 E5 para ese IDEESS en los últimos 90 días.")
    else:
        st.altair_chart(lineas(datos, "fecha", "precio", formato_fecha="%d/%m"))

# ---------- Pestaña 3: fiabilidad ----------
with fiabilidad:
    resumen = pd.read_csv(PASO_6 / "resumen.csv").set_index("metodo")
    mensual = pd.read_csv(PASO_6 / "mensual.csv")
    pares = f"{int(resumen.loc['referencia', 'pares']):,}".replace(",", ".")
    st.markdown(f"La previsión se evaluó sobre **{pares}** pares estación-fecha entre el 8 de septiembre "
                "y el 7 de diciembre de 2026, sin usar información futura.")
    nombres = {"referencia": "Último precio conocido", "hgb_puro": "HistGradientBoosting",
               "estrategia_elegida": "Estrategia elegida"}
    tabla = resumen.loc[list(nombres), ["mae", "rmse", "sesgo"]].rename(index=nombres).map(num)
    tabla.index.name = "Método"
    st.dataframe(tabla.rename(columns={"mae": "MAE (cént./l)", "rmse": "RMSE (cént./l)", "sesgo": "Sesgo (cént./l)"}))
    # La estrategia elegida coincide con la referencia (peso 0), así que se comparan solo las dos primeras.
    barras = mensual[mensual.metodo.isin(["referencia", "hgb_puro"])].assign(
        metodo=lambda d: d.metodo.map(nombres), mes=lambda d: d.grupo.map(MESES))
    st.altair_chart(alt.Chart(barras).mark_bar().encode(
        x=alt.X("mes:N", title="Mes objetivo", sort=list(MESES.values()), axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("metodo:N"),
        y=alt.Y("mae:Q", title="MAE (cént./l)"),
        color=alt.Color("metodo:N", title=None, legend=alt.Legend(orient="bottom")),
        tooltip=[alt.Tooltip("metodo:N", title="Método"), alt.Tooltip("mae:Q", title="MAE", format=".2f")],
    ))
    if meta["peso_modelo"] == 0:
        st.info("En validación, corregir el último precio con el modelo empeoró el error. "
                "Por eso la previsión operativa mantiene el último precio conocido.")
