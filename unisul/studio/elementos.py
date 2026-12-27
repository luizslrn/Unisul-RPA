"""Índice de elementos do fluxo. Cada consulta usa a árvore atual, inclusive após desfazer."""

from collections import Counter
from dataclasses import dataclass

from unisul.motor.logica import iterar
from unisul.studio.edicao import editar, posicoes

WEB = ("CSS", "XPath")
PAPEIS = {"ref": "Alvo", "destino_ref": "Destino", "verificar_ref": "Conferência"}


@dataclass
class Uso:
    numero: int
    passo: dict
    alvo: dict
    campo: str

    @property
    def nome(self):
        return self.alvo[self.campo]


def vinculos(passos):
    for n, p in enumerate(iterar(passos), 1):
        for chave in PAPEIS:
            alvo = p["target"] if p["tipo"] == "wait_element" and chave == "ref" else p
            if alvo.get(chave):
                yield Uso(n, p, alvo, chave)


def definicoes(passos):
    return [p for p in iterar(passos) if p["tipo"] == "element"]


def posicao(passos, elemento):
    return next((b, i) for b, i in posicoes(passos) if b[i] is elemento)


def disponivel(nome, usados):
    if nome not in usados:
        return nome
    n = 2
    while True:
        final = f"_{n}"
        candidato = nome[: 64 - len(final)] + final
        if candidato not in usados:
            return candidato
        n += 1


def ajustar_copias(passos, copias):
    """Renomeia só as referências internas ao conjunto duplicado."""
    usados = {p["nome"] for p in definicoes(passos)}
    novos = definicoes(copias)
    reservados = usados | {p["nome"] for p in novos}
    mapa = {}
    for alvo in novos:
        antigo = alvo["nome"]
        if antigo in usados:
            novo = disponivel(antigo, reservados)
            mapa[antigo] = novo
            alvo["nome"] = novo
            reservados.add(novo)
        usados.add(alvo["nome"])
    for uso in vinculos(copias):
        if uso.nome in mapa:
            uso.alvo[uso.campo] = mapa[uso.nome]


def organizar(passos, elemento, nome, aplicacao, tela):
    """Os grupos são metadados do editor. O motor continua usando os nomes."""
    nome = nome.strip()
    outros = {p["nome"] for p in definicoes(passos) if p is not elemento}
    if not nome or nome in outros:
        raise ValueError("Escolha um nome único neste fluxo.")
    antigo = elemento["nome"]
    if nome != antigo and (
        not nome.isidentifier() or nome == "indice" or len(nome) > 64
    ):
        raise ValueError(
            "Use até 64 caracteres, sem espaços, começando com letra ou sublinhado. O nome indice é reservado."
        )
    b, i = posicao(passos, elemento)
    p = editar(b, i)
    if antigo != nome and antigo not in outros:
        for uso in vinculos(passos):
            if uso.nome == antigo:
                uso.alvo[uso.campo] = nome
    p["nome"] = nome
    p.aplicacao = aplicacao.strip()[:100]
    p.tela = tela.strip()[:100]
    return p


def pode_excluir(editor, itens):
    removidos = {id(p) for p in iterar(itens)}
    nomes = {p["nome"] for p in definicoes(itens)}
    if not nomes:
        return True
    nomes.difference_update(
        p["nome"] for p in definicoes(editor.passos) if id(p) not in removidos
    )
    restantes = [u for u in vinculos(editor.passos) if id(u.passo) not in removidos]
    pendentes = Counter(u.nome for u in restantes if u.nome in nomes)
    if pendentes:
        resumo = ", ".join(f"{k} ({v})" for k, v in pendentes.items())
        editor.aviso(
            "Elementos ainda em uso • "
            + resumo
            + ". Troque os vínculos ou exclua também as ações que os utilizam."
        )
        return False
    if nomes and any("{{" in u.nome for u in restantes):
        return editor.confirmar(
            "Excluir elemento",
            "Há referências por variável. Confira os nomes usados em tempo de execução. Excluir mesmo assim?",
        )
    return True
