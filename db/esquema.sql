CREATE TABLE IF NOT EXISTS precios (
    fecha date NOT NULL,
    ideess text NOT NULL,
    rotulo text,
    provincia text,
    municipio text,
    latitud numeric CHECK (latitud BETWEEN -90 AND 90),
    longitud numeric CHECK (longitud BETWEEN -180 AND 180),
    tipo_venta text,
    carburante text NOT NULL,
    precio_publicado numeric NOT NULL CHECK (precio_publicado > 0),
    PRIMARY KEY (fecha, ideess, carburante)
);
CREATE TABLE IF NOT EXISTS cargas (
    fecha date PRIMARY KEY,
    sha256_csv text NOT NULL,
    filas bigint NOT NULL CHECK (filas > 0),
    cargado_en timestamptz NOT NULL DEFAULT now()
);
