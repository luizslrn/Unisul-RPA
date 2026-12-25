"""Conversão entre listas com IDs no JSON e os blocos editáveis do Studio."""

from pathlib import Path
from graphlib import TopologicalSorter, CycleError

from unisul.motor.logica import RAMOS, MAX_NIVEL, criar, iterar
from unisul.motor.espera import caminho_imagem

ESPERA = "wait_element"
SAIDAS = ("next_if_found", "next_if_timeout")


def serializar(passos):
    ids = {id(p): f"step_{n}" for n, p in enumerate(iterar(passos), 1)}

    def lista(bloco):
        grafo = any(p["tipo"] == ESPERA for p in bloco)
        saida = []

        def emitir(acoes, fim):
            for i, p in enumerate(acoes):
                proximo = ids[id(acoes[i + 1])] if i + 1 < len(acoes) else fim
                t = p["tipo"]
                if t == ESPERA:
                    no = dict(
                        id=ids[id(p)],
                        action=t,
                        target=p["target"],
                        options=p["options"],
                    )
                    saida.append(no)
                    for chave, campo in zip(RAMOS[t], SAIDAS):
                        ramo = p[chave]
                        no[campo] = ids[id(ramo[0])] if ramo else proximo
                        emitir(ramo, proximo)
                else:
                    no = dict(p)
                    for k in RAMOS.get(t, ()):
                        no[k] = lista(p[k])
                    if grafo:
                        no.update(id=ids[id(p)], next=proximo)
                    saida.append(no)

        emitir(bloco, None)
        return saida

    return lista(passos)


def desserializar(passos, pasta=None):
    """Resolve os destinos antes de executar. Ramos vazios seguem para a junção."""
    total = 0

    def lista(bloco, nivel):
        nonlocal total
        if not isinstance(bloco, list) or nivel > MAX_NIVEL:
            raise ValueError("Lista ou profundidade de blocos inválida.")
        total += len(bloco)
        if total > 500 or not all(isinstance(p, dict) for p in bloco):
            raise ValueError("Use até 500 ações válidas.")

        def interno(p):
            t = p.get("tipo")
            for k in RAMOS.get(t, ()):
                if k in p:
                    p = {**p, k: lista(p[k], nivel + 1)}
            return p

        if not any("action" in p or "id" in p for p in bloco):
            return [interno(p) for p in bloco]
        nos = {}
        destinos = {}
        for p in bloco:
            chave = p.get("id")
            if not isinstance(chave, str) or not chave or chave in nos:
                raise ValueError("Informe IDs únicos para todas as ações deste nível.")
            no = dict(p)
            del no["id"]
            if "action" in no:
                if "tipo" in no:
                    raise ValueError("Use action ou tipo uma única vez.")
                no["tipo"] = no.pop("action")
            if no.get("tipo") == ESPERA:
                if (
                    set(no) != {"tipo", "target", "options", *SAIDAS}
                    or not isinstance(no["options"], dict)
                    or not isinstance(no["target"], dict)
                ):
                    raise ValueError("Formato inválido de wait_element.")
                destinos[chave] = tuple(no.pop(k) for k in SAIDAS)
                no["options"] = {**criar(ESPERA)["options"], **no["options"]}
                alvo = no["target"]
                img = alvo.get("fallback_image")
                if pasta and isinstance(img, str) and caminho_imagem(img):
                    no["target"] = {**alvo, "fallback_image": str(Path(pasta) / img)}
            else:
                destinos[chave] = (no.pop("next", None),)
            nos[chave] = no
        if any(
            d is not None and (not isinstance(d, str) or d not in nos)
            for ds in destinos.values()
            for d in ds
        ):
            raise ValueError("Destino de ação inexistente.")
        # Processar os sucessores primeiro para encontrar a continuação comum.
        try:
            ordem = list(TopologicalSorter(destinos).static_order())
        except CycleError as exc:
            raise ValueError("Ciclo no fluxo. Use Para cada para repetir.") from exc
        caminhos = {None: [None]}
        for chave in ordem:
            if chave is None:
                continue
            ds = destinos[chave]
            comum = caminhos[ds[0]]
            if len(ds) == 2:
                outro = set(caminhos[ds[1]])
                comum = [n for n in comum if n in outro]
            caminhos[chave] = [chave, *comum]
        usados = set()

        def montar(atual, fim, profundidade):
            if profundidade > MAX_NIVEL:
                raise ValueError("Muitos níveis de espera.")
            resultado = []
            while atual != fim:
                if atual in usados:
                    raise ValueError(
                        "Os ramos precisam se reunir em uma continuação comum."
                    )
                usados.add(atual)
                no = nos[atual]
                proximo = caminhos[atual][1]
                if no.get("tipo") == ESPERA:
                    for k, dest in zip(RAMOS[ESPERA], destinos[atual]):
                        no[k] = montar(dest, proximo, profundidade + 1)
                    resultado.append(no)
                else:
                    resultado.append(interno(no))
                atual = proximo
            return resultado

        resultado = montar(next(iter(nos)), None, nivel)
        if len(usados) != len(nos):
            raise ValueError("Há ações sem ligação com o primeiro passo.")
        return resultado

    return lista(passos, 0)
