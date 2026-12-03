"""
Animação "BIAZON" em pixels (blocos grandes)  ->  gera biazon.gif

Sequência (ciclo completo, em loop):
  1. Aparecer : o nome inteiro surge de uma vez, a intensidade sobe devagar (ease-in)
  2. Brilho   : uma onda de brilho passa pelo nome e ele todo "carrega"
  3. Explosão : cada quadradinho se solta e voa
  4. Sumir    : as partículas somem até o vazio e tudo recomeça

Visual (igual ao da cobrinha):
  - fundo preto com pontinhos que piscam em ondas, nas cores do degradê
  - quadradinhos arredondados com miolo suave e borda neon brilhante
  - degradê do azul ciano (esquerda) ao roxo profundo (direita)

Rodar:  py nome.py
"""

import math
import random
from pathlib import Path


from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

# ==============================================================
# CONFIGURAÇÕES (mude aqui se quiser ajustar)
# ==============================================================
COLUNAS, LINHAS, CELULA = 40, 17, 20          # grade dos pontinhos do fundo
LARGURA, ALTURA = COLUNAS * CELULA, LINHAS * CELULA   # 800 x 340
SS = 2                                         # suavização (desenha 2x maior e reduz)
FPS = 25                                       # GIF aceita atrasos de 40ms = 25 fps
TEXTO = "BIAZON"
BLOCO = 20                                     # tamanho de cada pixel do nome (px)
FOLGA = 2                                      # espaço entre os blocos (px)
LARG_BORDA = 1.6                               # espessura da borda neon (px)
LARG_BRILHO = 2.5                              # espessura da luz em volta (px)
SAIDA = "biazon.gif"
DESLOC_PONTOS_X = 10                           # desloca a grade de pontinhos (px)

# explosão organizada: cada bloco sai para longe do centro, mais rápido quanto mais longe
VEL_BASE, VEL_DIST = 4.0, 0.05                # velocidade = base + distância * fator
ATRITO, GRAVIDADE = 0.955, 0.03

# duração de cada etapa (segundos)
T_APARECER, T_BRILHO, T_EXPLOSAO, T_SUMIR = 6.0, 1.5, 2.5, 3.0
SEMENTE = 7                                    # muda a explosão

# degradê da esquerda (t=0) até a direita (t=1)
PALETA = [
    (0x00, 0xB4, 0xFF),   # azul ciano
    (0x2B, 0x2D, 0x83),   # azul royal / índigo
    (0x6A, 0x1B, 0x9A),   # violeta / roxo claro
    (0x4B, 0x00, 0x82),   # roxo escuro
    (0x2E, 0x00, 0x4F),   # roxo profundo
]

# fundo pontilhado
CICLOS_ONDA = 3                   # ondas completas por volta (inteiro = loop perfeito)
AMP_ONDA = 0.22                   # força do piscar (bem suave)

# brilho neon
BRILHO_PERTO = (3.0, 0.9)         # (raio do desfoque, intensidade) halo pequeno
BRILHO_LONGE = (9.0, 1.5)         # (raio do desfoque, intensidade) halo grande

# ==============================================================
# FONTE PIXELADA 5x7  (1 = bloco ligado)
# ==============================================================
FONTE = {
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
}
LARGURA_LETRA, ESPACO_LETRAS, ESPACO_PALAVRAS = 5, 1, 3


