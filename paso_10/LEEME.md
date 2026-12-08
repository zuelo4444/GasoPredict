# GasoPredict · Recogida diaria automática

## Qué hace

Cumple el primer objetivo específico de la propuesta: un proceso automático que consulta cada día la API pública del Ministerio para la Transición Ecológica y guarda los precios para cargarlos en PostgreSQL.

El flujo .github/workflows/recogida.yml se ejecuta solo en GitHub Actions todos los días, a las 06:17 y a las 12:17 UTC (07:17 y 13:17 en Madrid en invierno). En cada ejecución:

1. Calcula el día anterior en hora de Madrid.
2. Ejecuta historico.py, el mismo descargador del paso 2, contra la operación histórica de la API (EstacionesTerrestresHist). El script comprueba que la fecha devuelta coincide con la pedida, que no hay estaciones repetidas y que los precios son positivos.
3. Guarda el resultado en historico/AAAA-MM-DD.csv.gz y lo sube al repositorio con un commit automático («Recogida diaria de precios: …»).

Si a las 06:17 el Ministerio todavía no ha publicado el día, la ejecución termina con un aviso y la de las 12:17 lo recoge. Si el archivo del día ya existe, historico.py lo salta, así que repetir la ejecución no duplica datos.

## Cargar los días nuevos en PostgreSQL

La base de datos del paso 3 se ejecuta en local con Docker. Para incorporar los días recogidos, desde la carpeta GasoPredict:

    git pull
    docker compose up -d --wait
    python cargar_postgres.py

En PowerShell hay que definir antes POSTGRES_PASSWORD y DATABASE_URL, como indica PASO_3.md. cargar_postgres.py lee todos los archivos de historico/. Salta los días ya cargados, porque comprueba la huella SHA-256 de cada archivo, y carga los nuevos en una transacción por día.

## Ejecutar a mano

En la pestaña Actions del repositorio: «Recogida diaria» → «Run workflow». Si se dejan vacías las fechas, descarga el día anterior. Si se indican, descarga el rango, por ejemplo para recuperar días en los que GitHub no ejecutó el flujo.

## Limitaciones

- GitHub puede retrasar las ejecuciones programadas en momentos de mucha carga, y desactiva los flujos programados de repositorios públicos sin actividad durante 60 días.
- Cada día ocupa del orden de medio megabyte comprimido. Un año completo sumaría unos 200 MB al repositorio. Para un uso continuado habría que guardar los archivos en un almacenamiento externo o directamente en una base de datos alojada.
- Los días 21 y 22 de mayo de 2025 el Ministerio no publicó datos por una parada técnica. historico.py los salta.
