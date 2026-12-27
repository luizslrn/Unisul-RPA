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
