"""Seleção transitória das ações visíveis. Nunca é gravada no JSON."""

from copy import deepcopy
from unisul.studio.elementos import ajustar_copias, pode_excluir

from PySide6.QtCore import Qt
from unisul.motor.logica import RAMOS, iterar
from unisul.studio.estilo import botao, label, linha


class Selecao:
    def selecionar_cartoes(self, alvo, mod, todos=False):
        ordem = [id(c.bloco[c.indice]) for c in self.cards]
        chave = id(alvo.bloco[alvo.indice])
        atual = id(self.bloco[self.i]) if self.i >= 0 else None
        antes = set(self.selecao)
        if todos:
            novos = set(ordem)
        elif mod & Qt.ShiftModifier:
            inicio = self.ancora if self.ancora in ordem else chave
            a, b = sorted((ordem.index(inicio), ordem.index(chave)))
            novos = set(ordem[a : b + 1])
            if mod & Qt.ControlModifier:
                novos |= antes
        else:
            novos = antes ^ {chave}
        if not novos:
            self.escolher(-1, alvo.bloco)
            return
        if chave not in novos:
            chave = atual if atual in novos else next(x for x in ordem if x in novos)
        foco = self.cards[ordem.index(chave)]
        self.bloco, self.i = foco.bloco, foco.indice
        ancora = self.ancora if mod & Qt.ShiftModifier else chave
        self.historico_edicao.selecionar()
        # Não recriar a árvore nem deslocar a rolagem a cada Ctrl+clique.
        self.selecao, self.ancora = novos, ancora
        self.marcado.ativo = False
        self.marcado.update()
        self.marcado = foco
        mudaram = antes | novos
        for cartao, identidade in zip(self.cards, ordem):
            cartao.ativo = cartao is foco
            cartao.selecionado = identidade in novos
            if identidade in mudaram:
                cartao.update()
        self.atualizar_estrutura()
        self.propriedades()
        foco.setFocus()

    def raizes_selecao(self):
        # Quando o pai entra na seleção, sua subárvore já faz parte da operação.
        def visitar(bloco):
            for i, p in enumerate(bloco):
                if id(p) in self.selecao:
                    yield bloco, i
                else:
                    for k in RAMOS.get(p["tipo"], ()):
                        yield from visitar(p[k])

        return list(visitar(self.passos))

    def painel_selecao(self, painel, l):
        self.menu_passo = self.criar_menu_passo(painel)
        l.addWidget(label(f"{len(self.selecao)} ações selecionadas", "heading", True))
        l.addWidget(linha())
        total = sum(1 for b, i in self.raizes_selecao() for _ in iterar([b[i]]))
        if total > len(self.selecao):
            l.addWidget(
                label(
                    f"Com o conteúdo dos blocos, a seleção inclui {total} ações.",
                    "hint",
                    True,
                )
            )
        l.addWidget(botao("Copiar seleção", None, self.copiar))
        l.addWidget(botao("Duplicar seleção", None, self.duplicar))
        l.addWidget(botao("Excluir seleção", None, self.excluir, "accent"))
        l.addWidget(
            label(
                "Ctrl + clique alterna uma ação. Shift + clique seleciona um intervalo. Esc volta ao passo atual.",
                "hint",
                True,
            )
        )
        l.addStretch()

    def excluir_selecao(self):
        itens = self.raizes_selecao()
        if not pode_excluir(self, [b[i] for b, i in itens]):
            return
        total = sum(1 for b, i in itens for _ in iterar([b[i]]))
        if total > len(itens) and not self.confirmar(
            "Excluir seleção",
            f"Excluir as {total} ações, incluindo o conteúdo dos blocos selecionados?",
        ):
            return
        bloco, indice = itens[0]
        for b, i in reversed(itens):
            b.pop(i)
        self.bloco, self.i = bloco, min(indice, len(bloco) - 1)
        self.alterado()
        self.atualizar()
        self.marcado.setFocus()
        self.estado.setText(f"{total} ações excluídas • Ctrl+Z para desfazer")

    def copiar_selecao(self):
        self.copia_passo = deepcopy([b[i] for b, i in self.raizes_selecao()])
        self.estado.setStyleSheet("")
        self.estado.setText(f"{len(self.selecao)} ações copiadas")

    def duplicar_selecao(self):
        itens = self.raizes_selecao()
        copias = deepcopy([b[i] for b, i in itens])
        if not self.copia_permitida(copias, None):
            return
        ajustar_copias(self.passos, copias)
        # Ordem inversa preserva os índices, mesmo quando há vários ramos.
        for (b, i), copia in reversed(list(zip(itens, copias))):
            b.insert(i + 1, copia)
        self.bloco, i = itens[0]
        self.i = i + 1
        self.alterado()
        self.atualizar({id(p) for p in copias})
        self.marcado.setFocus()
