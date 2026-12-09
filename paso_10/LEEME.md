# GasoPredict · Recogida diaria de precios

## Qué hace

Responde al primer objetivo específico de la propuesta: un proceso que consulta cada día la API pública del Ministerio para la Transición Ecológica y guarda los precios para cargarlos en PostgreSQL. Está programado en GitHub Actions, pero desde el 9 de diciembre de 2026 hay que lanzarlo desde un equipo local (ver «Situación desde el 9 de diciembre de 2026»).

El flujo .github/workflows/recogida.yml se ejecuta solo en GitHub Actions todos los días, a las 06:17 y a las 12:17 UTC (07:17 y 13:17 en Madrid en invierno). En cada ejecución:

1. Calcula el día anterior en hora de Madrid.
2. Ejecuta historico.py, el mismo descargador del paso 2, contra la operación histórica de la API (EstacionesTerrestresHist). El script comprueba que la fecha devuelta coincide con la pedida, que no hay estaciones repetidas y que los precios son positivos.
3. Guarda el resultado en historico/AAAA-MM-DD.csv.gz y lo sube al repositorio con un commit automático («Recogida diaria de precios: …»).

Si a las 06:17 el Ministerio todavía no ha publicado el día, la ejecución termina con un aviso y la de las 12:17 lo recoge. Si el archivo del día ya existe, historico.py lo salta, así que repetir la ejecución no duplica datos.

## Situación desde el 9 de diciembre de 2026

Desde el 9 de diciembre de 2026, el servicio REST del Ministerio no responde a las conexiones que llegan desde GitHub Actions ni desde Streamlit Cloud (error «Connection timed out»). Desde un equipo en España responde con normalidad, en unos 7,5 segundos.

El flujo recogida.yml sigue programado, pero no consigue descargar nada y termina con el aviso «No se pudieron descargar todos los días». El primer día recogido de forma automática fue el 7 de diciembre de 2026; desde el 8 de diciembre los días se descargan en local.

Mientras dure el bloqueo, la recogida y la copia de precios de la aplicación se lanzan desde el equipo, con el entorno virtual activado y desde la carpeta GasoPredict (en el ejemplo, para el 8 de diciembre):

    git pull
    python historico.py 2026-12-08 2026-12-08
    cd paso_7
    python -c "import tiempo_real as t; tabla, publicado = t.descargar(timeout=120); t.guardar(tabla, publicado)"
    cd ..
    git add historico paso_7/datos/tiempo_real.csv.gz
    git commit -m "Recogida y copia de precios desde el equipo local"
    git push

historico.py hace las mismas comprobaciones que en GitHub Actions y salta los días que ya existen. Al hacer git push, Streamlit Cloud actualiza la aplicación online con la nueva copia de precios, que muestra con su fecha y hora de publicación.

## Cargar los días nuevos en PostgreSQL

La base de datos del paso 3 se ejecuta en local con Docker. Para incorporar los días recogidos, desde la carpeta GasoPredict:

    git pull
    docker compose up -d --wait
    python cargar_postgres.py

En PowerShell hay que definir antes POSTGRES_PASSWORD y DATABASE_URL, como indica PASO_3.md. cargar_postgres.py lee todos los archivos de historico/. Salta los días ya cargados, porque comprueba la huella SHA-256 de cada archivo, y carga los nuevos en una transacción por día.

## Ejecutar a mano

En la pestaña Actions del repositorio: «Recogida diaria» → «Run workflow». Si se dejan vacías las fechas, descarga el día anterior. Si se indican, descarga el rango, por ejemplo para recuperar días en los que GitHub no ejecutó el flujo.

## Limitaciones

- Desde el 9 de diciembre de 2026 el Ministerio no responde a GitHub Actions; la recogida se lanza en local (ver arriba). Para recuperar la automatización habría que ejecutarla en un servidor alojado en España.

- GitHub puede retrasar las ejecuciones programadas en momentos de mucha carga, y desactiva los flujos programados de repositorios públicos sin actividad durante 60 días.
- Cada día ocupa del orden de medio megabyte comprimido. Un año completo sumaría unos 200 MB al repositorio. Para un uso continuado habría que guardar los archivos en un almacenamiento externo o directamente en una base de datos alojada.
- Los días 21 y 22 de mayo de 2025 el Ministerio no publicó datos por una parada técnica. historico.py los salta.
