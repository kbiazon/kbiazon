"""
Cobrinha neon em pixels (loop infinito)  ->  gera snake.gif

O que acontece no GIF:
  - a cobrinha joga sozinha (piloto automático) e come vários pedaços de comida
  - quando come, uma "bolinha de luz" percorre o corpo dela (digestão)
  - no final ela volta EXATAMENTE para a posição do começo, então o GIF
    emenda sem corte e parece que nunca acaba (loop infinito)

Visual:
  - fundo preto com pontinhos que piscam em ondas, nas cores do degradê da cobra
  - cobra afunilada (quadradinhos arredondados que diminuem até a cauda)
  - degradê da cabeça (azul ciano) até a cauda (roxo profundo)
  - miolo em cores suaves e borda neon mais brilhante, com brilho em volta
  - comida no roxo índigo

Rodar:  py snake.py
"""

import math
import random
from collections import deque
from pathlib import Path


from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

# ==============================================================
# CONFIGURAÇÕES (mude aqui se quiser ajustar)
# ==============================================================
COLUNAS, LINHAS, CELULA = 40, 17, 20          # tabuleiro 40x17 de blocos de 20px
LARGURA, ALTURA = COLUNAS * CELULA, LINHAS * CELULA   # 800 x 340
SS = 2                                         # suavização (desenha 2x maior e reduz)
FPS = 25                                       # GIF aceita atrasos de 40ms = 25 fps
QUADROS_POR_PASSO = 3                          # velocidade da cobra (menor = mais rápida)
COMPRIMENTO = 10                               # tamanho da cobra (fixo, para o loop fechar)
N_COMIDAS = 5                                  # comidas por volta
PASSOS_MIN, PASSOS_MAX = 100, 125              # duração da volta (~12 a 16 segundos)
SEMENTE = 3                                    # muda o trajeto da cobra

# degradê da cabeça (t=0) até a cauda (t=1)
PALETA = [
    (0x00, 0xB4, 0xFF),   # azul ciano
    (0x2B, 0x2D, 0x83),   # azul royal / índigo
    (0x6A, 0x1B, 0x9A),   # violeta / roxo claro
    (0x4B, 0x00, 0x82),   # roxo escuro
    (0x2E, 0x00, 0x4F),   # roxo profundo
]
COR_COMIDA = (0x60, 0x00, 0xDC)   # roxo índigo
TAM_CABECA, TAM_CAUDA = 18.0, 10.0 # tamanho (px) do bloco na cabeça e na cauda

# fundo pontilhado
CICLOS_ONDA = 3                   # ondas completas por volta (inteiro = loop perfeito)
AMP_ONDA = 0.22                   # força do piscar (bem suave)

# brilho neon
BRILHO_PERTO = (3.0, 0.9)         # (raio do desfoque, intensidade) halo pequeno
BRILHO_LONGE = (9.0, 1.5)         # (raio do desfoque, intensidade) halo grande

DIRECOES = [(1, 0), (0, 1), (-1, 0), (0, -1)]

# posição inicial da cobra: reta na linha 8, cabeça na frente (virada para a direita)
LINHA_INICIAL = 8
INICIAL = [(13 - i, LINHA_INICIAL) for i in range(COMPRIMENTO)]   # cabeça primeiro
ENTRADA = (INICIAL[-1][0] - 1, LINHA_INICIAL)                      # célula antes da cauda


