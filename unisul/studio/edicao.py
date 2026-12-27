"""Estado de apresentação e histórico de edição, independentes do executor."""

from collections import deque
from copy import deepcopy
from time import monotonic

from unisul.motor.fluxo import NOMES
from unisul.motor.logica import RAMOS, iterar, titulo_grupo


class PassoVisual(dict):
    """Os atributos não fazem parte das propriedades executáveis do passo."""

    aplicacao = tela = ""
    apelido = ""
    fechado = False
    parada = False
    anotacao = ""
    desativado = False


def titulo(p):
    if p["tipo"] == "group":
        return titulo_grupo(p)
    return getattr(p, "apelido", "") or NOMES[p["tipo"]]


def fechado(p):
    return (
        p.get("recolhido", False)
        if p["tipo"] == "group"
        else getattr(p, "fechado", False)
    )


def editar(bloco, i):
    p = bloco[i]
    if not isinstance(p, PassoVisual):
        bloco[i] = p = PassoVisual(p)
    return p


def recolher(bloco, i, valor):
    if bloco[i]["tipo"] == "group":
        bloco[i]["recolhido"] = valor
    else:
        editar(bloco, i).fechado = valor


def paradas(passos):
    return {n for n, p in enumerate(iterar(passos), 1) if getattr(p, "parada", False)}


def preferencias(passos):
    return {
        str(n): dict(
            **({"anotacao": p.anotacao} if getattr(p, "anotacao", "") else {}),
            **({"desativado": True} if getattr(p, "desativado", False) else {}),
            **{k: getattr(p, k) for k in ("aplicacao", "tela") if getattr(p, k, "")},
            nome=getattr(p, "apelido", ""),
            fechado=getattr(p, "fechado", False),
            **({"parada": True} if getattr(p, "parada", False) else {}),
        )
        for n, p in enumerate(iterar(passos), 1)
        if getattr(p, "aplicacao", "")
        or getattr(p, "tela", "")
        or getattr(p, "anotacao", "")
        or getattr(p, "desativado", False)
        or getattr(p, "apelido", "")
        or getattr(p, "fechado", False)
        or getattr(p, "parada", False)
    }


def posicoes(passos):
    for i, p in enumerate(passos):
        yield passos, i
        for k in RAMOS.get(p["tipo"], ()):
            yield from posicoes(p[k])


def aplicar_preferencias(passos, dados):
    if not isinstance(dados, dict):
        return
    for n, (bloco, i) in enumerate(posicoes(passos), 1):
        item = dados.get(str(n))
        if not isinstance(item, dict):
            continue
        if bloco[i]["tipo"] == "element":
            for chave in ("aplicacao", "tela"):
                valor = item.get(chave)
                if isinstance(valor, str) and valor.isprintable():
                    setattr(editar(bloco, i), chave, valor.strip()[:100])
        if item.get("desativado") is True:
            editar(bloco, i).desativado = True
        if isinstance(item.get("anotacao"), str):
            editar(bloco, i).anotacao = item["anotacao"][:500]
        if bloco[i]["tipo"] == "group":
            continue
        if item.get("parada") is True:
            editar(bloco, i).parada = True
        nome = item.get("nome")
        if isinstance(nome, str) and nome.isprintable():
            editar(bloco, i).apelido = nome.strip()[:100]
        if item.get("fechado") is True:
            recolher(bloco, i, True)


class HistoricoEdicao:
    """Guarda o fluxo e a localização da seleção, sem copiar a base de dados."""

    def __init__(self, editor):
        self.editor = editor
        self.anteriores = deque(maxlen=40)
        self.proximas = deque(maxlen=40)
        self.grupo = None
        self.atual = self.capturar()
        self.botoes()

    def capturar(self):
        e = self.editor
        # O deepcopy único preserva a referência do bloco selecionado dentro da árvore.
        return (
            deepcopy((e.passos, e.bloco, e.i)),
            e.nome.text(),
            e.demo.isChecked(),
            e.todos,
        )

    def selecionar(self):
        # Movimentar o foco não cria um comando de edição.
        e = self.editor
        copia = self.atual[0][0]

        def blocos(raiz):
            yield raiz
            for p in iterar(raiz):
                for k in RAMOS.get(p["tipo"], ()):
                    yield p[k]

        for vivo, salvo in zip(blocos(e.passos), blocos(copia)):
            if vivo is e.bloco:
                self.atual = ((copia, salvo, e.i), *self.atual[1:])
                break
        self.grupo = None

    def botoes(self):
        self.editor.voltar_edicao.setEnabled(bool(self.anteriores))
        self.editor.refazer.setEnabled(bool(self.proximas))

    def registrar(self, chave=None):
        agora = monotonic()
        if chave is None or chave != self.grupo or agora - self.quando > 0.8:
            self.anteriores.append(self.atual)
        self.grupo, self.quando = chave, agora
        self.proximas.clear()
        self.atual = self.capturar()
        self.botoes()

    def navegar(self, refazer=False):
        origem, destino = self.anteriores, self.proximas
        if refazer:
            origem, destino = destino, origem
        e = self.editor
        if not origem or e.ocupado:
            return
        destino.append(self.atual)
        self.atual = origem.pop()
        arvore, nome, demo, e.todos = self.atual
        e.passos, e.bloco, e.i = deepcopy(arvore)
        e.nome.setText(nome)
        e.nome.setToolTip(nome)
        e.demo.setChecked(demo)
        self.grupo = None
        self.botoes()
        e.marcar_edicao()
        e.atualizar()
        e.marcado.setFocus()
        e.estado.setText("Alteração refeita" if refazer else "Alteração desfeita")
