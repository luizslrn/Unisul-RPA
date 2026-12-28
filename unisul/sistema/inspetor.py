"""Indicação em sessão Playwright isolada. O documento nunca recebe o clique do robô."""

from pathlib import Path
import re
import unicodedata

from PySide6.QtGui import QImage
from unisul.sistema.inteligente import recorte
from unisul.sistema.estrutura_web import localizar_em, arvore
from unisul.sistema.web import Navegador, SemCorrespondencia

INICIAR = Path(__file__).with_suffix(".js").read_text(encoding="utf-8")
ESTADO = "window[Symbol.for('unisul.indicar')]"
ATRIBUTOS = (
    "data-testid",
    "data-test",
    "data-qa",
    "data-cy",
    "formcontrolname",
    "ng-reflect-name",
    "aria-label",
    "placeholder",
    "id",
    "name",
    "title",
    "alt",
)
LER = r"""(e, atributos) => {
 const tag=e.localName, rotulo=e.labels?.[0] || e.parentElement?.querySelector(':scope > label');
 const texto = n => n && !n.querySelector('input,textarea,select,[contenteditable]') ?
   (n.textContent || '').replace(/\s+/g,' ').trim().slice(0,140) : '';
 const campo = e.matches('input,textarea,select') || e.isContentEditable;
 const botao = e.matches('input[type=submit],input[type=button],input[type=reset]');
 return {
   pai:(()=>{for(let a=e.parentElement;a;a=a.parentElement) {
       for(const k of ['data-testid','data-qa','id','name']) {
         const v=a.getAttribute(k);
         if(v && v.length<90 && !/\d{4}|[a-f0-9]{8}-/i.test(v))
           return [a.localName,k,v];
       }
     } return null;})(),
   tag, attrs:Object.fromEntries(atributos.map(k=>[k,e.getAttribute(k)])),
   ancora:texto(rotulo), vinculo:!!(rotulo && rotulo.htmlFor && rotulo.control===e),
   texto:campo?'':texto(e), botao:botao?e.getAttribute('value'):'',
   foto:(botao || e.matches('button,a[href],[role="button"]')) && !e.querySelector('input,textarea,select,[contenteditable]') &&
         !e.closest('[contenteditable]') && e.offsetWidth<=480 && e.offsetHeight<=240
 };
}"""


def literal(s):
    if "'" not in s:
        return "'" + s + "'"
    if '"' not in s:
        return '"' + s + '"'
    return "concat(" + ', "\'", '.join("'" + p + "'" for p in s.split("'")) + ")"


def css(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def dinamico(k, v, attrs):
    if k not in ("name", "id"):
        return False
    return bool(
        re.search(
            r"\d{3,}|[0-9a-f]{8,}|(?:^|[-_:])\d+$|^(:r|ember|mat-|react-|ng-)", v, re.I
        )
        or (
            attrs.get("name") == attrs.get("id")
            and re.fullmatch(r"[a-zA-Z0-9]{4,8}", v)
            and (
                any(c.isupper() or c.isdigit() for c in v)
                or attrs.get("ng-reflect-name")
            )
        )
    )


def sugerir(info):
    tag = info["tag"]
    if not re.fullmatch("[a-z][a-z0-9-]*", tag):
        raise ValueError("Indique um campo ou botão HTML.")
    attrs = info["attrs"]
    saida = []
    avisos = []

    def incluir(origem, seletor, motivo):
        saida.append(dict(origem=origem, seletor=seletor, motivo=motivo))

    for k in ATRIBUTOS:
        v = attrs.get(k)
        if not v or not v.strip() or len(v) > 140 or not v.isprintable():
            continue
        if dinamico(k, v, attrs):
            avisos.append(k)
            continue
        incluir("CSS", tag + "[" + k + "=" + css(v) + "]", "Atributo " + k)
    if info.get("botao"):
        incluir("CSS", tag + "[value=" + css(info["botao"]) + "]", "Texto do botão")
    if info.get("ancora"):
        rotulo = "//label[normalize-space(.)=" + literal(info["ancora"]) + "]"
        if info["vinculo"]:
            incluir("XPath", f"//{tag}[@id={rotulo}/@for]", "Âncora • rótulo associado")
        incluir("XPath", rotulo + "/..//" + tag, "Âncora • mesmo grupo")
    if info.get("texto"):
        incluir(
            "XPath",
            "//" + tag + "[normalize-space(.)=" + literal(info["texto"]) + "]",
            "Texto visível",
        )
    if info.get("pai"):
        ancestral, chave, valor = info["pai"]
        if re.fullmatch("[a-z][a-z0-9-]*", ancestral) and chave in ATRIBUTOS:
            incluir("CSS", f"{ancestral}[{chave}={css(valor)}] {tag}", "Hierarquia • contêiner")
    if saida and saida[0]["origem"] == "CSS":
        k = saida[0]["motivo"].removeprefix("Atributo ")
        if k in ATRIBUTOS:
            incluir(
                "XPath", f"//{tag}[@{k}={literal(attrs[k])}]", "Mesmo atributo em XPath"
            )
    return [p for p in saida if len(p["seletor"]) <= 4096], avisos


def nome_sugerido(d):
    valor = (
        d.get("ancora")
        or d.get("botao")
        or d.get("texto")
        or next((d["attrs"][a] for a in ATRIBUTOS if d["attrs"].get(a)), d["tag"])
    )
    s = unicodedata.normalize("NFKD", valor).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:45] or "alvo"


