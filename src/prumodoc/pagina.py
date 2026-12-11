import cv2
import numpy as np
from PIL import Image
from .correcao import corrigir_inclinacao
from .inclinacao import estimar_angulo

LADO_ANALISE = 1000  
LIMITE_DO_NUCLEO = 0.75  
LIMITE_DE_PAPEL = 0.8  
FOLGA_MAXIMA = 0.25  
LIMITE_DOS_CANTOS = 0.6 
SEGURANCA = 3  

class DocumentoNaoEncontrado(RuntimeError):
    """Não foi possível localizar uma folha na imagem."""

# acha o miolo da folha
def localizar_nucleo(cinza: np.ndarray, validade: np.ndarray) -> tuple[int, int, int, int]:
    suave = cv2.GaussianBlur(cinza, (0, 0), 12).astype(np.float32) * validade 
    if suave.max() <= 0:
        raise DocumentoNaoEncontrado("a área útil da imagem está vazia")
    y, x = np.unravel_index(suave.argmax(), suave.shape)
    clara = (suave > LIMITE_DO_NUCLEO * suave[y, x]).astype(np.uint8)
    clara = cv2.morphologyEx(clara, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))  
    _, rotulos, estatisticas, _ = cv2.connectedComponentsWithStats(clara)
    esquerda, topo, comprimento, altura, _ = estatisticas[rotulos[y, x]] 
    if comprimento < 2 or altura < 2:
        raise DocumentoNaoEncontrado("não encontrei a folha na imagem")
    return esquerda, topo, esquerda + comprimento, topo + altura

def brilho_papel(faixa):
    return np.percentile(faixa, 80, axis=1) if faixa.size else np.array([])

def parada(perfil, limite):
    return max(0, int(np.append(perfil < limite, True).argmax()) - SEGURANCA)

def expandir_borda(cinza, caixa):
    x0, y0, x1, y1 = caixa
    limite = LIMITE_DE_PAPEL * np.median(cinza[y0:y1, x0:x1])  
    folga_x = int(FOLGA_MAXIMA * (x1 - x0))
    folga_y = int(FOLGA_MAXIMA * (y1 - y0))
    esquerda = parada(cinza[y0:y1, max(0, x0 - folga_x):x0][:, ::-1].mean(axis=0), limite)
    direita = parada(cinza[y0:y1, x1:x1 + folga_x].mean(axis=0), limite)
    topo = parada(brilho_papel(cinza[max(0, y0 - folga_y):y0, x0:x1][::-1]), limite)
    base = parada(brilho_papel(cinza[y1:y1 + folga_y, x0:x1]), limite)
    return x0 - esquerda, y0 - topo, x1 + direita, y1 + base

# acha os 4 cantos da folha dentro do recorte
def achar_cantos(recorte: Image.Image) -> np.ndarray:
    cinza = np.asarray(recorte.convert("L"))
    papel = np.median(cinza) 
    clara = (cv2.GaussianBlur(cinza, (0, 0), 3) > LIMITE_DOS_CANTOS * papel).astype(np.uint8)
    clara = cv2.morphologyEx(clara, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))  
    contornos, _ = cv2.findContours(clara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contornos:
        raise DocumentoNaoEncontrado("não encontrei os cantos da folha")
    pontos = cv2.convexHull(max(contornos, key=cv2.contourArea)).reshape(-1, 2).astype(np.float32)
    soma, diferenca = pontos.sum(axis=1), np.diff(pontos, axis=1).ravel()
    cantos = np.array([pontos[soma.argmin()], pontos[diferenca.argmin()], pontos[soma.argmax()], pontos[diferenca.argmax()]])
    return cantos.mean(axis=0) + (cantos - cantos.mean(axis=0)) * 0.99 

def desentortar(imagem: Image.Image, cantos: np.ndarray) -> Image.Image:
    esquerda_cima, direita_cima, direita_baixo, esquerda_baixo = cantos
    largura = int(max(np.linalg.norm(direita_cima - esquerda_cima), np.linalg.norm(direita_baixo - esquerda_baixo)))
    altura = int(max(np.linalg.norm(esquerda_baixo - esquerda_cima), np.linalg.norm(direita_baixo - direita_cima)))
    if largura < 2 or altura < 2:
        raise DocumentoNaoEncontrado("a folha encontrada é pequena demais")
    destino = np.array([[0, 0], [largura, 0], [largura, altura], [0, altura]], dtype=np.float32)
    matriz = cv2.getPerspectiveTransform(cantos.astype(np.float32), destino)
    return Image.fromarray(cv2.warpPerspective(np.asarray(imagem.convert("RGB")), matriz, (largura, altura)))

def localizar_folha(imagem: Image.Image) -> tuple[Image.Image, np.ndarray]:
    angulo = estimar_angulo(imagem)
    girada = imagem.convert("RGB").rotate(angulo, resample=Image.Resampling.BICUBIC, expand=True)
    validade = Image.new("L", imagem.size, 1).rotate(angulo, expand=True)  

    escala = min(1, LADO_ANALISE / max(girada.size))
    tamanho = (int(girada.width * escala), int(girada.height * escala))
    cinza = np.asarray(girada.convert("L").resize(tamanho))
    validade = cv2.erode(np.asarray(validade.resize(tamanho, Image.Resampling.NEAREST)), np.ones((9, 9), np.uint8))

    caixa = expandir_borda(cinza, localizar_nucleo(cinza, validade))
    esquerda, topo, direita, base = (int(valor / escala) for valor in caixa)
    cantos = achar_cantos(girada.crop((esquerda, topo, direita, base))) + np.array([esquerda, topo])
    return girada, cantos.astype(np.float32)

def recortar_cantos(girada: Image.Image, cantos: np.ndarray) -> Image.Image:
    folha = desentortar(girada, cantos)
    return corrigir_inclinacao(folha, estimar_angulo(folha))

def recortar_pagina(imagem: Image.Image) -> Image.Image:
    return recortar_cantos(*localizar_folha(imagem))