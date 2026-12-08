# Construir desde la carpeta GasoPredict, después de ejecutar paso_7/preparar.py:
#   docker build -f paso_7/Dockerfile -t gasopredict-app .
#   docker run --rm -p 8501:8501 gasopredict-app
FROM python:3.12-slim
WORKDIR /app
COPY paso_7/requirements.txt paso_7/requirements.txt
RUN pip install --no-cache-dir -r paso_7/requirements.txt
COPY paso_6/resumen.csv paso_6/mensual.csv paso_6/
COPY paso_7/app.py paso_7/logica.py paso_7/tiempo_real.py paso_7/
COPY paso_7/datos paso_7/datos
COPY paso_7/tableau paso_7/tableau
EXPOSE 8501
CMD ["streamlit", "run", "paso_7/app.py", "--server.address=0.0.0.0", "--server.port=8501"]
