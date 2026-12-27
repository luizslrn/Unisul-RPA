"""Expande rotinas locais antes da análise de recursos e da execução."""
from hashlib import sha256
import json
from pathlib import Path

from unisul.dados.operacoes import resolver


def vinculos(texto):
    pares = {}
    if texto.strip():
        for trecho in texto.split(","):
            lados = [x.strip() for x in trecho.split("=")]
            if (len(lados) != 2 or not all(x.isidentifier() for x in lados)
                    or lados[0] in pares or lados[1] in pares.values()):
                raise ValueError("Use pares únicos no formato interna=externa, separados por vírgula.")
            pares[lados[0]] = lados[1]
    return pares


def projeto(passos, arquivo, resumo=""):
    from unisul.motor.contrato import desserializar
    from unisul.motor.fluxo import ativos, validar
    from unisul.motor.logica import RAMOS, por_linha
    from unisul.studio.edicao import aplicar_preferencias
    raiz = Path(arquivo).resolve() if arquivo else None
    restantes = 500
    tamanho = 0

    def montar(bloco, pilha):
        nonlocal resumo, restantes, tamanho
        saida = []
        for p in bloco:
            restantes -= 1
            if restantes < 0:
                raise ValueError("Limite de 500 passos no projeto expandido.")
            if p["tipo"] != "invoke":
                if RAMOS.get(p["tipo"]):
                    from copy import copy
                    p = copy(p)
                    for k in RAMOS[p["tipo"]]:
                        p[k] = montar(p[k], pilha)
                saida.append(p)
                continue
            if not raiz:
                raise ValueError("Salve o fluxo principal antes de chamar um arquivo.")
            arq = resolver(pilha[-1].parent, p["caminho"])
            if arq.suffix.lower() != ".json" or not arq.is_file():
                raise ValueError("Selecione uma rotina JSON existente na pasta do projeto.")
            if arq in pilha or len(pilha) > 8:
                raise ValueError("Chamada circular ou mais de oito chamadas aninhadas.")
            tamanho += arq.stat().st_size
            if tamanho > 16_000_000:
                raise ValueError("As rotinas excedem 16 MB.")
            raw = arq.read_bytes()
            resumo = sha256(resumo.encode("ascii") + sha256(raw).digest()).hexdigest()
            d = json.loads(raw.decode("utf-8-sig"))
            if (not isinstance(d, dict) or d.get("versao") not in (1, 2, 3)
                    or not isinstance(d.get("passos"), list) or d.get("planilha")
                    or d.get("todos") or d.get("teste")):
                raise ValueError("A rotina deve ser um fluxo sem planilha, teste ou repetição global.")
            filhos = desserializar(d["passos"], arq.parent)
            validar(filhos, False)
            aplicar_preferencias(filhos, d.get("editor"))
            filhos = ativos(filhos)
            if not filhos or por_linha(filhos):
                raise ValueError("A rotina precisa de ações e deve receber dados por entradas.")
            vinculos(p["entradas"])
            vinculos(p["saidas"])
            saida.append(dict(tipo="subflow", titulo=arq.stem, isolado=True,
                              entradas=p["entradas"], saidas=p["saidas"], externo=True,
                              passos=montar(filhos, pilha + [arq])))
        return saida
    return montar(passos, [raiz]), resumo
