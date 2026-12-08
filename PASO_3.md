# Paso 3 · Histórico en PostgreSQL

El paquete incluye la quincena del 27 de octubre al 10 de noviembre de 2026. La fecha, la estación y el producto forman la clave primaria. Se conserva el rótulo y la ubicación publicados cada día. Un campo de precio vacío en origen se omite. Por tanto, la cobertura indica estaciones con precio comunicado y puede variar cada día.

## Reproducir la carga

Desde esta carpeta y con Docker Compose y Python 3.10 o posterior instalados, en una terminal Bash:

    export POSTGRES_PASSWORD="$(python -c 'import secrets; print(secrets.token_hex(24))')"
    export DATABASE_URL="postgresql://gasopredict:${POSTGRES_PASSWORD}@localhost:5432/gasopredict"
    docker compose up -d --wait
    python -m pip install "psycopg[binary]==3.3.9"
    python cargar_postgres.py

Guarda la contraseña de esta instancia para futuros arranques. En PowerShell usa estas dos líneas en lugar de las instrucciones export:

    $env:POSTGRES_PASSWORD = python -c "import secrets; print(secrets.token_hex(24))"
    $env:DATABASE_URL = "postgresql://gasopredict:$($env:POSTGRES_PASSWORD)@localhost:5432/gasopredict"

El cargador valida la cabecera y la fecha. Cada día se carga en una transacción. Si el CSV conserva su huella SHA-256, se salta. Si cambia, se reemplaza el día completo. Un error de clave, precio o coordenada revierte ese lote.

## Revisar la cobertura

En Bash:

    docker compose exec -T db psql -U gasopredict -d gasopredict < db/cobertura.sql

En PowerShell:

    Get-Content db/cobertura.sql | docker compose exec -T db psql -U gasopredict -d gasopredict

El resultado de referencia está en cobertura_postgres.csv. Su última columna controla la tabla cargada. Los campos vacíos descartados al transformar el JSON no aparecen en esa columna.

## Ampliar a dos años

Para cubrir dos años completos inmediatamente anteriores al 8 de diciembre de 2026:

    python historico.py 2024-12-08 2026-12-07
    python cargar_postgres.py

El descargador reutiliza los días presentes en la carpeta historico. El intervalo completo tiene 730 días. La verificación del histórico completo requiere contar las fechas, localizar los huecos y cuantificar la cobertura por estación y producto antes del entrenamiento.

## Comprobaciones de esta entrega

Se cargaron los quince CSV en PostgreSQL 16.2 en modo local con COPY y se ejecutaron las dos consultas SQL incluidas. La tabla contiene 642.455 precios. En continuidad_g95.csv figuran 10.689 estaciones de venta pública con gasolina 95 E5 en las quince fechas. El arranque del contenedor y la conexión del cargador psycopg quedan pendientes de una prueba de integración con un servidor que acepte conexiones.
