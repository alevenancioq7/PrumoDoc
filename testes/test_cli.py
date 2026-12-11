import json

import pytest
from PIL import Image

from prumodoc.cli import main


def test_uma_foto_grava_ao_lado(arquivo_foto, tmp_path):
    codigo = main([str(arquivo_foto)])

    saida = tmp_path / "documento_corrigido.jpg"
    assert codigo == 0
    assert saida.exists()
    with Image.open(saida) as imagem:
        assert imagem.width < 360
        assert imagem.height < 480


def test_saida_com_nome_escolhido(arquivo_foto, tmp_path):
    destino = tmp_path / "pronta.png"

    assert main([str(arquivo_foto), "-o", str(destino)]) == 0

    assert destino.exists()
    with Image.open(destino) as imagem:
        assert imagem.format == "PNG"


def test_lote_em_pasta(arquivo_foto, tmp_path):
    pasta = tmp_path / "fotos"
    pasta.mkdir()
    arquivo_foto.rename(pasta / "a.jpg")
    (pasta / "b.jpg").write_bytes((pasta / "a.jpg").read_bytes())

    codigo = main([str(pasta), "-d", str(tmp_path / "saida")])

    assert codigo == 0
    assert sorted(p.name for p in (tmp_path / "saida").iterdir()) == [
        "a_corrigido.jpg",
        "b_corrigido.jpg",
    ]


def test_json_traz_registro_e_resumo(arquivo_foto, capsys):
    assert main([str(arquivo_foto), "--json"]) == 0

    dados = json.loads(capsys.readouterr().out)
    assert dados["resumo"] == {"total": 1, "ok": 1, "falhas": 0, "ignorados": 0}
    registro = dados["resultados"][0]
    assert registro["status"] == "ok"
    assert registro["saida"].endswith("documento_corrigido.jpg")
    assert registro["largura"] > 0 and registro["altura"] > 0


def test_angulo_nao_grava_imagem(arquivo_foto, tmp_path, capsys):
    assert main([str(arquivo_foto), "--angulo", "--json"]) == 0

    dados = json.loads(capsys.readouterr().out)
    assert abs(dados["resultados"][0]["angulo_graus"]) == pytest.approx(8, abs=1.5)
    assert not (tmp_path / "documento_corrigido.jpg").exists()


def test_nao_sobrescreve_sem_pedir(arquivo_foto, tmp_path, capsys):
    main([str(arquivo_foto), "--silencioso"])
    antes = (tmp_path / "documento_corrigido.jpg").stat().st_mtime_ns

    assert main([str(arquivo_foto)]) == 0

    assert "pulado" in capsys.readouterr().out
    assert (tmp_path / "documento_corrigido.jpg").stat().st_mtime_ns == antes


def test_sobrescrever_regrava(arquivo_foto, tmp_path):
    main([str(arquivo_foto), "--silencioso"])
    caminho = tmp_path / "documento_corrigido.jpg"
    caminho.write_bytes(b"conteudo antigo")

    assert main([str(arquivo_foto), "--sobrescrever", "--silencioso"]) == 0

    assert caminho.read_bytes() != b"conteudo antigo"


def test_formatos_diferentes_no_mesmo_lote(arquivo_foto, tmp_path):
    outra = tmp_path / "outra.jpg"
    outra.write_bytes(arquivo_foto.read_bytes())

    assert main([str(arquivo_foto), str(outra), "-d", str(tmp_path / "saida")]) == 0

    nomes = sorted(p.name for p in (tmp_path / "saida").iterdir())
    assert nomes == ["documento_corrigido.jpg", "outra_corrigido.jpg"]


def test_nomes_iguais_nao_se_sobrescrevem(arquivo_foto, tmp_path):
    pastas = [tmp_path / "um", tmp_path / "dois"]
    for pasta in pastas:
        pasta.mkdir()
        (pasta / "foto.jpg").write_bytes(arquivo_foto.read_bytes())

    assert main([str(p) for p in pastas] + ["-d", str(tmp_path / "saida")]) == 0

    assert sorted(p.name for p in (tmp_path / "saida").iterdir()) == [
        "foto-2_corrigido.jpg",
        "foto_corrigido.jpg",
    ]


def test_formato_convertido(arquivo_foto, tmp_path):
    assert main([str(arquivo_foto), "--formato", "png", "--silencioso"]) == 0

    assert (tmp_path / "documento_corrigido.png").exists()


def test_sem_argumentos_explica_e_sai_com_2(capsys):
    codigo = main([])

    assert codigo == 2
    saida = capsys.readouterr()
    assert "prumodoc ui" in saida.err
    assert "usage:" in saida.err


def test_arquivo_inexistente_falha(capsys, tmp_path):
    codigo = main([str(tmp_path / "nao_existe.jpg")])

    assert codigo == 1
    assert "não encontrado" in capsys.readouterr().err


def test_extensao_nao_suportada_falha(tmp_path, capsys):
    arquivo = tmp_path / "nota.txt"
    arquivo.write_text("oi")

    assert main([str(arquivo)]) == 1
    assert "extensão não suportada" in capsys.readouterr().err


def test_imagem_corrompida_falha_sem_derrubar_o_lote(arquivo_foto, tmp_path):
    quebrada = tmp_path / "quebrada.jpg"
    quebrada.write_bytes(b"isto nao e uma imagem")
    outra = tmp_path / "boa.jpg"
    outra.write_bytes(arquivo_foto.read_bytes())

    codigo = main([str(quebrada), str(outra), "-d", str(tmp_path / "saida")])

    assert codigo == 1
    assert (tmp_path / "saida" / "boa_corrigido.jpg").exists()


def test_qualidade_fora_da_faixa_e_erro_de_uso(arquivo_foto):
    with pytest.raises(SystemExit) as erro:
        main([str(arquivo_foto), "-q", "0"])

    assert erro.value.code == 2


def test_saida_e_saida_dir_juntos_e_erro_de_uso(arquivo_foto, tmp_path):
    with pytest.raises(SystemExit) as erro:
        main([str(arquivo_foto), "-o", str(tmp_path / "a.jpg"), "-d", str(tmp_path)])

    assert erro.value.code == 2


def test_saida_com_extensao_desconhecida_e_erro_de_uso(arquivo_foto, tmp_path):
    with pytest.raises(SystemExit) as erro:
        main([str(arquivo_foto), "-o", str(tmp_path / "saida.gif")])

    assert erro.value.code == 2


def test_modulo_executa_como_programa():
    import os
    import subprocess
    import sys
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[1]
    ambiente = dict(os.environ, PYTHONPATH=str(raiz / "src"))
    resultado = subprocess.run(
        [sys.executable, "-m", "prumodoc", "--versao"],
        capture_output=True,
        text=True,
        env=ambiente,
    )

    assert resultado.returncode == 0, resultado.stderr
    assert "prumodoc" in resultado.stdout


def test_saida_simples_com_varias_fotos_e_erro_de_uso(arquivo_foto, tmp_path):
    outra = tmp_path / "outra.jpg"
    outra.write_bytes(arquivo_foto.read_bytes())

    with pytest.raises(SystemExit) as erro:
        main([str(arquivo_foto), str(outra), "-o", str(tmp_path / "unica.jpg")])

    assert erro.value.code == 2
