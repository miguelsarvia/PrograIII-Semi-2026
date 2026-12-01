from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib import parse
from urllib.parse import urlparse
from pathlib import Path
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

class miServidor(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(APP_DIR), **kwargs)

    def do_GET(self):
        if urlparse(self.path).path == "/":
            self.path = "/chat/index.html"
        return super().do_GET()
    
    def do_POST(self):
        longitud = int(self.headers['Content-Length'])
        datos = self.rfile.read(longitud)
        datos = datos.decode("utf-8")
        datos = parse.unquote(datos)
        datos = json.loads(datos)
        c = int(datos['celsius'])
        prediccion = model.predict(np.array([c]))
        resp = {"grados": str(prediccion[0][0])}
        
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(resp).encode("utf-8"))

print("Servidor ejecutandose en el puerto", port)
server = HTTPServer(("localhost", port), miServidor)
server.serve_forever()