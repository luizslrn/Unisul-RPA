"""Resolução local de alvos na janela ativa. Nenhum clique é enviado aqui."""

import base64
import json
import re
import subprocess
import sys
from difflib import SequenceMatcher
from pathlib import Path

from PySide6.QtCore import QRect, QPoint
from PySide6.QtGui import QImage

from unisul.motor.logica import substituir_vars
from unisul.sistema.tela import DestinoAlterado, Ausente, captura, normal, reconhecer

PERFIS = ["Elemento", "Automático", "Visual (RDP)"]
LADOS = ["À esquerda", "À direita", "Acima", "Abaixo"]


def perfil_atual(p):
    # Nome usado nos arquivos da versão 0.8. O sistema escolhe o leitor.
    return PERFIS[0] if p["perfil"] == "Estrutura (Linux)" else p["perfil"]


def novo_alvo():
    return dict(
        tipo="smart",
        perfil=PERFIS[0],
        aplicativo="",
        papel="",
        identificador="",
        texto="",
        aproximar=False,
        ancora="",
        lado=LADOS[0],
        area=None,
        imagem=None,
        dx=0,
        dy=0,
        modo=0,
    )


def resolver_variaveis(p, contexto):
    alvo = p.copy()
    for k in ("texto", "ancora", "segunda_ancora"):
        if k not in p:
            continue
        valor = substituir_vars(p[k], contexto)
        if p[k].strip() and not valor.strip():
            raise ValueError("O texto do alvo ou da âncora ficou vazio.")
        alvo[k] = valor.strip()
    return alvo


def validar_alvo(p, completo):
    for k, valor in novo_alvo().items():
        if k not in ("area", "imagem") and (
            type(p[k]) is not type(valor)
            or (isinstance(valor, str) and len(p[k]) > 512)
        ):
            raise ValueError("Configuração de clique inválida.")
    if (
        perfil_atual(p) not in PERFIS
        or p["modo"] not in range(3)
        or p["lado"] not in LADOS
        or max(abs(p["dx"]), abs(p["dy"])) > 4000
    ):
        raise ValueError("Opções de clique inválidas.")
    a = p["area"]
    if a is not None and (
        type(a) != list
        or len(a) != 4
        or not all(type(n) == int and 0 <= n < 100000 for n in a)
        or min(a[2:]) < 4
    ):
        raise ValueError("Área de busca inválida.")
    if p["imagem"] is not None:
        decodificar(p["imagem"])
    if completo and not (
        p["texto"].strip()
        or (p["perfil"] != PERFIS[2] and p["identificador"].strip())
        or (perfil_atual(p) != PERFIS[0] and p["imagem"])
    ):
        raise ValueError(
            "Indique um controle, informe o texto ou selecione uma imagem no modo visual."
        )


def janela():
    if sys.platform == "win32":
        from unisul.sistema.controle import Windows

        h, pid, caixa = Windows().primeiro_plano()
        return h, pid, QRect(*caixa)
    if not sys.platform.startswith("linux"):
        return None
    from Xlib import display

    d = display.Display()
    try:
        root = d.screen().root

        def prop(w, k):
            r = w.get_full_property(d.intern_atom(k), 0)
            return int(r.value[0]) if r and len(r.value) else 0

        win = prop(root, "_NET_ACTIVE_WINDOW")
        if not win:
            raise ValueError("Ative a janela de destino.")
        w = d.create_resource_object("window", win)
        ori = root.translate_coords(w, 0, 0)
        g = w.get_geometry()
        return win, prop(w, "_NET_WM_PID"), QRect(ori.x, ori.y, g.width, g.height)
    finally:
        d.close()


class SemEstrutura(Ausente):
    """O provedor não retornou uma árvore consultável."""


class Encoberto(Ausente):
    def __init__(self, acima):
        super().__init__(
            "Controle encontrado, mas o ponto de clique está encoberto ou parcialmente visível."
        )
        self.acima = acima


