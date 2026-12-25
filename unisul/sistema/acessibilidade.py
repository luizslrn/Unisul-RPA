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


def via_pyatspi(pid, api):
    """Cada processo lê uma única fotografia da janela, sem cache entre sondagens."""
    janelas = []
    for app in api.Registry.getDesktop(0):
        try:
            if app.get_process_id() == pid:
                for w in app:
                    if w.getState().contains(api.STATE_ACTIVE):
                        janelas.append((app, w))
        except Exception:
            continue  # Outro aplicativo pode ter fechado.
    if len(janelas) != 1:
        return {}
    app, topo = janelas[0]
    itens = []
    pilha = list(topo)
    total = 0
    while pilha:
        obj = pilha.pop()
        total += 1
        if total > 2500:
            raise ValueError("Árvore muito grande.")
        try:
            st = obj.getState()
            if st.contains(api.STATE_DEFUNCT):
                continue
            papel = obj.getRoleName()
            if papel in ("password text", "password"):
                continue
            pilha.extend(obj)
            nome = obj.name or ""
            ident = (obj.get_attributes() or {}).get("id", "")
            if not (nome or ident):
                continue
            visivel = st.contains(api.STATE_SHOWING) and st.contains(api.STATE_VISIBLE)
            ativo = st.contains(api.STATE_ENABLED)
        except Exception as exc:
            # Uma árvore incompleta não comprova que o elemento desapareceu.
            raise RuntimeError("Elemento removido durante a inspeção.") from exc
        try:
            r = obj.queryComponent().getExtents(api.DESKTOP_COORDS)
            caixa = (r.x, r.y, r.width, r.height)
        except Exception:
            # Wayland e controles sem Component podem não expor a posição.
            caixa = (0, 0, 0, 0)
        itens.append(
            dict(
                texto=nome,
                identificador=ident,
                papel=papel,
                caixa=caixa,
                ativo=ativo,
                visivel=bool(visivel and min(caixa[2:]) > 0),
            )
        )
    return dict(aplicativo=app.name or "", itens=itens)


def inspecionar(pid):
    try:
        import pyatspi
    except ImportError:
        # Compatibilidade com instalações 0.9 que têm somente Gio e AT-SPI2.
        return ler(pid, inspecao=True)
    return via_pyatspi(pid, pyatspi)


def ler(pid, consulta=None, inspecao=False):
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

        res = {"livre": all(contem(x, y) for x, y in consulta["pontos"])}
        if (
            res["livre"]
            and consulta.get("ler")
            and chamar(alvo, "GetRoleName") not in ("password text", "password")
        ):
            try:
                res["valor"] = chamar(
                    alvo, "GetText", PREFIXO + "Text", GLib.Variant("(ii)", (0, 65536))
                )
            except GLib.Error:
                pass
        return res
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
        if (
            not inspecao
            and not visivel
            and papel
            in (
                "menu",
                "document web",
                "page tab list",
                "tool bar",
                "dialog",
            )
        ):
            continue
        if papel in ("password text", "password"):
            continue
        if inspecao:
            if ref != topo:
                nome = propriedade(ref, "Name")
                ident = chamar(ref, "GetAttributes").get("id", "")
                if nome or ident:
                    try:
                        caixa = chamar(
                            ref,
                            "GetExtents",
                            PREFIXO + "Component",
                            GLib.Variant("(u)", (0,)),
                        )
                    except GLib.Error:
                        caixa = (0, 0, 0, 0)
                    itens.append(
                        dict(
                            texto=nome,
                            identificador=ident,
                            papel=papel,
                            caixa=caixa,
                            ativo=bool(estado & (1 << 8)),
                            visivel=bool(visivel and min(caixa[2:]) > 0),
                        )
                    )
            pilha.extend((f, None) for f in chamar(ref, "GetChildren"))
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
        pid = int(sys.argv[1])
        print(
            json.dumps(
                inspecionar(pid) if sys.argv[-1] == "--estado" else ler(pid, consulta)
            )
        )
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
