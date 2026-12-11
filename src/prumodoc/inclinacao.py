# estimativa do ângulo de inclinação de um documento
import numpy as np
from PIL import Image, ImageOps
from .gradiente import magnitude_gradiente

ANGULOS_TESTADOS = np.arange(-15, 15.25, 0.25)
LADO_MAXIMO = 800
MARGEM_CENTRAL = 0.2

# função objetivo para variância da soma dos pixels de cada linha
def variancia_projecao(bordas: Image.Image) -> float:

    # projeção horizontal
    projecao = np.asarray(bordas, dtype = float).sum(axis = 1)
    return projecao.var()

# devolve o ângulo de inclinação do documento em graus
def estimar_angulo(imagem: Image.Image) -> float:

    centro = ImageOps.crop(imagem, int(MARGEM_CENTRAL * min(imagem.size)))
    reduzida = centro.convert("L")
    reduzida.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
    if min(reduzida.size) < 2:
        raise ValueError("a imagem é pequena demais para estimar a inclinação")

    magnitude = magnitude_gradiente(np.asarray(reduzida))
    bordas = Image.fromarray(magnitude.astype(np.float32))

    pontuacoes = [
        variancia_projecao(bordas.rotate(angulo, resample = Image.Resampling.BILINEAR))
        for angulo in ANGULOS_TESTADOS
    ]
    return float(ANGULOS_TESTADOS[np.argmax(pontuacoes)])