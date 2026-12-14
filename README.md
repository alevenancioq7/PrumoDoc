# 📑 PrumoDoc: Identificação e Correção Automática de Folhas Digitalizadas (Deskew)

## 🏫 Informações Institucionais
* **Instituição:** Universidade Federal de Rondônia (UNIR)
* **Curso:** Ciência da Computação
* **Disciplina:** Cálculo III (DIN00024)
* **Professor(a):** Prof. Esp. Rodrigo Duarte de Oliveira Tolêdo

### 👥 Integrantes do Grupo
* Alessandra Venancio Queiroz - RA: 20241004507
* Sabrina Souza Barros - RA: 20241004525
---
## 🔍 Visão Geral do Projeto

Documentos fotografados com o celular ou digitalizados costumam ficar **inclinados** em relação ao eixo horizontal (*skew*). Isso atrapalha a leitura, o arquivamento e os sistemas de reconhecimento de texto (OCR).

O **PrumoDoc** recebe a foto de uma folha, solta ou de um livro, e devolve **só a folha, reta e recortada, sem fundo**. O programa:

1. mede a inclinação do texto e gira a foto;
2. identifica a folha e seus 4 cantos;
3. corrige a perspectiva e recorta;
4. permite **ajustar os 4 cantos manualmente** em um site simples, caso o recorte automático corte algo a mais ou deixe sobrar algo.

---

## 📐 Conceitos de Cálculo Aplicados

**1. Imagem como função de duas variáveis.** Uma foto em tons de cinza é uma função $f(x, y)$ que associa a cada ponto da imagem uma intensidade de 0 (preto) a 255 (branco).

**2. Derivadas parciais.** A taxa de variação da intensidade em cada direção indica onde há mudança brusca, como nas bordas das letras. No código, elas são aproximadas por diferenças finitas:

$$\frac{\partial f}{\partial x} \approx \frac{f(x+1,\,y) - f(x-1,\,y)}{2} \qquad \frac{\partial f}{\partial y} \approx \frac{f(x,\,y+1) - f(x,\,y-1)}{2}$$

**3. Gradiente.** O vetor $\nabla f = \left(\frac{\partial f}{\partial x}, \frac{\partial f}{\partial y}\right)$ aponta para a direção de maior variação. Seu módulo $|\nabla f| = \sqrt{\left(\frac{\partial f}{\partial x}\right)^2 + \left(\frac{\partial f}{\partial y}\right)^2}$ é grande nas bordas e próximo de zero no papel liso, o que realça o texto.

**4. Rotação.** Girar a imagem por um ângulo $\theta$ é aplicar a matriz de seno e cosseno a cada ponto $(x, y)$:

$$R(\theta) = \begin{pmatrix} \cos\theta & -\sin\theta \\ \sin\theta & \cos\theta \end{pmatrix}$$

**5. Função objetivo e maximização.** Para cada ângulo $\theta$ testado, soma-se o gradiente de cada linha da imagem girada (a *projeção horizontal* $P_\theta(y)$) e calcula-se a variância dessa projeção:

$$J(\theta) = \mathrm{Var}\big(P_\theta\big) \qquad \theta^{*} = \arg\max_{\theta \in [-15^\circ,\, 15^\circ]} J(\theta)$$

Quando o texto está alinhado, as linhas de texto e os espaços entre elas ficam bem definidos (picos e vales), e a variância é máxima. O ângulo $\theta^{*}$ é o de correção. A busca é feita em passos de $0{,}25^\circ$.

**6. Transformação projetiva.** Com os 4 cantos da folha, uma transformação projetiva leva o quadrilátero (em perspectiva) a um retângulo.

---

## 🛠️ Tecnologias e Dependências

O projeto foi desenvolvido utilizando as seguintes ferramentas:

* **Linguagem Principal:** Python 3.10+ (testado com 3.12 e 3.13)
* **Processamento Vetorial:** NumPy
* **Imagens (abrir, girar e salvar):** Pillow 9.1+
* **Identificação da folha e perspectiva:** OpenCV (`opencv-python`)
* **Interface:** servidor local com `http.server` (biblioteca padrão do Python) e uma página HTML com JavaScript
* **Testes:** pytest

---

## 📂 Estrutura do Repositório

