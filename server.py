"""
Servidor Python nativo (sin Flask/Django) para inferencia del modelo conversor.h5
Convierte grados Celsius a Fahrenheit usando una red neuronal entrenada.

Requisitos:
    pip install tensorflow numpy

Uso:
    python server.py
    -> Escucha en http://localhost:8000
"""

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

# Carga perezosa del modelo para no bloquear el arranque
model = None


def load_model():
    """Carga el modelo Keras una sola vez al primer uso.

    Usa un Dense compatible que ignora 'quantization_config' para evitar
    el error de incompatibilidad entre versiones de Keras 3.x y TF antiguo.
    """
    global model
    if model is None:
        try:
            import tensorflow as tf  # type: ignore

            # ── Capa Dense compatible con distintas versiones de Keras ──────
            class CompatDense(tf.keras.layers.Dense):
                """Subclase de Dense que descarta kwargs desconocidos como
                'quantization_config' introducido en Keras 3.x."""
                def __init__(self, *args, **kwargs):
                    kwargs.pop("quantization_config", None)
                    super().__init__(*args, **kwargs)

            model_path = os.path.join(
                os.path.dirname(__file__), "chat_conversor", "modelo", "conversor.h5"
            )
            model = tf.keras.models.load_model(
                model_path,
                custom_objects={"Dense": CompatDense},
                compile=False,          # evita errores adicionales de compilación
            )
            print(f"[INFO] Modelo cargado desde: {model_path}")
        except Exception as exc:
            print(f"[ERROR] No se pudo cargar el modelo: {exc}")
            raise
    return model


def predict_fahrenheit(celsius: float) -> float:
    """Realiza la predicción con el modelo."""
    import numpy as np  # type: ignore
    m = load_model()
    input_data = np.array([[celsius]], dtype="float32")
    result = m.predict(input_data, verbose=0)
    return float(result[0][0])


class ConversorHandler(BaseHTTPRequestHandler):
    """Manejador HTTP para las rutas de la API y archivos estáticos."""

    # ------------------------------------------------------------------ #
    #  Helpers                                                             #
    # ------------------------------------------------------------------ #
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _serve_static(self, file_path: str, content_type: str) -> None:
        full_path = os.path.join(os.path.dirname(__file__), file_path.lstrip("/"))
        if not os.path.isfile(full_path):
            self._send_json(404, {"error": f"Archivo no encontrado: {file_path}"})
            return
        with open(full_path, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    # ------------------------------------------------------------------ #
    #  OPTIONS (preflight CORS)                                            #
    # ------------------------------------------------------------------ #
    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._cors_headers()
        self.end_headers()

    # ------------------------------------------------------------------ #
    #  GET  –  archivos estáticos                                          #
    # ------------------------------------------------------------------ #
    def do_GET(self) -> None:
        routes = {
            "/":           ("chat_conversor/chat/index.html",  "text/html; charset=utf-8"),
            "/index.html": ("chat_conversor/chat/index.html",  "text/html; charset=utf-8"),
            "/styles.css": ("chat_conversor/chat/styles.css",  "text/css; charset=utf-8"),
            "/app.js":     ("chat_conversor/chat/app.js",      "application/javascript; charset=utf-8"),
        }
        if self.path in routes:
            file_name, mime = routes[self.path]
            self._serve_static(file_name, mime)
        else:
            self._send_json(404, {"error": "Ruta no encontrada"})

    # ------------------------------------------------------------------ #
    #  POST  /api/convertir                                                #
    # ------------------------------------------------------------------ #
    def do_POST(self) -> None:
        if self.path != "/api/convertir":
            self._send_json(404, {"error": "Ruta POST no encontrada"})
            return

        try:
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length)
            data = json.loads(raw)
        except (ValueError, json.JSONDecodeError) as exc:
            self._send_json(400, {"error": f"JSON inválido: {exc}"})
            return

        celsius = data.get("celsius")
        if celsius is None:
            self._send_json(400, {"error": 'Se requiere el campo "celsius"'})
            return

        try:
            celsius = float(celsius)
        except (TypeError, ValueError):
            self._send_json(400, {"error": '"celsius" debe ser un número'})
            return

        try:
            fahrenheit = predict_fahrenheit(celsius)
        except Exception as exc:
            self._send_json(500, {"error": f"Error en el modelo: {exc}"})
            return

        self._send_json(
            200,
            {
                "celsius": celsius,
                "fahrenheit": round(fahrenheit, 4),
                "formula_referencia": round(celsius * 9 / 5 + 32, 4),
            },
        )

    # Silencia los logs de acceso en la consola si se desea
    # def log_message(self, format, *args): pass


# ------------------------------------------------------------------ #
#  Punto de entrada                                                    #
# ------------------------------------------------------------------ #
if __name__ == "__main__":
    HOST, PORT = "localhost", 8000
    # Pre-cargar el modelo al arrancar para que la primera petición no tarde
    try:
        load_model()
    except Exception:
        print("[ADVERTENCIA] El modelo no pudo pre-cargarse. Se intentará en la primera solicitud.")

    server = HTTPServer((HOST, PORT), ConversorHandler)
    print(f"[INFO] Servidor corriendo en http://{HOST}:{PORT}")
    print("[INFO] Presiona Ctrl+C para detener.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[INFO] Servidor detenido.")
        server.server_close()