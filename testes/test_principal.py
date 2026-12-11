import json
import threading
import urllib.error
import urllib.request

import numpy as np
import pytest
from PIL import Image

from prumodoc import principal


@pytest.fixture
def servidor():
    principal.MEMORIA.clear()
    servidor = principal.HTTPServer(("127.0.0.1", 0), principal.Servidor)
    linha = threading.Thread(
        target=servidor.serve_forever,
        kwargs={"poll_interval": 0.02},
        daemon=True,
    )
    linha.start()
    try:
        yield f"http://127.0.0.1:{servidor.server_port}"
    finally:
        servidor.shutdown()
        servidor.server_close()
        principal.MEMORIA.clear()


def pedir(url, dados=None, cabecalhos=None):
    pedido = urllib.request.Request(url, data=dados, headers=cabecalhos or {})
    try:
        with urllib.request.urlopen(pedido, timeout=5) as resposta:
            return resposta.status, resposta.read()
    except urllib.error.HTTPError as erro:
        return erro.code, erro.read()


def test_pagina_inicial(servidor):
    codigo, corpo = pedir(servidor + "/")

    assert codigo == 200
    assert b"PrumoDoc" in corpo


def test_rota_get_desconhecida(servidor):
    assert pedir(servidor + "/qualquer")[0] == 404


def test_recortar_sem_imagem_explica(servidor):
    codigo, corpo = pedir(
        servidor + "/recortar?cantos=0,0,1,0,1,1,0,1",
        dados=b"",
        cabecalhos={"Content-Length": "0"},
    )

    assert codigo == 400
    assert "Envie uma imagem".encode() in corpo


def test_cantos_invalidos_sao_recusados(servidor):
    principal.MEMORIA["girada"] = Image.new("RGB", (100, 100), "white")
    casos = [
        "1,2",
        "a,b,c,d,e,f,g,h",
        "nan,0,1,0,1,1,0,1",
        "-0.5,0,1,0,1,1,0,1",
        "0.2,0.2,0.2,0.2,0.2,0.2,0.2,0.2",
    ]

    for cantos in casos:
        codigo, corpo = pedir(
            servidor + "/recortar?cantos=" + cantos,
            dados=b"",
            cabecalhos={"Content-Length": "0"},
        )
        assert codigo == 400, cantos
        assert corpo, cantos


def test_upload_grande_responde_413(servidor, monkeypatch):
    monkeypatch.setattr(principal, "TAMANHO_MAXIMO", 64)

    codigo, corpo = pedir(
        servidor + "/analisar",
        dados=b"x" * 128,
        cabecalhos={"Content-Length": "128"},
    )

    assert codigo == 413
    assert b"limite" in corpo


def test_rota_post_desconhecida(servidor):
    codigo, _ = pedir(
        servidor + "/outra",
        dados=b"",
        cabecalhos={"Content-Length": "0"},
    )

    assert codigo == 404


def test_imagem_sem_folha_explica(servidor, tmp_path):
    preta = tmp_path / "preta.png"
    Image.new("RGB", (240, 180), (0, 0, 0)).save(preta)

    codigo, corpo = pedir(
        servidor + "/analisar",
        dados=preta.read_bytes(),
        cabecalhos={"Content-Length": str(preta.stat().st_size)},
    )

    assert codigo == 400
    assert "folha".encode() in corpo


def test_analisar_devolve_cantos(servidor, tmp_path, foto):
    arquivo = tmp_path / "foto.jpg"
    foto().save(arquivo, quality=90)

    codigo, _ = pedir(
        servidor + "/analisar",
        dados=arquivo.read_bytes(),
        cabecalhos={"Content-Length": str(arquivo.stat().st_size)},
    )

    assert codigo == 200
    assert "girada" in principal.MEMORIA
