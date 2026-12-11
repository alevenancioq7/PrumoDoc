import numpy as np
import pytest
from PIL import Image


def criar_foto(largura=220, altura=300, angulo=8):
    """Foto sintética: folha clara com linhas escuras sobre uma mesa escura."""
    folha = np.full((altura, largura), 235, dtype=np.uint8)
    folha[(np.arange(altura) % 18) < 5, 18:largura - 18] = 40
    mesa = Image.new("L", (largura + 140, altura + 180), 30)
    girada = Image.fromarray(folha).rotate(angulo, expand=True)
    mascara = Image.new("L", folha.shape[::-1], 255).rotate(angulo, expand=True)
    mesa.paste(girada, (70, 90), mascara)
    return mesa.convert("RGB")


@pytest.fixture
def foto():
    return criar_foto


@pytest.fixture
def arquivo_foto(tmp_path):
    caminho = tmp_path / "documento.jpg"
    criar_foto().save(caminho, quality=90)
    return caminho