# ==============================================================
# CORES
# ==============================================================
def misturar(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def escalar(cor, k):
    return tuple(max(0, min(255, int(v * k))) for v in cor)


def cor_paleta(t):
    """t = 0 (começo do degradê) ... 1 (fim)."""
    t = max(0.0, min(1.0, t))
    pos = t * (len(PALETA) - 1)
    i = min(int(pos), len(PALETA) - 2)
    return misturar(PALETA[i], PALETA[i + 1], pos - i)


def cor_viva(base):
    """Mesma cor, com o brilho no máximo."""
    m = max(base) or 1
    return tuple(min(255, round(v * 255 / m)) for v in base)


def suave(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def ease_in(t):
    """Começa devagar e acelera."""
    return max(0.0, min(1.0, t)) ** 2.2


# ==============================================================
# MONTAR OS PIXELS DO NOME
# ==============================================================
def montar_celulas():
    celulas, coluna = [], 0
    for letra in TEXTO:
        if letra == " ":
            coluna += ESPACO_PALAVRAS
            continue
        for linha, padrao in enumerate(FONTE[letra]):
            for i, c in enumerate(padrao):
                if c == "1":
                    celulas.append((coluna + i, linha))
        coluna += LARGURA_LETRA + ESPACO_LETRAS
    return celulas


def montar_pixels():
    celulas = montar_celulas()
    cols = max(c for c, _ in celulas) + 1
    origem_x = (LARGURA - cols * BLOCO) / 2
    origem_y = (ALTURA - 7 * BLOCO) / 2
    pixels = []
    for c, l in celulas:
        x = origem_x + c * BLOCO + BLOCO / 2          # centro do bloco
        y = origem_y + l * BLOCO + BLOCO / 2
        pixels.append({"x": x, "y": y, "t": (x - origem_x) / (cols * BLOCO)})
    return pixels, origem_x, origem_x + cols * BLOCO


# ==============================================================
# MONTAGEM DOS QUADROS
# ==============================================================
def montar_quadros():
    rnd = random.Random(SEMENTE)
    pixels, x_min, x_max = montar_pixels()
    tam = BLOCO - FOLGA
    n_ap, n_br = int(T_APARECER * FPS), int(T_BRILHO * FPS)
    n_ex, n_su = int(T_EXPLOSAO * FPS), int(T_SUMIR * FPS)
    quadros = []

    # 1) APARECER: intensidade sobe (ease-in) com o nome inteiro presente
    for f in range(n_ap):
        k = ease_in((f + 1) / n_ap)
        quadros.append([{"x": p["x"], "y": p["y"], "s": tam, "t": p["t"], "k": k, "g": 0.0}
                        for p in pixels])

    # 2) BRILHO: onda de luz passando + o nome todo "carrega"
    n_onda = int(n_br * 0.7)
    for f in range(n_br):
        itens = []
        for p in pixels:
            if f < n_onda:
                pos = x_min - 80 + (x_max - x_min + 160) * (f / n_onda)
                g = max(0.0, 1 - abs(p["x"] - pos) / 80) ** 1.5
            else:
                g = ((f - n_onda + 1) / (n_br - n_onda)) ** 1.2
            itens.append({"x": p["x"], "y": p["y"], "s": tam, "t": p["t"], "k": 1.0, "g": g})
        quadros.append(itens)

    # 3) EXPLOSÃO + 4) SUMIR (a física é contínua)
    # cada bloco sai em linha reta para longe do centro do nome
    cx, cy = LARGURA / 2, ALTURA / 2
    ps = []
    for p in pixels:
        dx, dy = p["x"] - cx, p["y"] - cy
        dist = math.hypot(dx, dy)
        ang = math.atan2(dy * 3, dx) + rnd.uniform(-0.12, 0.12)   # vertical exagerado: explosão mais redonda
        vel = (VEL_BASE + VEL_DIST * dist) * rnd.uniform(0.88, 1.12)
        ps.append({"x": p["x"], "y": p["y"], "vx": math.cos(ang) * vel,
                   "vy": math.sin(ang) * vel, "t": p["t"], "s0": tam})
    for j in range(n_ex + n_su):
        itens = []
        for p in ps:
            p["x"] += p["vx"]
            p["y"] += p["vy"]
            p["vx"] *= ATRITO
            p["vy"] = p["vy"] * ATRITO + GRAVIDADE
            if j < n_ex:
                u = j / n_ex
                k, g, s = 1.0, max(0.0, 1 - u * 2.2), p["s0"]     # o brilho vai baixando
            else:
                u = (j - n_ex + 1) / n_su
                k, g, s = 1.0 - u, 0.0, p["s0"] * (1 - u ** 1.3)
            if s >= 1.0 and k > 0.02:
                itens.append({"x": p["x"], "y": p["y"], "s": s, "t": p["t"], "k": k, "g": g})
        quadros.append(itens)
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
            cx, cy = (c + 0.5) * CELULA + DESLOC_PONTOS_X, (r + 0.5) * CELULA
            if cx > LARGURA - 4:
                continue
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


def renderizar(f, total, itens):
    fundo = desenhar_fundo(f, total)
    corpo = Image.new("RGB", (LARGURA * SS, ALTURA * SS), (0, 0, 0))   # blocos nítidos
    mascara = Image.new("L", (LARGURA * SS, ALTURA * SS), 0)           # onde há blocos
    brilho = Image.new("RGB", (LARGURA, ALTURA), (0, 0, 0))            # luz neon em volta
    dc, dm, g = ImageDraw.Draw(corpo), ImageDraw.Draw(mascara), ImageDraw.Draw(brilho)

    for it in itens:
        base = cor_paleta(it["t"])
        k, gl = it["k"], it["g"]
        borda = escalar(misturar(cor_viva(base), (255, 255, 255), 0.22 + 0.28 * gl), k)
        miolo = escalar(misturar(base, (0, 0, 0), 0.30), k * (1 + 0.9 * gl))
        forma(dc, it["x"], it["y"], it["s"], miolo, borda, SS, LARG_BORDA)
        h = it["s"] / 2
        dm.rounded_rectangle([(it["x"] - h) * SS, (it["y"] - h) * SS,
                              (it["x"] + h) * SS, (it["y"] + h) * SS],
                             radius=it["s"] * 0.3 * SS, fill=255)
        forma(g, it["x"], it["y"], it["s"], escalar(cor_viva(base), 0.55 * k * (1 + 0.8 * gl)),
              escalar(cor_viva(base), k * (1 + 0.8 * gl)), 1, LARG_BRILHO)

    # 1) fundo + luz neon (o brilho só aparece fora dos blocos)
    img = fundo.resize((LARGURA, ALTURA), Image.LANCZOS)
    r1, g1 = BRILHO_PERTO
    r2, g2 = BRILHO_LONGE
    h1 = brilho.filter(ImageFilter.GaussianBlur(r1)).point(lambda v: min(255, int(v * g1)))
    h2 = brilho.filter(ImageFilter.GaussianBlur(r2)).point(lambda v: min(255, int(v * g2)))
    img = ImageChops.add(img, ImageChops.add(h1, h2))

    # 2) os blocos por cima: miolo suave + borda neon brilhante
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
    saida = Path(__file__).parent / SAIDA
    salvar_gif(imagens, saida)
    print(f"GIF salvo em: {saida}  ({saida.stat().st_size / 1024 / 1024:.1f} MB)")


if __name__ == "__main__":
    main()
