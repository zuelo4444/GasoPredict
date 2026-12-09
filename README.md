# GasoPredict

[![Pruebas](https://github.com/zuelo4444/GasoPredict/actions/workflows/pruebas.yml/badge.svg)](https://github.com/zuelo4444/GasoPredict/actions/workflows/pruebas.yml)

Buscador de las gasolineras más baratas cercanas y previsión del precio de la gasolina 95 E5 a siete días, con datos oficiales del Ministerio para la Transición Ecológica y el Reto Demográfico.

Proyecto final del Curso de Especialización en Inteligencia Artificial y Big Data (Ilerna Online, convocatoria 1S2627). Autor: Juan Antonio Cabezuelo Fructuoso.

## Enlaces

| | |
|---|---|
| Aplicación web | https://gasopredict.streamlit.app |
| Cuadro de mando (Tableau Public) | https://public.tableau.com/app/profile/juan.antonio.cabeuzelo.fructuoso/viz/GasoPredict-PreciosdecarburantesenEspaa/GasoPredictPreciosdecarburantesenEspaa |
| Código | https://github.com/zuelo4444/GasoPredict |

## Cifras principales

- **Histórico:** 730 días, del 8 de diciembre de 2024 al 7 de diciembre de 2026. Hay datos oficiales en 728 días; los dos restantes corresponden a una parada técnica documentada por el Ministerio. Son 30.207.766 precios de 11.951 estaciones. Desde entonces se siguen añadiendo los días nuevos en historico/.
- **Prueba de la previsión:** 988.827 pares estación-fecha, con fechas objetivo del 8 de septiembre al 7 de diciembre de 2026.
- **Errores en céntimos por litro (MAE):** último precio conocido 4,77; HistGradientBoosting 5,54; HistGradientBoosting con Brent 5,31. La aplicación usa el último precio conocido, que tuvo el menor error.
- **Spark:** PySpark revisa la calidad de los 30 millones de precios (sin vacíos, duplicados ni precios imposibles; 0,18 % de precios anómalos) y obtiene las mismas agregaciones por días, provincias y marcas que DuckDB (diferencias menores de 10⁻¹² €/l).
- **Aplicación:** en local, precios en tiempo real de unas 11.400 gasolineras, renovados cada 30 minutos. La versión online muestra la última copia de precios subida al repositorio, con su fecha y hora de publicación (ver el aviso siguiente).

## Aviso: el Ministerio no responde desde GitHub ni desde Streamlit Cloud

Desde el 9 de diciembre de 2026, el servicio REST del Ministerio no responde a las conexiones que llegan desde GitHub Actions ni desde Streamlit Cloud (error «Connection timed out»). Desde un equipo en España responde con normalidad, en unos 7,5 segundos.

Consecuencias:

- La recogida diaria (recogida.yml) sigue programada, pero no consigue descargar nada y termina con el aviso «No se pudieron descargar todos los días».
- La aplicación online no puede descargar los precios en tiempo real. Muestra un aviso y usa la última copia guardada en paso_7/datos/tiempo_real.csv.gz, indicando cuándo se publicaron esos precios.

Mientras dure el bloqueo, la recogida y la copia de precios se lanzan desde un equipo local y se suben a GitHub, como se explica a continuación.

## Actualizar los datos desde el equipo local

Con el entorno virtual activado y desde esta carpeta (en el ejemplo, para el día anterior, 8 de diciembre de 2026):

    git pull
    python historico.py 2026-12-08 2026-12-08
    cd paso_7
    python -c "import tiempo_real as t; tabla, publicado = t.descargar(timeout=120); t.guardar(tabla, publicado)"
    cd ..
    git add historico paso_7/datos/tiempo_real.csv.gz
    git commit -m "Recogida y copia de precios desde el equipo local"
    git push

Al hacer git push, Streamlit Cloud actualiza la aplicación online con la nueva copia. Para cargar los días nuevos en PostgreSQL basta con ejecutar python cargar_postgres.py (ver PASO_3.md y paso_10/LEEME.md).

## Estructura

| Carpeta o archivo | Contenido |
|---|---|
| LEEME.md, historico.py, comparar_semana.py, piloto/ | Pasos 1 y 2: descarga del histórico desde la API del Ministerio y primera comparación |
| PASO_3.md, cargar_postgres.py, compose.yaml, db/ | Paso 3: carga en PostgreSQL con Docker |
| paso_4/ | Histórico completo de dos años en Parquet mensual y calendario de cobertura |
| paso_5/ | Previsión de referencia (último precio conocido) evaluada sobre el periodo de prueba |
| paso_6/ | Modelo HistGradientBoosting, validación temporal y comparación con la referencia |
| paso_7/ | Aplicación Streamlit + Folium, preparación de datos, CSV para Tableau y pruebas |
| paso_8/ | Comparación del modelo con y sin cotizaciones del Brent |
| paso_9/ | Calidad de los datos y agregaciones con Apache Spark (PySpark), contrastadas con DuckDB |
| paso_10/, historico/ | Recogida diaria de precios: programada en GitHub Actions y, desde el 9 de diciembre de 2026, lanzada desde el equipo local |
| .github/workflows/ | GitHub Actions: pruebas en cada envío (pruebas.yml), procesamiento con Spark en Linux (spark.yml), recogida diaria (recogida.yml) y construcción de la imagen Docker de la aplicación (docker.yml) |

Cada carpeta tiene un LEEME.md con el detalle y las instrucciones para reproducirla.

## Ejecutar la aplicación en local

Con Python 3.12 y desde esta carpeta:

    python -m venv .venv
    .venv\Scripts\activate          (en Linux o macOS: source .venv/bin/activate)
    python -m pip install -r paso_6/requirements.txt -r paso_7/requirements.txt
    python -m unittest discover paso_7 -v
    streamlit run paso_7/app.py

En local la aplicación descarga los precios en tiempo real del Ministerio. Los demás datos que usa ya están en paso_7/datos/. Para regenerarlos desde el histórico: python paso_7/preparar.py.

## Fuentes de datos

- Precios de carburantes: Ministerio para la Transición Ecológica y el Reto Demográfico, servicio REST del Geoportal de Gasolineras (datos abiertos).
- Brent y tipo de cambio euro/dólar: Banco de la Reserva Federal de San Luis (FRED), series DCOILBRENTEU y DEXUSEU.
- Mapas: © OpenStreetMap contributors.
