"""Leitor AT-SPI2 isolado. Executado com o Python do sistema no Linux."""

import json
import sys

ROOT = ("org.a11y.atspi.Registry", "/org/a11y/atspi/accessible/root")
PREFIXO = "org.a11y.atspi."
PROPRIEDADES = "org.freedesktop.DBus.Properties"


def parte_visivel(caixa, limite):
    """O Firefox pode expor a caixa inteira de um item só parcialmente visível."""
    if limite is None:
        return caixa
    x, y, w, h = caixa
    a, b, l, t = limite
    esquerda, topo = max(a, x), max(b, y)
    return (esquerda, topo, min(a + l, x + w) - esquerda, min(b + t, y + h) - topo)


def ler(pid, consulta=None):
    from gi.repository import Gio, GLib

    sessao = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    endereco = sessao.call_sync(
        "org.a11y.Bus",
        "/org/a11y/bus",
        "org.a11y.Bus",
        "GetAddress",
        None,
        None,
        0,
        1200,
        None,
    ).unpack()[0]
    flags = Gio.DBusConnectionFlags
    bus = Gio.DBusConnection.new_for_address_sync(
        endereco, flags.AUTHENTICATION_CLIENT | flags.MESSAGE_BUS_CONNECTION, None, None
    )

    def chamar(ref, metodo, interface=PREFIXO + "Accessible", args=None):
        return bus.call_sync(
            *ref, interface, metodo, args, None, 0, 900, None
        ).unpack()[0]

    def propriedade(ref, nome):
        return chamar(
            ref,
            "Get",
            PROPRIEDADES,
            GLib.Variant("(ss)", (PREFIXO + "Accessible", nome)),
        )

    # Só a janela ativa do processo indicado. Não consultar valores de campos.
    janelas = []
    for app in chamar(ROOT, "GetChildren"):
        try:
            dono = chamar(
                ("org.freedesktop.DBus", "/org/freedesktop/DBus"),
                "GetConnectionUnixProcessID",
                "org.freedesktop.DBus",
                GLib.Variant("(s)", (app[0],)),
            )
            if dono != pid:
                continue
            for janela in chamar(app, "GetChildren"):
                if chamar(janela, "GetState")[0] & (1 << 1):
                    janelas.append((app, janela))
        except GLib.Error:
            continue
    if len(janelas) != 1:
        return {}
    app, topo = janelas[0]
    if consulta:
        alvo = tuple(consulta["alvo"]["ref"])

        def contem(x, y):
            atual = topo
            vistos = set()
            # Alguns aplicativos retornam o filho direto, outros o descendente final.
            while atual and atual not in vistos and len(vistos) < 48:
                if atual == alvo:
                    return True
                vistos.add(atual)
                filho = chamar(
                    atual,
                    "GetAccessibleAtPoint",
                    PREFIXO + "Component",
                    GLib.Variant("(iiu)", (x, y, 0)),
                )
                if not filho[0] or filho[1].endswith("/null"):
                    break
                atual = filho
            # Um ícone ou texto dentro de um link também recebe o clique.
            while atual and atual != topo and len(vistos) < 64:
                if atual == alvo:
                    return True
                pai = propriedade(atual, "Parent")
                if not pai[0] or pai in vistos or pai[1].endswith("/null"):
                    break
                vistos.add(pai)
                atual = pai
            return False

        return {"livre": all(contem(x, y) for x, y in consulta["pontos"])}
    itens = []
    vistos = set()
    pilha = [(topo, None)]
    while pilha:
        ref, limite = pilha.pop()
        if ref in vistos:
            continue
        vistos.add(ref)
        if len(vistos) > 2500:
            return {
                "erro": "Árvore muito grande. Use o modo Visual com uma área delimitada."
            }
        estado = chamar(ref, "GetState")[0]
        # ATSPI_STATE_SHOWING e VISIBLE. Ignore controles fora da tela.
        visivel = estado & (1 << 25) and estado & (1 << 30)
        papel = chamar(ref, "GetRoleName")
        if not visivel and papel in (
            "menu",
            "document web",
            "page tab list",
            "tool bar",
            "dialog",
        ):
            continue
        if papel in ("password text", "password"):
            continue
        box = None
        if (
            visivel
            and papel
            in (
                "scroll pane",
                "viewport",
                "list",
                "list box",
                "landmark",
                "section",
                "panel",
                "document web",
                "table",
            )
            and PREFIXO + "Component" in chamar(ref, "GetInterfaces")
        ):
            box = chamar(
                ref, "GetExtents", PREFIXO + "Component", GLib.Variant("(u)", (0,))
            )
            if min(box[2:]) > 0:
                limite = parte_visivel(box, limite)
        if (
            visivel
            and ref != topo
            and papel
            not in (
                "filler",
                "scroll pane",
                "document web",
                "frame",
                "root pane",
                "tool bar",
                "application",
            )
        ):
            nome = propriedade(ref, "Name")
            attrs = chamar(ref, "GetAttributes")
            ident = attrs.get("id", "")
            if (nome or ident) and PREFIXO + "Component" in chamar(
                ref, "GetInterfaces"
            ):
                box = box or chamar(
                    ref, "GetExtents", PREFIXO + "Component", GLib.Variant("(u)", (0,))
                )
                recorte = parte_visivel(box, limite)
                if (
                    min(box[2:]) > 0
                    and recorte[2] >= min(12, box[2])
                    and recorte[3] >= min(12, box[3])
                ):
                    itens.append(
                        dict(
                            ref=ref,
                            texto=nome,
                            papel=papel,
                            identificador=ident,
                            caixa=recorte,
                            ativo=bool(estado & (1 << 8)),
                        )
                    )
        if propriedade(ref, "ChildCount") > 0:
            pilha.extend(
                (filho, limite) for filho in reversed(chamar(ref, "GetChildren"))
            )
    return dict(aplicativo=propriedade(app, "Name"), itens=itens)


if __name__ == "__main__":
    try:
        consulta = json.load(sys.stdin) if sys.argv[-1] == "--ponto" else None
        print(json.dumps(ler(int(sys.argv[1]), consulta)))
    except ImportError:
        print(
            json.dumps(
                {"erro": "Instale python3-gi e at-spi2-core para ler a estrutura."}
            )
        )
    except Exception:
        print(
            json.dumps(
                {
                    "erro": "Consulta AT-SPI indisponível ou incompleta. Confira a acessibilidade e o foco da janela."
                }
            )
        )
