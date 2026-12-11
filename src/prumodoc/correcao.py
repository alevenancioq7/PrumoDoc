# correção da inclinação por rotação
import numpy as np
from PIL import Image, ImageOps

# abaixo disso a rotação só custaria pixels: 0,05° equivale a 1 px em 1000 px
TOLERANCIA_ANGULO = 0.05

# gira a imagem pelo ângulo estimado, mantendo a página inteira.
def corrigir_inclinacao(imagem: Image.Image, angulo: float) -> Image.Image:
    if abs(angulo) < TOLERANCIA_ANGULO:
        return imagem.copy()  # já está reta: girar e recortar só perderia bordas
    girada = imagem.rotate(angulo, resample = Image.Resampling.BICUBIC, fillcolor = "white")
    corte = int(np.ceil(max(imagem.size) / 2 * np.sin(np.radians(abs(angulo))))) + 1
    return ImageOps.crop(girada, corte)
