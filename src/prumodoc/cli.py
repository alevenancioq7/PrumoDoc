"""Interface de linha de comando do PrumoDoc.

Exemplos:
    prumodoc foto.jpg                     grava foto_corrigido.jpg ao lado
    prumodoc fotos/ --saida-dir saida/    corrige todas as fotos da pasta
    prumodoc foto.jpg --angulo --json     apenas mede a inclinação
    prumodoc ui                           abre a interface no navegador
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import cv2
from PIL import Image, ImageOps, UnidentifiedImageError

from . import __version__
from .inclinacao import estimar_angulo
from .pagina import DocumentoNaoEncontrado, recortar_pagina

EXTENSOES = frozenset(
    {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
)
SUFIXO_SAIDA = "_corrigido"

# formato escolhido -> extensão usada no nome do arquivo
EXTENSAO_POR_FORMATO = {
    "jpeg": ".jpg",
    "png": ".png",
    "webp": ".webp",
    "bmp": ".bmp",
    "tiff": ".tif",
}

# extensão encontrada -> formato aceito pelo Pillow
FORMATO_POR_EXTENSAO = {
    ".jpg": "jpeg",
    ".jpeg": "jpeg",
    ".png": "png",
    ".webp": "webp",
    ".bmp": "bmp",
    ".tif": "tiff",
    ".tiff": "tiff",
}


def _qualidade(texto: str) -> int:
    valor = int(texto)
    if not 1 <= valor <= 100:
        raise argparse.ArgumentTypeError(
            f"a qualidade deve ficar entre 1 e 100 (recebi {valor})"
        )
    return valor


def _criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="prumodoc",
        description="Endireita e recorta fotos de documentos digitalizados.",
        epilog=(
            "use 'prumodoc ui' para abrir a interface no navegador e ajustar "
            "os cantos manualmente"
        ),
    )
    parser.add_argument(
        "arquivos",
        nargs="*",
        metavar="ARQUIVO",
        help="fotos ou pastas a corrigir",
    )
    parser.add_argument(
        "-o",
        "--saida",
        metavar="CAMINHO",
        help="arquivo (uma foto) ou pasta (várias fotos) de saída",
    )
    parser.add_argument(
        "-d",
        "--saida-dir",
        metavar="PASTA",
        help="pasta onde gravar os resultados, mantendo os nomes",
    )
    parser.add_argument(
        "-f",
        "--formato",
        choices=sorted(EXTENSAO_POR_FORMATO),
        help="formato do arquivo gravado (padrão: o mesmo da entrada)",
    )
    parser.add_argument(
        "-q",
        "--qualidade",
        type=_qualidade,
        default=95,
        help="qualidade para JPEG/WebP, de 1 a 100 (padrão: 95)",
    )
    parser.add_argument(
        "-r",
        "--recursivo",
        action="store_true",
        help="procurar fotos também nas subpastas",
    )
    parser.add_argument(
        "--sobrescrever",
        action="store_true",
        help="sobrescrever arquivos que já existem",
    )
    parser.add_argument(
        "--angulo",
        action="store_true",
        help="apenas medir a inclinação, sem gravar imagem",
    )
    parser.add_argument(
        "--json",
        dest="como_json",
        action="store_true",
        help="imprimir o resultado em JSON",
    )
    parser.add_argument(
        "--silencioso",
        action="store_true",
        help="não imprimir uma linha por arquivo",
    )
    parser.add_argument(
        "--versao", action="version", version=f"prumodoc {__version__}"
    )
    return parser


def _coletar(caminhos: list[str], recursivo: bool) -> tuple[list[Path], list[dict]]:
    """Expande pastas em arquivos de imagem e separa o que não existe."""
    arquivos: list[Path] = []
    problemas: list[dict] = []
    for nome in caminhos:
        caminho = Path(nome).expanduser()
        if caminho.is_dir():
            padrao = "**/*" if recursivo else "*"
            encontrados = sorted(
                p
                for p in caminho.glob(padrao)
                if p.is_file() and p.suffix.lower() in EXTENSOES
            )
            if not encontrados:
                problemas.append(
                    {
                        "entrada": str(caminho),
                        "saida": None,
                        "status": "falha",
                        "erro": "nenhuma imagem encontrada na pasta",
                    }
                )
            arquivos.extend(encontrados)
        elif not caminho.exists():
            problemas.append(
                {
                    "entrada": str(caminho),
                    "saida": None,
                    "status": "falha",
                    "erro": "arquivo não encontrado",
                }
            )
        elif caminho.suffix.lower() not in EXTENSOES:
            problemas.append(
                {
                    "entrada": str(caminho),
                    "saida": None,
                    "status": "falha",
                    "erro": (
                        f"extensão não suportada: {caminho.suffix or '(sem extensão)'}; "
                        f"aceito: {', '.join(sorted(EXTENSOES))}"
                    ),
                }
            )
        else:
            arquivos.append(caminho)
    return arquivos, problemas


def _formato_de(arquivo: Path, pedido: str | None, destino: Path | None = None) -> str:
    if pedido:
        return pedido
    if destino is not None and destino.suffix.lower() in FORMATO_POR_EXTENSAO:
        return FORMATO_POR_EXTENSAO[destino.suffix.lower()]
    return FORMATO_POR_EXTENSAO[arquivo.suffix.lower()]


def _preparar_para_salvar(imagem: Image.Image, formato: str) -> Image.Image:
    if imagem.mode == "P" or imagem.mode == "CMYK":
        imagem = imagem.convert("RGB")
    if formato in {"jpeg", "bmp"} and imagem.mode in {"RGBA", "LA"}:
        fundo = Image.new("RGB", imagem.size, "white")
        fundo.paste(imagem, mask=imagem.getchannel("A"))
        return fundo
    return imagem


def _salvar(imagem: Image.Image, destino: Path, formato: str, qualidade: int) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    opcoes: dict = {}
    if formato in {"jpeg", "webp"}:
        opcoes["quality"] = qualidade
    _preparar_para_salvar(imagem, formato).save(
        destino, format="JPEG" if formato == "jpeg" else formato.upper(), **opcoes
    )


def _nome_livre(pasta: Path, base: str, sufixo: str, extensao: str, usados: set[Path]) -> Path:
    """Evita que duas entradas com o mesmo nome gravem no mesmo arquivo."""
    candidato = pasta / f"{base}{sufixo}{extensao}"
    contador = 2
    while candidato in usados:
        candidato = pasta / f"{base}-{contador}{sufixo}{extensao}"
        contador += 1
    usados.add(candidato)
    return candidato


def _destino(
    arquivo: Path,
    formato: str,
    quantidade: int,
    args: argparse.Namespace,
    usados: set[Path],
) -> Path:
    extensao = EXTENSAO_POR_FORMATO[formato]
    if args.saida and quantidade == 1 and not Path(args.saida).is_dir():
        alvo = Path(args.saida).expanduser()
        if not alvo.suffix:
            alvo = alvo.with_name(alvo.name + extensao)
        return alvo
    if args.saida:
        pasta = Path(args.saida).expanduser()
    elif args.saida_dir:
        pasta = Path(args.saida_dir).expanduser()
    else:
        pasta = arquivo.parent
    return _nome_livre(pasta, arquivo.stem, SUFIXO_SAIDA, extensao, usados)


def _processar(
    arquivo: Path, args: argparse.Namespace, formato: str, destino: Path | None
) -> dict:
    registro = {
        "entrada": str(arquivo),
        "saida": str(destino) if destino else None,
        "status": "ok",
        "angulo_graus": None,
        "largura": None,
        "altura": None,
        "erro": None,
    }
    try:
        with Image.open(arquivo) as aberta:
            imagem = ImageOps.exif_transpose(aberta)
            imagem.load()
            if args.angulo:
                angulo = estimar_angulo(imagem)
                registro["angulo_graus"] = round(float(angulo), 3)
                registro["largura"], registro["altura"] = imagem.size
                return registro
            corrigida = recortar_pagina(imagem)
            registro["largura"], registro["altura"] = corrigida.size
            assert destino is not None
            _salvar(corrigida, destino, formato, args.qualidade)
    except DocumentoNaoEncontrado as erro:
        registro["status"] = "falha"
        registro["erro"] = f"não encontrei a folha na imagem ({erro})"
    except (UnidentifiedImageError, OSError, ValueError, MemoryError, cv2.error) as erro:
        registro["status"] = "falha"
        registro["erro"] = f"{type(erro).__name__}: {erro}"
    return registro


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    # "ui" abre a interface; qualquer outra coisa é tratada como arquivo
    if argv and argv[0] == "ui":
        if len(argv) > 1:
            print("erro: 'ui' não aceita argumentos", file=sys.stderr)
            return 2
        from .principal import main as abrir_interface

        abrir_interface()
        return 0

    parser = _criar_parser()
    args = parser.parse_args(argv)

    if args.saida and args.saida_dir:
        parser.error("use --saida ou --saida-dir, não os dois")
    if not args.arquivos:
        parser.print_usage(sys.stderr)
        print(
            "erro: informe ao menos um arquivo ou pasta (ou use 'prumodoc ui')",
            file=sys.stderr,
        )
        return 2

    arquivos, registros = _coletar(args.arquivos, args.recursivo)
    if args.saida and len(arquivos) > 1 and not Path(args.saida).is_dir():
        parser.error("--saida precisa ser uma pasta quando há mais de uma entrada")
    if args.saida and len(arquivos) == 1 and not Path(args.saida).is_dir():
        sufixo = Path(args.saida).suffix.lower()
        if sufixo and sufixo not in FORMATO_POR_EXTENSAO:
            parser.error(
                f"extensão de saída não suportada: {sufixo}; "
                f"use uma de {', '.join(sorted(FORMATO_POR_EXTENSAO))}"
            )

    usados: set[Path] = set()
    for arquivo in arquivos:
        formato = _formato_de(arquivo, args.formato)
        destino = None
        if not args.angulo:
            destino = _destino(arquivo, formato, len(arquivos), args, usados)
            formato = _formato_de(arquivo, args.formato, destino)
            if destino.exists() and not args.sobrescrever:
                registros.append(
                    {
                        "entrada": str(arquivo),
                        "saida": str(destino),
                        "status": "ignorado",
                        "angulo_graus": None,
                        "largura": None,
                        "altura": None,
                        "erro": "arquivo já existe; use --sobrescrever",
                    }
                )
                continue
        registros.append(_processar(arquivo, args, formato, destino))

    falhas = sum(1 for r in registros if r["status"] == "falha")
    ignorados = sum(1 for r in registros if r["status"] == "ignorado")

    if args.como_json:
        print(
            json.dumps(
                {
                    "resultados": registros,
                    "resumo": {
                        "total": len(registros),
                        "ok": len(registros) - falhas - ignorados,
                        "falhas": falhas,
                        "ignorados": ignorados,
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    elif not args.silencioso:
        for registro in registros:
            if registro["status"] == "falha":
                print(
                    f"falhou: {registro['entrada']}: {registro['erro']}",
                    file=sys.stderr,
                )
            elif registro["status"] == "ignorado":
                print(f"pulado: {registro['saida']} (já existe)")
            elif args.angulo:
                print(
                    f"{registro['entrada']}: {registro['angulo_graus']:+.2f}° "
                    f"({registro['largura']}x{registro['altura']})"
                )
            else:
                print(
                    f"{registro['entrada']} → {registro['saida']} "
                    f"({registro['largura']}x{registro['altura']})"
                )

    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
