"""Recursos compartilhados pelas instâncias do mesmo usuário."""

from PySide6.QtCore import QLockFile

from unisul.dados.registros import caminho


def diretorio():
    raiz = caminho().parent.parent / "Robot"
    raiz.mkdir(mode=0o700, parents=True, exist_ok=True)
    return raiz


def bloquear(nome):
    trava = QLockFile(str(diretorio() / (nome + ".lock")))
    trava.setStaleLockTime(0)
    if not trava.tryLock(0):
        raise BlockingIOError(
            "Outra execução está em andamento ou a pasta de dados está indisponível."
        )
    return trava


def precisa_revisao(arquivo, resumo):
    """Consulta opcional após salvar, sem criar nem alterar um cadastro."""
    import json
    import sqlite3
    import os
    from contextlib import closing
    from pathlib import Path

    try:
        base = caminho().parent.parent / "Robot" / "central.sqlite3"
        if not base.is_file():
            return False
        uri = base.as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True, timeout=0.1)) as db:
            for (json_fluxo,) in db.execute("SELECT config FROM fluxos"):
                config = json.loads(json_fluxo)
                if (
                    os.path.normcase(config["arquivo"])
                    == os.path.normcase(Path(arquivo).resolve())
                    and config["assinatura"] != resumo.hex()
                ):
                    return True
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, RuntimeError):
        # A indisponibilidade do Robot não invalida o salvamento do Studio.
        return False
    return False