# ==============================================================
# CORES
# ==============================================================
def misturar(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def escalar(cor, k):
    return tuple(max(0, min(255, int(v * k))) for v in cor)


def cor_paleta(t):
    """t = 0 (cabeça) ... 1 (cauda)."""
    t = max(0.0, min(1.0, t))
    pos = t * (len(PALETA) - 1)
    i = min(int(pos), len(PALETA) - 2)
    return misturar(PALETA[i], PALETA[i + 1], pos - i)


def cor_viva(base):
    """Mesma cor, com o brilho no máximo."""
    m = max(base) or 1
    return tuple(min(255, round(v * 255 / m)) for v in base)


def cor_borda(base):
    """Borda neon: cor viva com um toque mais claro."""
    return misturar(cor_viva(base), (255, 255, 255), 0.22)


def suave(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


# ==============================================================
# PILOTO AUTOMÁTICO DA COBRA
# ==============================================================
def dentro(c):
    return 0 <= c[0] < COLUNAS and 0 <= c[1] < LINHAS


def ordenar_direcoes(preferida):
    if preferida in DIRECOES:
        return [preferida] + [d for d in DIRECOES if d != preferida]
    return list(DIRECOES)


def bfs(inicio, alvo, bloqueados, preferida):
    """Caminho mais curto (lista de células, sem o início) ou None."""
    ordem = ordenar_direcoes(preferida)
    fila = deque([inicio])
    pai = {inicio: None}
    while fila:
        atual = fila.popleft()
        if atual == alvo:
            break
        for dx, dy in ordem:
            v = (atual[0] + dx, atual[1] + dy)
            if v in pai or not dentro(v) or v in bloqueados:
                continue
            pai[v] = atual
            fila.append(v)
    if alvo not in pai:
        return None
    caminho = []
    c = alvo
    while c != inicio:
        caminho.append(c)
        c = pai[c]
    return caminho[::-1]


def seguro(corpo, destino):
    """Depois de mover, a cabeça ainda consegue chegar até a própria cauda?"""
    novo = [destino] + corpo[:-1]
    return bfs(novo[0], novo[-1], set(novo[1:-1]), None) is not None


def escolher(corpo, comida, direcao):
    cab = corpo[0]
    livres = set(corpo[:-1])
    candidatos = []
    caminho = bfs(cab, comida, livres, direcao)
    if caminho:
        candidatos.append(caminho[0])
    vizinhos = [(cab[0] + dx, cab[1] + dy) for dx, dy in ordenar_direcoes(direcao)]
    vizinhos.sort(key=lambda c: abs(c[0] - comida[0]) + abs(c[1] - comida[1]))
    candidatos += [c for c in vizinhos if c not in candidatos]
    validos = [c for c in candidatos if dentro(c) and c not in livres]
    for c in validos:
        if seguro(corpo, c):
            return c
    return validos[0] if validos else None


def sortear_comida(corpo, rnd, proibidas, minimo=8, maximo=20):
    cab = corpo[0]
    ocupadas = set(corpo) | proibidas
    todas = [(c, r) for c in range(1, COLUNAS - 1) for r in range(1, LINHAS - 1)
             if (c, r) not in ocupadas]
    boas = [p for p in todas if minimo <= abs(p[0] - cab[0]) + abs(p[1] - cab[1]) <= maximo]
    return rnd.choice(boas or todas)


def tentar_volta(semente):
    """Simula uma volta completa. Devolve (passos, comidas, comeu_em) ou None."""
    rnd = random.Random(semente)
    corpo = list(INICIAL)
    direcao = (1, 0)
    corredor = {(x, LINHA_INICIAL) for x in range(ENTRADA[0] - 1, INICIAL[0][0] + 2)}

    # a primeira comida fica à frente da cobra, do lado direito do tabuleiro
    candidatas = [(c, r) for c in range(22, 37) for r in range(2, LINHAS - 2)
                  if 10 <= abs(c - INICIAL[0][0]) + abs(r - INICIAL[0][1]) <= 22]
    primeira = rnd.choice(candidatas)
    comidas = [primeira]
    passos, comeu_em = [], []

    def mover(destino):
        nonlocal corpo, direcao
        novo = [destino] + corpo[:-1]
        passos.append({"antigo": list(corpo), "novo": novo})
        direcao = (destino[0] - corpo[0][0], destino[1] - corpo[0][1])
        corpo = novo

    comida = primeira
    for k in range(N_COMIDAS):
        while True:
            destino = escolher(corpo, comida, direcao)
            if destino is None or len(passos) > PASSOS_MAX:
                return None
            mover(destino)
            if destino == comida:
                comeu_em.append(len(passos) - 1)
                break
        if k < N_COMIDAS - 1:
            comida = sortear_comida(corpo, rnd, corredor | {primeira})
            comidas.append(comida)

    # a primeira comida "nasce" de novo (já aparece enquanto a cobra volta)
    if primeira in corpo:
        return None

    # volta até a entrada do corredor, sem passar por cima da comida nem do pescoço
    bloq = set(corpo[:-1]) | {primeira, (ENTRADA[0] + 1, LINHA_INICIAL)}
    caminho = bfs(corpo[0], ENTRADA, bloq, direcao)
    if caminho is None:
        return None
    for c in caminho:
        mover(c)

    # corredor final: anda reto até a posição inicial
    for x in range(ENTRADA[0] + 1, INICIAL[0][0] + 1):
        destino = (x, LINHA_INICIAL)
        if destino in corpo[:-1]:
            return None
        mover(destino)

    if corpo != INICIAL or not (PASSOS_MIN <= len(passos) <= PASSOS_MAX):
        return None
    return passos, comidas, comeu_em


def simular():
    semente = SEMENTE
    while True:
        r = tentar_volta(semente)
        if r:
            return r
        semente += 1


# ==============================================================
# MONTAGEM DOS QUADROS (o que aparece em cada frame)
# ==============================================================
def centro(c):
    return (c[0] * CELULA + CELULA / 2, c[1] * CELULA + CELULA / 2)


def segmentos(antigo, novo, s, pulsos):
    """Posição de cada pedaço da cobra, deslizando de 'antigo' para 'novo' (s de 0 a 1).
    'pulsos' = posições (em pedaços) das bolinhas de luz da digestão."""
    n = len(novo)
    out = []
    for i in range(n):
        ax, ay = centro(antigo[i])
        bx, by = centro(novo[i])
        t = i / (n - 1)
        g = min(1.0, sum(math.exp(-((i - b) / 1.1) ** 2) for b in pulsos))
        tam = (TAM_CABECA + (TAM_CAUDA - TAM_CABECA) * t) * (1 + 0.28 * g)
        out.append({"x": ax + (bx - ax) * s, "y": ay + (by - ay) * s,
                    "s": min(tam, 19.6), "t": t, "k": 1 + 0.7 * g})
    return out


def montar_quadros():
    passos, comidas, comeu_em = simular()
    n_passos = len(passos)
    total = n_passos * QUADROS_POR_PASSO
    pulsos_por_onda = max(1, round(total / 22))
    n = len(comidas)
    quadros = []

    for m, p in enumerate(passos):
        # qual comida está visível neste passo?
        if m <= comeu_em[0] or m > comeu_em[-1]:
            j = 0
        else:
            j = next(i for i in range(1, n) if comeu_em[i - 1] < m <= comeu_em[i])
        nasceu = (comeu_em[j - 1] + 1) * QUADROS_POR_PASSO if j > 0 else \
                 (comeu_em[-1] + 1) * QUADROS_POR_PASSO - (0 if m > comeu_em[-1] else total)

        for u in range(1, QUADROS_POR_PASSO + 1):
            s = u / QUADROS_POR_PASSO
            t_q = m * QUADROS_POR_PASSO + u              # tempo em quadros
            pulsos = [(m - e) + s - 1 for e in comeu_em if -0.25 <= (m - e) + s - 1 <= COMPRIMENTO + 1]
            pulso = math.sin(2 * math.pi * pulsos_por_onda * t_q / total)
            x, y = centro(comidas[j])
            comida = {"x": x, "y": y, "s": 14 + 2.5 * pulso,
                      "k": suave((t_q - nasceu) / 10) * (0.92 + 0.08 * pulso)}
            quadros.append({"segs": segmentos(p["antigo"], p["novo"], s, pulsos),
                            "comida": comida})
    return quadros


# ==============================================================
# DESENHO
# ==============================================================
def desenhar_fundo(f, total):
    img = Image.new("RGB", (LARGURA * SS, ALTURA * SS), (0, 0, 0))
    d = ImageDraw.Draw(img)
    fase = 2 * math.pi * CICLOS_ONDA * (f + 1) / total
    for r in range(LINHAS):
        for c in range(COLUNAS):
            cx, cy = (c + 0.5) * CELULA, (r + 0.5) * CELULA
            dx = (cx - LARGURA / 2) / (LARGURA / 2)
            dy = (cy - ALTURA / 2) / (ALTURA / 2)
            inten = 0.12 + 0.88 * math.exp(-(math.hypot(dx, dy) / 0.85) ** 2)
            dist_cel = math.hypot(c - (COLUNAS - 1) / 2, r - (LINHAS - 1) / 2)
            onda = math.sin(fase - dist_cel * 0.45)
            inten *= 1 + AMP_ONDA * onda
            inten = max(0.0, min(1.15, inten))
            cor = escalar(cor_viva(cor_paleta(0.5 + 0.5 * onda)), inten)   # onda de cores
            raio = (0.8 + 1.3 * inten) * SS
            d.ellipse([cx * SS - raio, cy * SS - raio, cx * SS + raio, cy * SS + raio], fill=cor)
    return img


def forma(draw, x, y, tam, preench, borda, escala, larg_borda):
    """Quadradinho arredondado com borda."""
    h = tam / 2
    caixa = [(x - h) * escala, (y - h) * escala, (x + h) * escala, (y + h) * escala]
    if tam < 5:
        draw.rounded_rectangle(caixa, radius=tam * 0.3 * escala, fill=borda)
    else:
        draw.rounded_rectangle(caixa, radius=tam * 0.3 * escala, fill=preench,
                               outline=borda, width=max(1, round(larg_borda * escala)))


def renderizar(f, total, quadro):
    fundo = desenhar_fundo(f, total)
    corpo = Image.new("RGB", (LARGURA * SS, ALTURA * SS), (0, 0, 0))   # cobra nítida
    mascara = Image.new("L", (LARGURA * SS, ALTURA * SS), 0)           # onde a cobra está
    brilho = Image.new("RGB", (LARGURA, ALTURA), (0, 0, 0))            # luz neon em volta
    dc, dm, g = ImageDraw.Draw(corpo), ImageDraw.Draw(mascara), ImageDraw.Draw(brilho)

    itens = []
    c = quadro["comida"]
    if c and c["k"] > 0.02:
        itens.append((c["x"], c["y"], c["s"], COR_COMIDA, c["k"], True))
    for s in reversed(quadro["segs"]):                # cauda primeiro, cabeça por cima
        itens.append((s["x"], s["y"], s["s"], cor_paleta(s["t"]), s["k"], False))

    for x, y, tam, base, k, e_comida in itens:
        borda = escalar(cor_borda(base), k)
        miolo = escalar(misturar(base, (0, 0, 0), 0.10 if e_comida else 0.30), k)
        forma(dc, x, y, tam, miolo, borda, SS, 1.6)
        h = tam / 2
        dm.rounded_rectangle([(x - h) * SS, (y - h) * SS, (x + h) * SS, (y + h) * SS],
                             radius=tam * 0.3 * SS, fill=255)
        forma(g, x, y, tam, escalar(cor_borda(base), 0.55 * k), borda, 1, 2.5)

    # 1) fundo + luz neon (o brilho só aparece fora da cobra)
    img = fundo.resize((LARGURA, ALTURA), Image.LANCZOS)
    raio1, ganho1 = BRILHO_PERTO
    raio2, ganho2 = BRILHO_LONGE
    h1 = brilho.filter(ImageFilter.GaussianBlur(raio1)).point(lambda v: min(255, int(v * ganho1)))
    h2 = brilho.filter(ImageFilter.GaussianBlur(raio2)).point(lambda v: min(255, int(v * ganho2)))
    img = ImageChops.add(img, ImageChops.add(h1, h2))

    # 2) a cobra por cima: miolo suave + borda neon brilhante
    corpo = corpo.resize((LARGURA, ALTURA), Image.LANCZOS)
    mascara = mascara.resize((LARGURA, ALTURA), Image.LANCZOS)
    img = ImageChops.multiply(img, ImageOps.invert(mascara).convert("RGB"))
    return ImageChops.add(img, corpo)


# ==============================================================
# EXPORTAR O GIF
# ==============================================================
def salvar_gif(imagens, saida, n_cores=128):
    """Salva o GIF com uma paleta única e só os pixels que mudam (arquivo bem menor)."""
    total = len(imagens)
    escolhidos = sorted({round(x * (total - 1) / 23) for x in range(24)})
    folha = Image.new("RGB", (LARGURA, ALTURA * len(escolhidos)))
    for i, idx in enumerate(escolhidos):
        folha.paste(imagens[idx], (0, i * ALTURA))
    paleta = folha.quantize(colors=n_cores, method=Image.Quantize.MEDIANCUT,
                            dither=Image.Dither.NONE)
    TRANSPARENTE = 255
    tam = imagens[0].size
    anterior, frames = None, []
    for img in imagens:
        atual = Image.frombytes("L", tam, img.quantize(palette=paleta, dither=Image.Dither.NONE).tobytes())
        if anterior is None:
            saida_idx = atual
        else:
            mudou = ImageChops.difference(atual, anterior).point(lambda v: 255 if v else 0)
            saida_idx = Image.composite(atual, Image.new("L", tam, TRANSPARENTE), mudou)
        quadro = Image.frombytes("P", tam, saida_idx.tobytes())      # índices da paleta
        quadro.putpalette(paleta.getpalette())
        if anterior is not None:
            quadro.info["transparency"] = TRANSPARENTE
        frames.append(quadro)
        anterior = atual
    frames[0].save(saida, save_all=True, append_images=frames[1:],
                   duration=round(1000 / FPS), loop=0, disposal=1, optimize=False)


def main():
    quadros = montar_quadros()
    total = len(quadros)
    print(f"{total} quadros (~{total / FPS:.1f}s)")
    imagens = [renderizar(i, total, quadros[i]) for i in range(total)]
    saida = Path(__file__).parent / "snake.gif"
    salvar_gif(imagens, saida)
    print(f"GIF salvo em: {saida}  ({saida.stat().st_size / 1024 / 1024:.1f} MB)")


if __name__ == "__main__":
    main()
