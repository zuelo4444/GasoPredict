"""Pruebas de caja negra de la búsqueda y la recomendación.

Ejecutar desde la carpeta GasoPredict:  python -m unittest discover paso_7
"""
import json
import unittest
from pathlib import Path

import pandas as pd

from logica import ahorro, centro, cercanas, color_precio, distancia_km, recomendacion
from tiempo_real import convertir, guardar, leer_copia

DATOS = Path(__file__).resolve().parent / "datos"

ESTACIONES = pd.DataFrame([
    # ideess, rotulo, provincia, municipio, latitud, longitud, carburante, precio
    ("1", "A", "MADRID", "Madrid", 40.4168, -3.7038, "Gasolina 95 E5", 1.559),
    ("2", "B", "MADRID", "Madrid", 40.4200, -3.7000, "Gasolina 95 E5", 1.499),
    ("3", "C", "MADRID", "Getafe", 40.3057, -3.7329, "Gasolina 95 E5", 1.479),
    ("4", "D", "BARCELONA", "Barcelona", 41.3874, 2.1686, "Gasolina 95 E5", 1.399),
    ("5", "E", "MADRID", "Madrid", 40.4300, -3.6900, "Gasolina 95 E5", 1.499),
    ("2", "B", "MADRID", "Madrid", 40.4200, -3.7000, "Gasoleo A", 1.429),
], columns=["ideess", "rotulo", "provincia", "municipio", "latitud", "longitud", "carburante", "precio"])

SOL = (40.4168, -3.7038)


class Distancia(unittest.TestCase):
    def test_madrid_barcelona(self):
        # Distancia en línea recta de referencia: unos 505 km.
        d = distancia_km(*SOL, [41.3874], [2.1686])[0]
        self.assertAlmostEqual(d, 505, delta=5)

    def test_mismo_punto(self):
        self.assertAlmostEqual(distancia_km(*SOL, [SOL[0]], [SOL[1]])[0], 0, places=6)


class Busqueda(unittest.TestCase):
    def test_respeta_radio_y_carburante(self):
        r = cercanas(ESTACIONES, *SOL, "Gasolina 95 E5", 5)
        self.assertEqual(set(r.ideess), {"1", "2", "5"})
        self.assertTrue((r.carburante == "Gasolina 95 E5").all())
        self.assertTrue((r.distancia_km <= 5).all())

    def test_ordena_por_precio_y_luego_distancia(self):
        r = cercanas(ESTACIONES, *SOL, "Gasolina 95 E5", 5)
        # 2 y 5 cuestan lo mismo; 2 está más cerca de Sol.
        self.assertEqual(list(r.ideess), ["2", "5", "1"])

    def test_radio_mayor_incluye_getafe(self):
        r = cercanas(ESTACIONES, *SOL, "Gasolina 95 E5", 20)
        self.assertEqual(r.ideess.iloc[0], "3")

    def test_limite(self):
        self.assertEqual(len(cercanas(ESTACIONES, *SOL, "Gasolina 95 E5", 1000, limite=2)), 2)

    def test_sin_resultados(self):
        self.assertTrue(cercanas(ESTACIONES, 28.1, -15.4, "Gasolina 95 E5", 10).empty)

    def test_carburante_inexistente(self):
        self.assertTrue(cercanas(ESTACIONES, *SOL, "Hidrogeno", 50).empty)

    def test_entradas_invalidas(self):
        with self.assertRaises(ValueError):
            cercanas(ESTACIONES, *SOL, "Gasolina 95 E5", 0)
        with self.assertRaises(ValueError):
            cercanas(ESTACIONES, 95, 0, "Gasolina 95 E5", 5)
        with self.assertRaises(ValueError):
            cercanas(ESTACIONES, *SOL, "Gasolina 95 E5", 5, limite=0)

    def test_centro(self):
        lat, lon = centro(ESTACIONES, "MADRID", "Getafe")
        self.assertAlmostEqual(lat, 40.3057)
        with self.assertRaises(ValueError):
            centro(ESTACIONES, "SORIA")


class Recomendacion(unittest.TestCase):
    def test_bajada(self):
        r = recomendacion(1.50, 1.48, 4.8)
        self.assertEqual(r["accion"], "esperar")
        self.assertAlmostEqual(r["cambio_cent"], -2.0)

    def test_subida(self):
        self.assertEqual(recomendacion(1.50, 1.52, 4.8)["accion"], "repostar")

    def test_sin_cambio(self):
        r = recomendacion(1.50, 1.50, 4.8)
        self.assertEqual(r["accion"], "repostar")
        self.assertIn("No se prevén cambios", r["texto"])

    def test_umbral_exacto(self):
        self.assertEqual(recomendacion(1.50, 1.49, 4.8)["accion"], "esperar")
        self.assertEqual(recomendacion(1.50, 1.495, 4.8)["accion"], "repostar")

    def test_precio_invalido(self):
        with self.assertRaises(ValueError):
            recomendacion(0, 1.5, 4.8)