```text
PrumoDoc/
├── src/                      # Código-fonte do projeto
│   ├── __init__.py
│   ├── correcao.py           # Rotação e ajuste fino do ângulo
│   ├── gradiente.py          # Derivadas parciais e módulo do gradiente         
│   ├── inclinacao.py         # Medida do ângulo (função objetivo J)           
│   ├── pagina.py             # Identifica a folha, acha os cantos e corrige a perspectiva             
│   ├── principal.py          # Ponto de entrada: abre o site no navegador         
│   └── site.html             # Página para enviar a foto e ajustar o recorte
├── testes/                   # Testes automáticos
│   ├── imagens_teste/        # Fotos usadas nos testes
│   ├── test_inclinacao.py
│   └── test_pagina.py
├── requirements.txt          # Dependências do Python
├── LICENSE
└── README.md                 # Documentação principal
```

---

## 🚀 Como Executar o Projeto

Siga os passos abaixo para rodar a aplicação na sua máquina local:

### 1. Clonar o Repositório
```bash
git clone https://github.com/alevenancioq7/PrumoDoc.git
cd PrumoDoc
```

### 2. Instalar as Dependências
Recomenda-se o uso de um ambiente virtual (venv):
```bash
python -m venv venv
venv\Scripts\activate        # No Linux ou macOS use: source venv/bin/activate
pip install -r requirements.txt
```

### 3. Rodar a Aplicação
```bash
python -m src.principal
```
O navegador abre sozinho com a página do PrumoDoc. Para encerrar, volte ao terminal e aperte `Ctrl+C`.

### 4. Usar o Site
1. Clique em **Clique aqui para escolher a foto** e selecione a imagem.
2. Aparecem três quadros: **Antes**, **Ajuste o recorte** e **Depois**. O *Depois* já mostra o recorte automático.
3. Se o programa cortou algo que não devia, ou deixou sobrar algo, arraste os 4 círculos azuis até as pontas da folha e clique em **Aplicar ajuste**. O botão **Voltar ao recorte automático** desfaz o ajuste.
4. Clique em **Baixar a imagem** para salvar a folha pronta.

### 5. Rodar os Testes (opcional)
```bash
python -m pytest
```

---

## 📈 Exemplos de Uso e Resultados

### Cenário de Teste Padrão
* **Entrada:** foto de uma página de livro aberto, inclinada, com parte da outra página aparecendo.
* **Processo:** o programa mediu a inclinação do texto, girou a foto, identificou a página principal e corrigiu a perspectiva.
* **Resultado:** o texto ficou na horizontal, e a imagem final traz só a página principal.

| Comparativo | Antes | Depois |
|---|---|---|
| 1 | ![Antes 1](testes/imagens_teste/imagem01-antes.jpeg) | ![Depois 1](testes/imagens_teste/imagem01-depois.png) |
| 2 | ![Antes 2](testes/imagens_teste/imagem02-antes.jpeg) | ![Depois 2](testes/imagens_teste/imagem02-depois.png) |

### Testes Automáticos
Os testes criam documentos sintéticos com inclinação conhecida e conferem se o ângulo estimado corrige essa inclinação, com tolerância de 1°:

| Inclinação aplicada | Correção esperada |
|---------------------|-------------------|
| −10° | +10° |
| −3° | +3° |
| +5° | −5° |
| +12° | −12° |

---

## 💡 Conclusão e Aprendizados

O desenvolvimento deste projeto permitiu relacionar conceitos de Cálculo (derivadas parciais, gradiente, rotação e maximização de uma função objetivo) a um problema real da Ciência da Computação. Funções contínuas precisaram ser aproximadas por métodos discretos: as derivadas viraram diferenças finitas, e a maximização virou uma busca por ângulos em passos de 0,25°.

**Limitações encontradas:**
* O método identifica a folha pelo brilho, então o papel precisa ser mais claro que o fundo. Folha branca sobre mesa branca não funciona bem.
* A inclinação é corrigida apenas entre −15° e +15°.
* Páginas de livro muito curvas podem deixar uma faixa fina nas bordas.
* Imagens com pouco ou nenhum texto podem ser giradas sem necessidade.

Por isso o site oferece o **ajuste manual dos 4 cantos**: quando o recorte automático erra, a pessoa corrige em segundos.