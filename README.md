# PrumoDoc

Endireita e recorta fotos de documentos. Você fotografa uma conta, uma nota ou
uma página de caderno; o PrumoDoc encontra a folha, mede a inclinação e devolve
a página reta, sem a mesa em volta — pronta para arquivar, imprimir ou passar
por OCR.

Funciona pela linha de comando (uma foto ou uma pasta inteira) e por uma
interface local no navegador, onde os quatro cantos podem ser ajustados à mão.

## Como funciona

1. **Inclinação** (`inclinacao.py`): calcula o gradiente da imagem, projeta as
   bordas em cada linha e procura o ângulo (de −15° a +15°, em passos de 0,25°)
   que deixa essa projeção mais concentrada — quando o texto está na horizontal,
   as linhas escuras caem sempre nas mesmas linhas de pixels.
2. **Folha** (`pagina.py`): gira a foto pelo ângulo estimado, acha o miolo claro
   da página, cresce a região até a borda do papel, pega o contorno convexo e
   escolhe os quatro cantos (menor/maior soma e diferença de coordenadas).
3. **Recorte** (`pagina.py` + `correcao.py`): aplica a transformação de
   perspectiva para o quadrilátero virar um retângulo e mede a inclinação outra
   vez, agora no resultado, para o ajuste fino.

## Instalação

Requer Python 3.9 ou mais novo.

```bash
python -m pip install -e .
```

Ou apenas as dependências, para rodar a partir do código-fonte:

```bash
python -m pip install -r requirements.txt
```

O OpenCV é instalado na versão `headless`: o programa abre o navegador, não
janelas do OpenCV, então não precisa das bibliotecas gráficas do sistema.

## Linha de comando

```bash
# uma foto: grava documento_corrigido.jpg ao lado da original
prumodoc documento.jpg

# escolhendo o arquivo de saída
prumodoc documento.jpg -o pronta.png

# uma pasta inteira, com os resultados em outra pasta
prumodoc fotos/ -d corrigidas/

# incluindo subpastas
prumodoc fotos/ -d corrigidas/ --recursivo

# apenas medir a inclinação, sem gravar nada
prumodoc documento.jpg --angulo
# documento.jpg: -3.25° (3024x4032)

# resultado em JSON, para scripts
prumodoc fotos/ -d corrigidas/ --json
```

Opções principais:

- `-o, --saida CAMINHO`: arquivo de saída (uma foto) ou pasta (várias fotos).
- `-d, --saida-dir PASTA`: pasta dos resultados; os nomes ganham o sufixo
  `_corrigido`.
- `-f, --formato {jpeg,png,webp,bmp,tiff}`: formato de saída. O padrão é manter
  o formato da entrada.
- `-q, --qualidade 1..100`: qualidade para JPEG e WebP (padrão 95).
- `-r, --recursivo`: inclui subpastas ao receber uma pasta.
- `--sobrescrever`: regrava arquivos que já existem; sem isso, eles são pulados.
- `--angulo`: só mede a inclinação.
- `--json`: imprime um registro por arquivo e um resumo.
- `--silencioso`: não imprime uma linha por arquivo.

Códigos de saída: `0` tudo certo, `1` alguma foto falhou, `2` uso incorreto.
Quando duas fotos de pastas diferentes têm o mesmo nome, a segunda vira
`foto-2_corrigido.jpg` em vez de sobrescrever a primeira.

## Interface no navegador

```bash
prumodoc ui
```

Abre `http://127.0.0.1:<porta livre>` no navegador. Envie a foto, confira o
recorte automático e arraste os quatro círculos azuis se algum canto ficou fora
do lugar; a imagem final é baixada em PNG. O servidor escuta apenas em
`127.0.0.1` e recusa uploads acima de 25 MB.

## Como biblioteca

```python
from PIL import Image, ImageOps

from prumodoc import DocumentoNaoEncontrado, recortar_pagina

with Image.open("foto.jpg") as aberta:
    foto = ImageOps.exif_transpose(aberta)  # respeita a orientação do celular

try:
    folha = recortar_pagina(foto)
except DocumentoNaoEncontrado as erro:
    print("não achei a folha:", erro)
else:
    folha.save("pronta.png")
```

`recortar_pagina` recebe uma imagem do Pillow e devolve outra, reta e recortada.
Para medir sem recortar, use `prumodoc.inclinacao.estimar_angulo`.

## Limitações

- Uma folha por foto; várias folhas na mesma imagem não são separadas.
- A busca de inclinação cobre ±15°. Fotos muito tortas precisam ser giradas
  antes de entrar.
- A folha precisa contrastar com o fundo e ocupar uma parte razoável da foto.
- Páginas em branco não têm linhas para medir: a inclinação sai 0° e o recorte
  fica por conta dos cantos.
- Não corrige a curvatura de páginas de livro encadernado.

## Testes

```bash
python -m pytest
```

A suíte cobre inclinação (inclusive ângulo zero), localização e recorte da
folha, recusa de imagens sem folha, validação dos cantos e limites do servidor
local, e o fluxo do CLI (lote, JSON, `--angulo`, sobrescrita, colisão de nomes
e erros de uso).

## Estrutura

```
src/prumodoc/
├── cli.py          linha de comando
├── principal.py    servidor local da interface no navegador
├── pagina.py       localização da folha e recorte em perspectiva
├── inclinacao.py   estimativa do ângulo
├── correcao.py     rotação final e corte das bordas
└── gradiente.py    magnitude do gradiente da imagem
```

## Licença

MIT — veja [LICENSE](LICENSE).