class Varios(unittest.TestCase):
    def test_ahorro(self):
        self.assertEqual(ahorro(1.479, 1.559), 4.0)
        with self.assertRaises(ValueError):
            ahorro(1.4, 1.5, 0)

    def test_colores(self):
        zona = [1.40, 1.45, 1.50, 1.55, 1.60, 1.65]
        self.assertEqual(color_precio(1.40, zona), "green")
        self.assertEqual(color_precio(1.52, zona), "orange")
        self.assertEqual(color_precio(1.65, zona), "red")
        self.assertEqual(color_precio(1.5, []), "gray")


@unittest.skipUnless((DATOS / "metadatos.json").exists(), "Ejecuta antes paso_7/preparar.py")
class DatosPreparados(unittest.TestCase):
    """Comprueba la coherencia de los archivos que genera preparar.py."""

    @classmethod
    def setUpClass(cls):
        cls.meta = json.loads((DATOS / "metadatos.json").read_text(encoding="utf-8"))
        cls.est = pd.read_csv(DATOS / "estaciones.csv.gz", dtype={"ideess": str})
        cls.prev = pd.read_csv(DATOS / "previsiones.csv", dtype={"ideess": str})

    def test_sin_duplicados(self):
        self.assertFalse(self.est.duplicated(["ideess", "carburante"]).any())
        self.assertFalse(self.prev.ideess.duplicated().any())

    def test_precios_y_coordenadas(self):
        self.assertTrue(self.est.precio.between(0.3, 4).all())
        self.assertTrue(self.est.latitud.between(27.5, 44).all())
        self.assertTrue(self.est.longitud.between(-18.5, 4.5).all())

    def test_previsiones_cubren_estaciones(self):
        g95 = set(self.est.loc[self.est.carburante == "Gasolina 95 E5", "ideess"])
        cubiertas = len(g95 & set(self.prev.ideess)) / len(g95)
        self.assertGreater(cubiertas, 0.95)

    def test_peso_del_modelo(self):
        # Con peso 0 la previsión operativa es el precio actual.
        if self.meta["peso_modelo"] == 0:
            self.assertTrue((self.prev.prevision - self.prev.precio_hoy).abs().max() < 1e-6)


class TiempoReal(unittest.TestCase):
    """Conversión de una respuesta de la API con el mismo formato que publica el Ministerio."""

    DOC = {"Fecha": "08/12/2026 10:45:12", "ResultadoConsulta": "OK", "ListaEESSPrecio": [
        {"IDEESS": "4669", "R\u00f3tulo": "galp ", "Provincia": "MADRID", "Municipio": "Madrid",
         "Direcci\u00f3n": "CALLE X, 1", "Horario": "L-D: 24H", "Latitud": "40,416800",
         "Longitud (WGS84)": "-3,703800", "Tipo Venta": "P", "Precio Gasolina 95 E5": "1,489",
         "Precio Gasoleo A": "1,399", "Precio Gasolina 98 E5": "", "Precio Adblue": "0,999"},
        {"IDEESS": "2", "R_x00F3_tulo": "COOP", "Provincia": "MADRID", "Municipio": "Madrid",
         "Latitud": "40,5", "Longitud (WGS84)": "-3,6", "Tipo Venta": "R", "Precio Gasolina 95 E5": "1,300"},
        {"IDEESS": "3", "R\u00f3tulo": "SIN COORD", "Provincia": "MADRID", "Municipio": "Madrid",
         "Latitud": "", "Longitud (WGS84)": "", "Tipo Venta": "P", "Precio Gasolina 95 E5": "1,300"},
    ]}

    def test_conversion(self):
        tabla, publicado = convertir(self.DOC)
        self.assertEqual(publicado.hour, 10)
        # Solo la estación pública con coordenadas; sin precios vacíos ni AdBlue.
        self.assertEqual(set(tabla.ideess), {"4669"})
        self.assertEqual(sorted(tabla.carburante), ["Gasoleo A", "Gasolina 95 E5"])
        fila = tabla[tabla.carburante == "Gasolina 95 E5"].iloc[0]
        self.assertAlmostEqual(fila.precio, 1.489)
        self.assertAlmostEqual(fila.longitud, -3.7038)
        self.assertEqual(fila.rotulo, "GALP")

    def test_respuesta_fallida(self):
        with self.assertRaises(ValueError):
            convertir({"ResultadoConsulta": "ERROR", "ListaEESSPrecio": []})

    def test_copia(self):
        import tempfile
        tabla, publicado = convertir(self.DOC)
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / "copia.csv.gz"
            guardar(tabla, publicado, ruta)
            leida, fecha = leer_copia(ruta)
        self.assertEqual(fecha, publicado)
        self.assertEqual(len(leida), len(tabla))
        self.assertEqual(leida.ideess.iloc[0], "4669")


if __name__ == "__main__":
    unittest.main()
