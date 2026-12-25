"""Uma consulta à janela ativa. Somente o motor de espera repete a consulta."""

import sys
from abc import ABC, abstractmethod
from dataclasses import dataclass

from unisul.sistema.inteligente import estrutura, janela


@dataclass(frozen=True)
class ElementState:
    found: bool = False
    visible: bool = False
    enabled: bool = False
    rect: tuple[int, int, int, int] = (0, 0, 0, 0)


def papel(valor):
    v = valor.casefold().replace(" ", "").replace("_", "")
    return {
        "hyperlink": "link",
        "pushbutton": "button",
        "edit": "entry",
        "tabitem": "pagetab",
    }.get(v, v)


class OutraJanela(ValueError):
    """A janela consultada não corresponde ao seletor."""


class BaseDriver(ABC):
    platform: str

    @abstractmethod
    def inspect_element(self, selector: dict) -> ElementState:
        """Faz uma leitura sem aguardar o aparecimento do alvo."""

    def _inspect(self, selector, role_key):
        if not (selector.get("name") or selector.get("automation_id")):
            raise ValueError("Indique o nome ou o ID do elemento.")
        info = janela()
        dados = estrutura(info, estado=True)
        if janela()[:2] != info[:2]:
            raise OutraJanela("A janela mudou durante a consulta.")
        if (
            selector.get("app")
            and selector["app"].casefold() != dados["aplicativo"].casefold()
        ):
            raise OutraJanela("O aplicativo indicado não está em primeiro plano.")
        oculto = ElementState()
        for item in dados["itens"]:
            if selector.get("name") and item["texto"] != selector["name"]:
                continue
            if (
                selector.get("automation_id")
                and item["identificador"] != selector["automation_id"]
            ):
                continue
            if selector.get(role_key) and papel(item["papel"]) != papel(
                selector[role_key]
            ):
                continue
            x, y, w, h = item["caixa"]
            visivel = bool(
                item["visivel"] and min(w, h) > 0 and min(x, y) > -2147483648
            )
            estado = ElementState(True, visivel, item["ativo"], (x, y, w, h))
            if visivel:
                return estado
            oculto = estado
        return oculto


class WindowsDriver(BaseDriver):
    platform = "win"

    def inspect_element(self, selector: dict) -> ElementState:
        return self._inspect(selector, "control_type")


class LinuxDriver(BaseDriver):
    platform = "linux"

    def inspect_element(self, selector: dict) -> ElementState:
        return self._inspect(selector, "role")


def driver_atual():
    return WindowsDriver() if sys.platform == "win32" else LinuxDriver()
