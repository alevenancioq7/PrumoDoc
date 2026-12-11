import io
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from .pagina import localizar_folha, recortar_cantos

# a página que abre no navegador
SITE = Path(__file__).with_name("site.html") 

# guarda a última foto girada, para o ajuste dos cantos não precisar reenviá-la
MEMORIA = {}

# converte a imagem para bytes (PNG ou JPEG)
def para_bytes(imagem, formato, **opcoes):
    saida = io.BytesIO()
    imagem.save(saida, format=formato, **opcoes)
    return saida.getvalue()

class Servidor(BaseHTTPRequestHandler):
    
    # entrega a página do site
    def do_GET(self):
        self.responder(200, "text/html; charset=utf-8", SITE.read_bytes(), {})

    # recebe os pedidos do site
    def do_POST(self):
        rota = urlparse(self.path)
        corpo = self.rfile.read(int(self.headers["Content-Length"]))

        try:
            acao = {"/analisar": self.analisar, "/recortar": self.recortar}[rota.path]
            tipo, conteudo, extras = acao(corpo, parse_qs(rota.query))
        except (UnidentifiedImageError, ValueError, KeyError, cv2.error):
            self.responder(400, "text/plain; charset=utf-8", "Não consegui identificar o documento nessa imagem.".encode(), {})
            return
        self.responder(200, tipo, conteudo, extras)

    def analisar(self, corpo, consulta):
        imagem = ImageOps.exif_transpose(Image.open(io.BytesIO(corpo)))  # respeita a orientação do celular
        girada, cantos = localizar_folha(imagem)
        MEMORIA["girada"] = girada
        previa = girada.copy()
        previa.thumbnail((1600, 1600))
        fracoes = cantos / (girada.width, girada.height)  
        extras = {"X-Cantos": ",".join(f"{valor:.5f}" for valor in fracoes.ravel())}
        return "image/jpeg", para_bytes(previa, "JPEG", quality=88), extras

    def recortar(self, corpo, consulta):
        girada = MEMORIA["girada"]
        fracoes = np.array(consulta["cantos"][0].split(","), dtype=float).reshape(4, 2)
        cantos = (fracoes * (girada.width, girada.height)).astype(np.float32)
        return "image/png", para_bytes(recortar_cantos(girada, cantos), "PNG"), {}

    def responder(self, codigo, tipo, conteudo, extras):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(conteudo)))

        for nome, valor in extras.items():
            self.send_header(nome, valor)
        self.end_headers()
        self.wfile.write(conteudo)

    # não mostra cada pedido no terminal
    def log_message(self, *argumentos):
        pass

def main():
    servidor = HTTPServer(("127.0.0.1", 0), Servidor)  # porta 0: o sistema escolhe uma porta livre
    endereco = f"http://127.0.0.1:{servidor.server_port}"
    webbrowser.open(endereco)  # abre o navegador sozinho
    print(f"PrumoDoc aberto em {endereco}  (aperte Ctrl+C para encerrar)")
    servidor.serve_forever()

if __name__ == "__main__":
    main()