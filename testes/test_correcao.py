import numpy as np
import pytest
from PIL import Image

from prumodoc.correcao import corrigir_inclinacao


def criar_imagem(largura=120, altura=80):
    pagina = np.full((altura, largura), 255, dtype=np.uint8)
    pagina[(np.arange(altura) % 10) < 4, :] = 0
    pagina[:10, :] = 255  # margem branca: a borda sobrevive à rotação
    pagina[-10:, :] = 255
    return Image.fromarray(pagina)


def test_angulo_zero_nao_muda_nada():
    imagem = criar_imagem()
    corrigida = corrigir_inclinacao(imagem, 0.0)

    assert corrigida.size == imagem.size
    assert np.array_equal(np.asarray(corrigida), np.asarray(imagem))


def test_angulo_desprezivel_nao_custa_pixels():
    imagem = criar_imagem()
    corrigida = corrigir_inclinacao(imagem, 0.01)

    assert corrigida.size == imagem.size
    assert np.array_equal(np.asarray(corrigida), np.asarray(imagem))


def test_angulo_real_gira_e_recorta_bordas():
    imagem = criar_imagem(300, 200)
    corrigida = corrigir_inclinacao(imagem, 4)

    corte = int(np.ceil(max(imagem.size) / 2 * np.sin(np.radians(4)))) + 1
    assert corrigida.size == (imagem.width - 2 * corte, imagem.height - 2 * corte)


def test_angulo_positivo_e_negativo_sao_simetricos():
    imagem = criar_imagem(300, 200)
    positivo = corrigir_inclinacao(imagem, 5)
    negativo = corrigir_inclinacao(imagem, -5)

    assert positivo.size == negativo.size


def test_devolve_copia_para_nao_alterar_a_original():
    imagem = criar_imagem()
    corrigida = corrigir_inclinacao(imagem, 0.0)

    assert corrigida is not imagem
    corrigida.paste(0, (0, 0, 10, 10))
    assert np.asarray(imagem)[0, 0] == 255
