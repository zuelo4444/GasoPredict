# Imagen de la aplicación web de GasoPredict.
# Construir desde la carpeta GasoPredict:
#   docker build -f paso_7/Dockerfile -t gasopredict-app .
#   docker run --rm -p 8501:8501 gasopredict-app
# y abrir http://localhost:8501
FROM python:3.12-slim
WORKDIR /app

COPY paso_7/requirements.txt paso_7/requirements.txt
RUN pip install --no-cache-dir -r paso_7/requirements.txt

# Resultados que muestran las pestañas «Fiabilidad del modelo» y «Cómo funciona».
COPY paso_6/resumen.csv paso_6/mensual.csv paso_6/
COPY paso_8/resumen.csv paso_8/mensual.csv paso_8/
COPY paso_9/calidad.csv paso_9/comparacion.csv paso_9/tiempos.csv paso_9/
COPY historico historico

# Código y datos de la aplicación.
COPY paso_7/app.py paso_7/logica.py paso_7/tiempo_real.py paso_7/
COPY paso_7/datos paso_7/datos
COPY paso_7/tableau paso_7/tableau

EXPOSE 8501
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"
CMD ["streamlit", "run", "paso_7/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
