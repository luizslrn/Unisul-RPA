"""Recursos distribuídos com o programa, independentes da pasta de trabalho."""

from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EXEMPLOS = RAIZ / "exemplos"
ICONES = RAIZ / "recursos" / "icones"
LABORATORIO = RAIZ / "Laboratorio-NFe"
