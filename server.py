from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse
from pathlib import Path
import math
import json
import tensorflow as tf
import numpy as np

BASE_DIR = Path(__file__).resolve().parent
APP_DIR = BASE_DIR / 'chat_conversor'

# Subclase de Dense que ignora quantization_config al cargar modelos .h5
class PatchedDense(tf.keras.layers.Dense):
    def __init__(self, *args, **kwargs):
        kwargs.pop('quantization_config', None)
        super().__init__(*args, **kwargs)

model = tf.keras.models.load_model(
    APP_DIR / 'modelo' / 'conversor.h5',
    custom_objects={'Dense': PatchedDense}
)
port = 3000


UNIT_LABELS = {
    'celsius': '°C',
    'fahrenheit': '°F',
    'kelvin': 'K',
}


def convert_temperature(value: float, from_unit: str, to_unit: str) -> tuple[float, str]:
    if from_unit not in UNIT_LABELS or to_unit not in UNIT_LABELS:
        raise ValueError('Selecciona unidades de temperatura válidas.')

    if from_unit == to_unit:
        return value, UNIT_LABELS[to_unit]

    if from_unit == 'fahrenheit':
        celsius = (value - 32) * 5 / 9
    elif from_unit == 'kelvin':
        celsius = value - 273.15
    else:
        celsius = value

    if to_unit == 'celsius':
        result = celsius
    elif to_unit == 'kelvin':
        result = celsius + 273.15
    else:
        prediction = model.predict(np.array([[celsius]], dtype=np.float32), verbose=0)
        result = float(prediction[0][0])

    return result, UNIT_LABELS[to_unit]


class miServidor(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(APP_DIR), **kwargs)

    def do_GET(self):
        if urlparse(self.path).path == "/":
            self.path = "/chat/index.html"
        return super().do_GET()

    def do_POST(self):
        try:
            longitud = int(self.headers.get('Content-Length', '0'))
            datos = json.loads(self.rfile.read(longitud))
            valor = float(datos['value'])
            if not math.isfinite(valor):
                raise ValueError('La temperatura debe ser un número finito.')
            unidad_origen = datos['from_unit']
            unidad_destino = datos['to_unit']
            resultado, unidad = convert_temperature(valor, unidad_origen, unidad_destino)
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            self.send_response(400)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.end_headers()
            self.wfile.write(json.dumps({'error': str(error)}).encode('utf-8'))
            return

        respuesta = {'result': resultado, 'unit': unidad}
        cuerpo = json.dumps(respuesta).encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

print("Servidor ejecutandose en el puerto", port)
server = HTTPServer(("localhost", port), miServidor)
server.serve_forever()