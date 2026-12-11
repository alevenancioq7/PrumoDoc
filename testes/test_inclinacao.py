import numpy as np
import pytest
from PIL import Image
from prumodoc.correcao import corrigir_inclinacao
from prumodoc.inclinacao import estimar_angulo

def criar_documento():
    pagina = np.full((400, 600), 255, dtype=np.uint8)
    linhas = (np.arange(400) % 30) < 6
    pagina[linhas, 50:550] = 0
    return Image.fromarray(pagina)

@pytest.mark.parametrize("inclinacao", [-10, -3, 5, 12])
def test_estima_angulo(inclinacao):
    inclinada = criar_documento().rotate(inclinacao, fillcolor="white")
    assert estimar_angulo(inclinada) == pytest.approx(-inclinacao, abs=1)

def test_documento_reto():
    assert estimar_angulo(criar_documento()) == pytest.approx(0, abs=0.5)

def test_correcao_documento_alinhado():
    inclinada = criar_documento().rotate(8, fillcolor="white")
    corrigida = corrigir_inclinacao(inclinada, estimar_angulo(inclinada))
    assert estimar_angulo(corrigida) == pytest.approx(0, abs=1)