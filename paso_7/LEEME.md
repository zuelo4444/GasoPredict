# GasoPredict · Aplicación web y datos para el cuadro de mando

## Qué incluye

- preparar.py lee el histórico Parquet del paso 4 y el modelo del paso 6. Genera los archivos de datos/ que usa la aplicación y los CSV de tableau/ para el cuadro de mando.
- app.py es la aplicación Streamlit. El usuario elige su ubicación (provincia y municipio o coordenadas), el carburante y la distancia máxima. La aplicación muestra en un mapa Folium las gasolineras más baratas dentro de ese radio, una tabla ordenada por precio, el ahorro de un depósito de 50 litros y la recomendación de repostar hoy o esperar.
- tiempo_real.py descarga los precios actuales de la API pública del Ministerio (operación EstacionesTerrestres, sin clave). La aplicación los usa por defecto y los renueva cada 30 minutos o al pulsar «Actualizar precios». Cada descarga correcta se guarda en datos/tiempo_real.csv.gz; si la API no responde, la aplicación muestra esa copia con un aviso, y si tampoco existe, usa el último día del histórico. Desde el 9 de diciembre de 2026 el Ministerio no responde a las conexiones desde Streamlit Cloud, así que la versión online espera hasta 30 segundos y muestra la última copia subida al repositorio, con su fecha y hora de publicación. En local la aplicación sí descarga los precios en tiempo real. La copia se actualiza desde el equipo local, como explica paso_10/LEEME.md.
- logica.py reúne la búsqueda por distancia, la recomendación y el cálculo del ahorro. Está separada de la interfaz para poder probarla.
- test_logica.py contiene pruebas de caja negra de esas funciones y comprobaciones de los datos generados.

## Reproducción

Desde la carpeta GasoPredict y con Python 3.12:

    python -m pip install -r paso_6/requirements.txt -r paso_7/requirements.txt
    python paso_7/preparar.py
    python paso_7/tiempo_real.py
    python -m unittest discover paso_7 -v
    streamlit run paso_7/app.py

tiempo_real.py comprueba la conexión con la API y deja una copia para la demostración. No es obligatorio: la aplicación descarga los precios al arrancar.

La aplicación se abre en http://localhost:8501.

Con Docker, desde la carpeta GasoPredict:

    docker build -f paso_7/Dockerfile -t gasopredict-app .
    docker run --rm -p 8501:8501 gasopredict-app

La imagen parte de python:3.12-slim e incluye la aplicación, sus datos y los resultados de los pasos 6, 8 y 9 que muestran las pestañas «Fiabilidad del modelo» y «Cómo funciona». El archivo .dockerignore de la raíz excluye el entorno virtual, el historial de Git y el Parquet del histórico, que la aplicación no necesita. El flujo .github/workflows/docker.yml construye la imagen en GitHub Actions, arranca el contenedor y comprueba que la aplicación responde. Se ejecuta en cada envío que modifica paso_7.

## Archivos generados

| Archivo | Contenido |
|---|---|
| datos/estaciones.csv.gz | Último día del histórico: estaciones de venta pública con coordenadas dentro de España y precio de cada gasolina y gasóleo |
| datos/previsiones.csv | Precio del último día y previsión a siete días de gasolina 95 E5 por estación. prevision aplica el peso elegido en el paso 6; prevision_hgb es el regresor sin ponderar |
| datos/serie_g95.csv.gz | Últimos 90 días de gasolina 95 E5 por estación |
| datos/nacional.csv | Mediana y percentiles 10 y 90 diarios de gasolina 95 E5 y gasóleo A |
| datos/metadatos.json | Fechas, peso del modelo, MAE de prueba y carburantes disponibles |
| tableau/provincias_mensual.csv | Mediana y media mensual por provincia y carburante |
| tableau/marcas_mensual.csv | Mediana y media mensual de las 12 marcas con más estaciones; el resto se agrupa en OTRAS |
| tableau/estaciones_ultimo_dia.csv | Las mismas filas que datos/estaciones.csv.gz, sin comprimir, para el mapa de Tableau |

Los precios se expresan en euros por litro. Las distancias son en línea recta (fórmula de Haversine), no por carretera.

## Regla de recomendación

Solo se emite para gasolina 95 E5 y para la gasolinera más barata de la búsqueda. Si la previsión baja al menos 1 céntimo/l, se recomienda esperar; si sube al menos 1 céntimo/l o no cambia, se recomienda repostar. El mensaje muestra el MAE de la prueba del paso 6. Como la validación eligió peso cero, la previsión operativa coincide con el precio actual y la recomendación será repostar mientras no se adopte un modelo que mejore la referencia.

## Limitaciones de esta entrega

- En modo tiempo real, la previsión se apoya en el resultado del paso 6: con peso cero, la previsión a siete días es el precio actual. Si un modelo futuro obtiene peso distinto de cero, necesitará el histórico hasta el día actual para calcular sus variables, y la aplicación lo indicará en lugar de recomendar.
- La serie de 90 días y las medianas provienen del histórico y terminan el 7 de diciembre de 2026.
- La ubicación por municipio usa el punto medio de sus gasolineras.
- La aplicación y los scripts se comprobaron con el histórico y la API reales el 8 de diciembre de 2026. preparar.py generó 11.426 estaciones con coordenadas y 10.994 previsiones, tiempo_real.py descargó los precios de 11.407 estaciones y las 24 pruebas pasaron. GitHub Actions repite las pruebas en cada envío (.github/workflows/pruebas.yml).
