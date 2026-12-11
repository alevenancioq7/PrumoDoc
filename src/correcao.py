# correção da inclinação por rotação
import numpy as np
from PIL import Image, ImageOps

# gira a imagem pelo ângulo estimado, mantendo a página inteira.
def corrigir_inclinacao (imagem, angulo):
    girada = imagem.rotate(angulo, resample = Image.Resampling.BICUBIC, fillcolor = "white")
    corte = int(np.ceil(max(imagem.size) / 2 * np.sin(np.radians(abs(angulo))))) + 1
    return ImageOps.crop(girada, corte)