def conferir(page, itens, indicado=None):
    resultados = []
    referencia = indicado
    for p in itens:
        try:
            alvo = localizar_em(page, p)
            n = alvo.count()
            if n != 1:
                estado = "Ausente" if n == 0 else f"{n} alvos"
            elif not alvo.is_visible():
                estado = "Oculto"
            elif referencia is not None and not alvo.evaluate(
                "(e,r)=>e===r", referencia, timeout=1200
            ):
                estado = "Outro alvo"
            else:
                estado = "Único"
                if referencia is None:
                    referencia = alvo.element_handle(timeout=1200)
        except Exception:
            estado = "Inválido"
        resultados.append(estado)
    return resultados


class Inspetor(Navegador):
    def explorar(self):
        return arvore(self.page)

    def iniciar(self):
        self.page.bring_to_front()
        self.page.evaluate(INICIAR)

    def ler_indicacao(self):
        status = self.page.evaluate("()=>" + ESTADO + "?.status")
        if status == "aguardando":
            return None
        if status != "indicado":
            return False
        if getattr(self, "indicado", None) is not None:
            self.indicado.dispose()
        alvo = self.page.evaluate_handle("()=>" + ESTADO + ".item").as_element()
        self.page.evaluate("()=>delete " + ESTADO)
        info = alvo.evaluate(LER, list(ATRIBUTOS))
        sugestoes, avisos = sugerir(info)
        estados = conferir(self.page, sugestoes, alvo)
        validos = [p for p, s in zip(sugestoes, estados) if s == "Único"][:6]
        self.indicado = alvo
        foto = None
        if info["foto"]:
            try:
                img = QImage.fromData(alvo.screenshot(scale="css", timeout=1800))
                foto = recorte(img)
            except Exception:
                pass
        return dict(
            nome=nome_sugerido(info),
            tag=info["tag"],
            avisos=avisos,
            itens=validos,
            imagem=foto,
        )

    def destacar(self, itens):
        # Aplica as mesmas regras de prioridade, ambiguidade e visibilidade do executor.
        for n, item in enumerate(itens, 1):
            try:
                alvo = self.localizar(item)
            except SemCorrespondencia:
                continue
            if conferir(self.page, [item], getattr(self, "indicado", None)) != [
                "Único"
            ]:
                raise ValueError(
                    "O seletor identifica outro alvo. Confira a indicação."
                )
            self.page.bring_to_front()
            alvo.scroll_into_view_if_needed(timeout=1800)
            alvo.evaluate(
                """el => {
                el.animate([{outline:'3px solid #D71928',outlineOffset:'3px'},
                            {outline:'3px solid #D71928',outlineOffset:'3px'}],2500);
            }""",
                timeout=1800,
            )
            return n
        raise SemCorrespondencia("Elemento web ausente.")

    def testar(self, itens, recarregar=False):
        if recarregar:
            self.indicado = None
            self.page.reload(wait_until="domcontentloaded")
            for p in itens:
                try:
                    localizar_em(self.page, p).first.wait_for(timeout=3500)
                    break
                except Exception:
                    continue
        return conferir(self.page, itens, getattr(self, "indicado", None))

    def cancelar(self):
        self.page.evaluate("()=>" + ESTADO + "?.cancelar()")
