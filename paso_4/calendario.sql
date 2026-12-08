WITH calendario AS (
    SELECT dia::date AS fecha
    FROM generate_series(date '2024-12-08', date '2026-12-07', interval '1 day') AS dia
), totales AS (
    SELECT fecha, count(*) AS precios, count(DISTINCT ideess) AS estaciones,
           count(*) FILTER (WHERE carburante = 'Gasolina 95 E5' AND tipo_venta = 'P') AS estaciones_g95
    FROM precios
    WHERE fecha BETWEEN date '2024-12-08' AND date '2026-12-07'
    GROUP BY fecha
)
SELECT c.fecha, COALESCE(t.precios,0) AS precios, COALESCE(t.estaciones,0) AS estaciones,
       COALESCE(t.estaciones_g95,0) AS estaciones_publicas_g95,
       CASE WHEN t.precios IS NULL AND c.fecha IN (date '2025-05-21', date '2025-05-22') THEN 'sin_datos_fuente'
            WHEN t.precios IS NULL THEN 'pendiente'
            WHEN l.filas = t.precios THEN 'verificada' ELSE 'revisar' END AS estado
FROM calendario c LEFT JOIN totales t USING(fecha) LEFT JOIN cargas l USING(fecha)
ORDER BY c.fecha;