def estrutura(info, consulta=None, *, estado=False):
    windows = sys.platform == "win32"
    leitor = "UI Automation" if windows else "AT-SPI"
    if not info or not info[1]:
        raise SemEstrutura(
            "Janela inacessível. Confira o foco ou selecione Visual (RDP)."
        )
    if windows:
        script = "acessibilidade_windows.py"
        comando = [
            sys.executable,
            "-I",
            str(Path(__file__).with_name(script)),
            str(info[0]),
            str(info[1]),
        ]
    else:
        if not Path("/usr/bin/python3").is_file():
            raise SemEstrutura("Estrutura indisponível. Confira o AT-SPI no Linux.")
        comando = [
            "/usr/bin/python3",
            "-I",
            str(Path(__file__).with_name("acessibilidade.py")),
            str(info[1]),
        ]
    if estado:
        comando.append("--estado")
    elif consulta:
        comando.append("--ponto")
    try:
        r = subprocess.run(
            comando,
            input=json.dumps(consulta, ensure_ascii=True).encode("ascii")
            if consulta
            else None,
            capture_output=True,
            timeout=10 if windows else 6,
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        dados = json.loads(r.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise ValueError(
            f"Não foi possível concluir a consulta {leitor}. Confira a janela ou use Visual (RDP)."
        ) from exc
    if dados.get("erro"):
        raise ValueError(dados["erro"])
    if not dados:
        raise SemEstrutura(
            f"Nenhuma janela acessível. Confira {leitor} ou use Visual (RDP)."
        )
    return dados


def item_indicado(dados, ponto):
    candidatos = [
        i for i in dados["itens"] if QRect(*i["caixa"]).contains(QPoint(*ponto))
    ]
    if not candidatos:
        raise Ausente(
            "Nenhum controle acessível aqui. Use o modo Visual para selecionar um recorte."
        )

    def ordem(i):
        return (
            i["papel"]
            not in (
                "button",
                "push button",
                "toggle button",
                "radio button",
                "check box",
                "link",
                "combo box",
                "menu item",
                "entry",
                "page tab",
            ),
            i["caixa"][2] * i["caixa"][3],
        )

    candidatos.sort(key=ordem)
    if len(candidatos) > 1 and ordem(candidatos[0]) == ordem(candidatos[1]):
        raise ValueError("Dois controles sobrepostos. Indique outro ponto.")
    return candidatos[0]


def indicar(dados, ponto):
    i = item_indicado(dados, ponto)
    if not i["ativo"]:
        raise ValueError("O controle está desabilitado.")
    return dict(
        aplicativo=dados["aplicativo"],
        **{k: i[k] for k in ("texto", "papel", "identificador")},
    )


def rgb(img):
    img = img.convertToFormat(QImage.Format_RGB32)
    return bytes(img.constBits())


def recorte(img):
    w, h = img.width(), img.height()
    if not (6 <= w <= 480 and 6 <= h <= 240):
        raise ValueError("Use um recorte de 6 × 6 até 480 × 240 pixels.")
    dados = [w, h, base64.b64encode(rgb(img)).decode("ascii")]
    decodificar(dados)
    return dados


def decodificar(dados):
    if not (
        type(dados) == list
        and len(dados) == 3
        and type(dados[0]) == type(dados[1]) == int
        and 6 <= dados[0] <= 480
        and 6 <= dados[1] <= 240
        and type(dados[2]) == str
        and len(dados[2]) <= 614400
    ):
        raise ValueError("Recorte inválido.")
    w, h, s = dados
    pixels = base64.b64decode(s, validate=True)
    if len(pixels) != w * h * 4 or pixels == pixels[:4] * (w * h):
        raise ValueError("Selecione um recorte com detalhes visíveis.")
    return w, h, pixels


def imagens(img, dados):
    w, h, alvo = decodificar(dados)
    if w > img.width() or h > img.height():
        return []
    pixels = rgb(img)
    passo = img.width() * 4
    linhas = [alvo[i : i + 4 * w] for i in range(0, len(alvo), 4 * w)]
    chave = max(range(h), key=lambda i: len(set(linhas[i])))
    pos = 0
    achados = []
    tentativas = 0
    while True:
        idx = pixels.find(linhas[chave], pos)
        if idx < 0:
            break
        pos = idx + 1
        tentativas += 1
        if tentativas > 12000:
            raise ValueError("Imagem pouco distinta. Selecione mais detalhes.")
        linha, x = divmod(idx, passo)
        y = linha - chave
        if x % 4 or x + 4 * w > passo or y < 0 or y + h > img.height():
            continue
        inicio = y * passo + x
        if all(pixels.startswith(l, inicio + i * passo) for i, l in enumerate(linhas)):
            achados.append(QRect(x // 4, y, w, h))
            if len(achados) > 100:
                raise ValueError("Muitos recortes iguais. Restrinja a área.")
    return achados


def mesmo_texto(a, b):
    return normal(" ".join(a.split())) == normal(" ".join(b.split()))


def parecido(a, b):
    a, b = [normal(" ".join(t.split())) for t in (a, b)]
    if a == b:
        return True
    if min(len(a), len(b)) < 5 or re.findall(r"\d+", a) != re.findall(r"\d+", b):
        return False
    for negacao in ("nao", "sem", "not", "no"):
        if (negacao in a.split()) != (negacao in b.split()):
            return False
    return SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.88


def imagens_escaladas(img, dados):
    """Alternativa optativa para uma sessão remota redimensionada."""
    import cv2
    import numpy as np
    w, h, pixels = decodificar(dados)
    if min(w, h) < 12:
        raise ValueError("Use um recorte maior para tolerar mudança de escala.")
    tela = np.frombuffer(rgb(img), np.uint8).reshape(img.height(), img.width(), 4)[:, :, :3]
    rec = np.frombuffer(pixels, np.uint8).reshape(h, w, 4)[:, :, :3]
    if rec.std(axis=(0, 1)).max() < 12:
        raise ValueError("Use um recorte com mais contraste.")
    candidatos = []
    for escala in (1, 0.75, 0.8, 0.9, 1.1, 1.2, 1.25, 1.5):
        x, y = round(w*escala), round(h*escala)
        if x > img.width() or y > img.height():
            continue
        parte = cv2.resize(rec, (x, y), interpolation=cv2.INTER_LINEAR)
        pontos = cv2.matchTemplate(tela, parte, cv2.TM_CCOEFF_NORMED)
        for _ in range(12):
            _, nota, _, (a, b) = cv2.minMaxLoc(pontos)
            if nota < 0.965:
                break
            candidatos.append((nota, QRect(a,b,x,y)))
            pontos[max(0,b-y//3):b+y//3+1, max(0,a-x//3):a+x//3+1] = 0
        else:
            raise ValueError("Recorte muito repetido. Restrinja a área.")
    saida = []
    for _, caixa in sorted(candidatos, key=lambda x: -x[0]):
        if not any((caixa.center()-outra.center()).manhattanLength() <= 4 for outra in saida):
            saida.append(caixa)
    return saida


def escolher(caixas, ancoras, lado, segunda=None, segundo_lado=LADOS[0]):
    caixas = list(dict.fromkeys(r.getRect() for r in caixas))
    caixas = [QRect(*r) for r in caixas]
    for ancoras, lado in ((ancoras, lado), (segunda, segundo_lado)):
        if ancoras is None:
            continue
        unicas = {r.getRect() for r in ancoras}
        if not unicas:
            raise Ausente("Âncora não encontrada.")
        if len(unicas) > 1:
            raise ValueError("Âncora repetida. Delimite melhor a área.")
        a = QRect(*unicas.pop())

        def perto(b):
            x = b.center().x() - a.center().x()
            y = b.center().y() - a.center().y()
            linha = abs(y) <= max(8, min(a.height(), b.height()) // 2)
            coluna = abs(x) <= max(12, max(a.width(), b.width()) // 2)
            return [
                linha and x > 0,
                linha and x < 0,
                coluna and y > 0,
                coluna and y < 0,
            ][LADOS.index(lado)]

        caixas = [b for b in caixas if perto(b)]
    if len(caixas) > 1:
        raise ValueError("Mais de um alvo possível. Use uma âncora ou delimite a área.")
    if not caixas:
        raise Ausente("Alvo não encontrado na área selecionada.")
    return caixas[0]


def pontos_de_teste(ret, p):
    pos = ret.center() + QPoint(p["dx"], p["dy"])
    # Um ajuste externo é intencional (ex. clicar no campo ao lado do rótulo).
    if not ret.contains(pos):
        pos = ret.center()
    folga = min(5, ret.height() // 4, pos.y() - ret.top(), ret.bottom() - pos.y())
    return [(pos.x(), pos.y() + dy) for dy in ((0, -folga, folga) if folga else (0,))]


def por_estrutura(dados, p, area, info=None):
    itens = [i for i in dados["itens"] if area.contains(QRect(*i["caixa"]).center())]
    candidatos = [
        i
        for i in itens
        if all(not p[k] or p[k] == i[k] for k in ("papel", "identificador"))
    ]
    alvo = p["texto"].strip()
    exatos = [i for i in candidatos if not alvo or i["texto"] == alvo]
    metodo = "Estrito"
    if not exatos and p["aproximar"] and alvo:
        exatos = [i for i in candidatos if parecido(alvo, i["texto"])]
        metodo = "Aproximado"
    if not exatos:
        raise Ausente("Controle não encontrado na estrutura.")
    ancoras = (
        [QRect(*i["caixa"]) for i in itens if mesmo_texto(i["texto"], p["ancora"])]
        if p["ancora"]
        else None
    )
    segunda = ([QRect(*i["caixa"]) for i in itens if mesmo_texto(i["texto"], p["segunda_ancora"])]
               if p.get("segunda_ancora") else None)
    ret = escolher([QRect(*i["caixa"]) for i in exatos], ancoras, p["lado"], segunda, p.get("segundo_lado", LADOS[0]))
    if any(not i["ativo"] and QRect(*i["caixa"]) == ret for i in exatos):
        raise ValueError("O controle está desabilitado.")
    if info:
        item = next(i for i in exatos if QRect(*i["caixa"]) == ret)
        pontos = pontos_de_teste(ret, p)
        # Alguns provedores já devolvem somente a estreita faixa visível.
        faixa = (
            item["papel"] in ("link", "button", "push button")
            and ret.height() < 12
            and p.get("busca")
        )
        if (
            faixa
            or not all(area.contains(x, y) for x, y in pontos)
            or not estrutura(info, {"alvo": item, "pontos": pontos}).get("livre")
        ):
            raise Encoberto(ret.center().y() < area.center().y())
    return ret, metodo


def palavras(grupos, texto):
    tokens = normal(texto).split()
    if not tokens:
        return []
    caixas = []
    for grupo in grupos:
        for i in range(len(grupo) - len(tokens) + 1):
            partes = grupo[i : i + len(tokens)]
            if [normal(w) for w, _, _ in partes] == tokens:
                if min(c for _, _, c in partes) < 75:
                    raise ValueError("Baixa confiança no OCR. Ajuste a área.")
                r = QRect()
                for _, box, _ in partes:
                    r = r.united(box)
                caixas.append(r)
    return caixas


def localizar(p, img, area, info):
    validar_alvo(p, True)
    visual = p["perfil"] == PERFIS[2]
    if not visual and (p["texto"].strip() or p["identificador"] or p["aplicativo"]):
        arvore = None
        try:
            arvore = estrutura(info)
            if p["aplicativo"] and p["aplicativo"] != arvore["aplicativo"]:
                raise ValueError("O aplicativo ativo não corresponde ao seletor.")
            if p["texto"].strip() or p["identificador"]:
                return por_estrutura(arvore, p, area, info)
        except Encoberto:
            # Evita que OCR/imagem contornem um controle que está coberto.
            raise
        except Ausente:
            if p["aplicativo"] and not arvore:
                raise ValueError("Não foi possível confirmar o aplicativo ativo.")
            if perfil_atual(p) == PERFIS[0] or (not p["texto"] and not p["imagem"]):
                raise
    achados = imagens(img, p["imagem"]) if p["imagem"] else []
    metodo = "Imagem"
    if not achados and p.get("ajustar_escala") and p["imagem"]:
        achados = imagens_escaladas(img, p["imagem"])
        metodo = "Imagem ajustada"
    grupos = []
    if p["ancora"] or p.get("segunda_ancora") or (not achados and p["texto"]):
        grupos = reconhecer(img, img.height() < 90 and img.width() < 900)
    if not achados and p["texto"]:
        achados = palavras(grupos, p["texto"])
        metodo = "OCR"
    ancoras = palavras(grupos, p["ancora"]) if p["ancora"] else None
    segunda = palavras(grupos, p["segunda_ancora"]) if p.get("segunda_ancora") else None
    ret = escolher(achados, ancoras, p["lado"], segunda, p.get("segundo_lado", LADOS[0]))
    return ret.translated(area.topLeft()), metodo


def preparar_alvo(p):
    info = janela()
    tela = captura()
    area = tela.rect()
    if info:
        area = area.intersected(info[2])
    if p["area"]:
        area = area.intersected(QRect(*p["area"]))
    if min(area.width(), area.height()) < 4:
        raise ValueError("A área de busca está fora da janela ativa.")
    return tela.copy(area), area, info


def ponto_final(p, resultado, area):
    ret, metodo = resultado
    pos = ret.center() + QPoint(p["dx"], p["dy"])
    if not area.contains(pos):
        raise ValueError("Ajuste fora da área de busca.")
    return pos, metodo


def verificar_alvo(img, area, info, pos):
    if info != janela():
        raise DestinoAlterado("A janela mudou durante a busca. Clique cancelado.")
    trecho = QRect(pos.x() - 10, pos.y() - 10, 21, 21).intersected(area)
    antes = img.copy(trecho.translated(-area.topLeft()))
    atual = captura(trecho.getRect())
    if atual.isNull() or rgb(antes) != rgb(atual):
        raise DestinoAlterado(
            "A tela mudou no ponto de clique. Aguarde a tela estabilizar."
        )
