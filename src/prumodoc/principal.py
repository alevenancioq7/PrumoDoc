import io
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from .pagina import DocumentoNaoEncontrado, localizar_folha, recortar_cantos

# a página que abre no navegador
SITE = Path(__file__).with_name("site.html") 

# maior upload aceito, em bytes (fotos de celular ficam bem abaixo disso)
TAMANHO_MAXIMO = 25 * 1024 * 1024

# guarda a última foto girada, para o ajuste dos cantos não precisar reenviá-la
MEMORIA = {}

class PedidoInvalido(ValueError):
    """O navegador enviou um pedido com dados inválidos."""

# converte a imagem para bytes (PNG ou JPEG)
def para_bytes(imagem: Image.Image, formato: str, **opcoes) -> bytes:
    saida = io.BytesIO()
    imagem.save(saida, format=formato, **opcoes)
    return saida.getvalue()

class Servidor(BaseHTTPRequestHandler):
    
    # entrega a página do site
    def do_GET(self):
        if urlparse(self.path).path not in ("/", "/index.html"):
            self.responder(404, "text/plain; charset=utf-8", b"Rota desconhecida.", {})
            return
        self.responder(200, "text/html; charset=utf-8", SITE.read_bytes(), {})

    # recebe os pedidos do site
    def do_POST(self):
        rota = urlparse(self.path)
        tamanho = self.headers.get("Content-Length")
        if tamanho is None or not tamanho.isdigit():
            self.responder(400, "text/plain; charset=utf-8", b"Pedido sem Content-Length.", {})
            return
        if int(tamanho) > TAMANHO_MAXIMO:
            aviso = f"A imagem passa do limite de {TAMANHO_MAXIMO // (1024 * 1024)} MB."
            self.responder(413, "text/plain; charset=utf-8", aviso.encode(), {})
            return
        corpo = self.rfile.read(int(tamanho))

        acao = {"/analisar": self.analisar, "/recortar": self.recortar}.get(rota.path)
        if acao is None:
            self.responder(404, "text/plain; charset=utf-8", b"Rota desconhecida.", {})
            return

        try:
            tipo, conteudo, extras = acao(corpo, parse_qs(rota.query))
        except PedidoInvalido as erro:
            self.responder(400, "text/plain; charset=utf-8", str(erro).encode(), {})
            return
        except DocumentoNaoEncontrado as erro:
            aviso = f"Não encontrei a folha nessa imagem: {erro}"
            self.responder(400, "text/plain; charset=utf-8", aviso.encode(), {})
            return
        except (UnidentifiedImageError, ValueError, KeyError, OSError, cv2.error):
            self.responder(400, "text/plain; charset=utf-8", "Não consegui identificar o documento nessa imagem.".encode(), {})
            return
        self.responder(200, tipo, conteudo, extras)

    def analisar(self, corpo: bytes, consulta: dict):
        imagem = ImageOps.exif_transpose(Image.open(io.BytesIO(corpo)))  # respeita a orientação do celular
        girada, cantos = localizar_folha(imagem)
        MEMORIA["girada"] = girada
        previa = girada.copy()
        previa.thumbnail((1600, 1600))
        fracoes = cantos / (girada.width, girada.height)  
        extras = {"X-Cantos": ",".join(f"{valor:.5f}" for valor in fracoes.ravel())}
        return "image/jpeg", para_bytes(previa, "JPEG", quality=88), extras

    def recortar(self, corpo: bytes, consulta: dict):
        if "girada" not in MEMORIA:
            raise PedidoInvalido("Envie uma imagem antes de ajustar os cantos.")
        girada = MEMORIA["girada"]
        fracoes = ler_cantos(consulta)
        cantos = (fracoes * (girada.width, girada.height)).astype(np.float32)
        return "image/png", para_bytes(recortar_cantos(girada, cantos), "PNG"), {}

    def responder(self, codigo: int, tipo: str, conteudo: bytes, extras: dict):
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

def ler_cantos(consulta: dict) -> np.ndarray:
    """Lê os 8 números de ?cantos=... e recusa valores fora da imagem."""
    texto = consulta.get("cantos", [""])[0]
    valores = texto.split(",")
    if len(valores) != 8:
        raise PedidoInvalido("Os cantos precisam de 8 números no formato x1,y1,x2,y2,x3,y3,x4,y4.")
    try:
        fracoes = np.array(valores, dtype=float).reshape(4, 2)
    except ValueError:
        raise PedidoInvalido("Os cantos precisam ser números.") from None
    if not np.isfinite(fracoes).all():
        raise PedidoInvalido("Os cantos precisam ser números finitos.")
    if (fracoes < 0).any() or (fracoes > 1).any():
        raise PedidoInvalido("Os cantos devem ficar dentro da imagem (entre 0 e 1).")
    x, y = fracoes[:, 0], fracoes[:, 1]
    area = 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
    if area < 1e-4:
        raise PedidoInvalido("Os cantos não formam uma área válida.")
    return fracoes

def main(porta: int = 0) -> None:
    servidor = HTTPServer(("127.0.0.1", porta), Servidor)  # porta 0: o sistema escolhe uma porta livre
    endereco = f"http://127.0.0.1:{servidor.server_port}"
    webbrowser.open(endereco)  # abre o navegador sozinho
    print(f"PrumoDoc aberto em {endereco}  (aperte Ctrl+C para encerrar)")
    servidor.serve_forever()

if __name__ == "__main__":
    main()