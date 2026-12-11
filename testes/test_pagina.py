import numpy as np
import pytest
from PIL import Image
from prumodoc.inclinacao import estimar_angulo
from prumodoc.pagina import (
    DocumentoNaoEncontrado,
    localizar_folha,
    recortar_cantos,
    recortar_pagina,
)

def criar_foto():
    folha = np.full((700, 500), 235, dtype=np.uint8)
    folha[(np.arange(700) % 24) < 6, 40:460] = 40
    mesa = Image.new("L", (900, 1100), 30)
    girada = Image.fromarray(folha).rotate(12, expand=True)
    mascara = Image.new("L", folha.shape[::-1], 255).rotate(12, expand=True)
    mesa.paste(girada, (120, 150), mascara)
    return mesa.convert("RGB")

def test_recorta_folha():
    resultado = recortar_pagina(criar_foto())
    cinza = np.asarray(resultado.convert("L"))
    borda = np.concatenate([cinza[:4].ravel(), cinza[-4:].ravel(), cinza[:, :4].ravel(), cinza[:, -4:].ravel()])
    assert borda.mean() > 150 
    assert resultado.width / resultado.height == pytest.approx(500 / 700, rel=0.1)  
    assert estimar_angulo(resultado) == pytest.approx(0, abs=1)

def test_recusa_imagem_sem_folha():
    with pytest.raises(DocumentoNaoEncontrado):
        recortar_pagina(Image.new("RGB", (320, 240), (0, 0, 0)))


def test_ajuste_dos_cantos():
    girada, cantos = localizar_folha(criar_foto())
    centro = cantos.mean(axis=0)
    menor = recortar_cantos(girada, centro + (cantos - centro) * 0.8) 
    assert menor.width < recortar_cantos(girada, cantos).width