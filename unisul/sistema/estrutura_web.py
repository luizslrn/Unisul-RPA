"""Resolução por quadros, contêiner e âncoras compartilhada pelo inspetor e pelo Robot."""

from unisul.sistema.tela import Ausente


def contexto(page, p):
    raiz = page
    for seletor in p.get("quadros", "").split("|"):
        if not seletor.strip():
            continue
        quadro = raiz.locator("css=" + seletor.strip())
        n = quadro.count()
        if n > 1:
            raise ValueError("Mais de um iframe corresponde ao caminho.")
        if n == 0:
            raise Ausente("Iframe ausente.")
        raiz = quadro.content_frame
    return raiz


def localizar_em(page, item, p=None):
    p = p or item
    raiz = contexto(page, p)
    alvo = item["origem"].lower() + "=" + item["seletor"]
    pai = p.get("recipiente", "").strip()
    ancora = p.get("rotulos", "").strip()
    if not pai and not ancora:
        return raiz.locator(alvo)
    escopo = raiz.locator("css=" + (pai or 'tr,[role="row"]'))
    if ancora:
        for texto in ancora.split("|"):
            if not texto.strip():
                raise ValueError("Âncora de linha vazia.")
            escopo = escopo.filter(has=raiz.get_by_text(texto.strip(), exact=True))
    if escopo.count() > 1:
        raise ValueError("Contêiner ambíguo. Acrescente outra âncora ou refine o CSS.")
    if item["origem"] == "XPath" and not item["seletor"].strip().startswith("."):
        raise ValueError("Use XPath relativo (.//) dentro de um contêiner.")
    return escopo.locator(alvo)


def opcao_customizada(page, alvo, valor, p):
    raiz = contexto(page, p)
    alvo.click()
    ident = alvo.get_attribute("aria-controls") or alvo.get_attribute("aria-owns")
    if ident:
        import json

        raiz = raiz.locator("css=[id=" + json.dumps(ident) + "]")
    opcao = raiz.get_by_role("option", name=valor, exact=True)
    opcao.click()
    # Não repetir o clique após uma falha de confirmação.
    confirmado = alvo.evaluate(
        """(e,t) => {
      const norm = s => (s || '').trim().replace(/\\s+/g, ' ');
      return [e.value, e.innerText, e.getAttribute('aria-valuetext')].some(v=>norm(v)===norm(t));
    }""",
        valor,
    )
    if not confirmado and not (
        opcao.count() == 1 and opcao.get_attribute("aria-selected") == "true"
    ):
        raise ValueError(
            "Opção acionada sem confirmação do valor. Confira o componente."
        )


GRADE = """e => {
 const linhas = e.matches('table') ? Array.from(e.rows) :
      Array.from(e.querySelectorAll('[role=row]'));
 if (linhas.length > 10001) throw Error('Limite de 10 mil linhas');
 return linhas.map(r => Array.from(r.cells || r.querySelectorAll(
   '[role=columnheader],[role=cell],[role=gridcell],[role=rowheader]'), c=>c.innerText.trim()));
}"""


ARVORE = """() => {
 const itens=[];
 function visitar(e, pai, prefixo, profundidade) {
   if(itens.length>=1500 || profundidade>48 || e.matches('script,style,template,noscript,head')) return;
   const tag=e.localName;
   const esc = CSS.escape;
   let pedaco = tag;
   const id = ['data-testid','data-test','name','aria-label','id'].find(a=>{
     const v=e.getAttribute(a);
     return v && v.length<100 && !/\\d{4}|[a-f0-9]{8}-/i.test(v);
   });
   if (id) pedaco += '['+id+'='+esc(e.getAttribute(id))+']';
   const irmaos=e.parentNode?.children;
   let posicional=false;
   if (irmaos && Array.from(irmaos).filter(x=>x.matches(pedaco)).length>1) {
     pedaco += ':nth-child('+(Array.from(irmaos).indexOf(e)+1)+')'; posicional=true;
   }
   const css=prefixo?prefixo+' '+pedaco:pedaco;
   const nome = e.getAttribute('aria-label') || e.getAttribute('placeholder') ||
    (e.matches('button,a,option,label,th,td,[role=option]') && !e.isContentEditable &&
    !e.querySelector('input,textarea,[contenteditable]') ? e.innerText : '');
   const i=itens.length;
   itens.push({pai, tag, nome:(nome||'').trim().slice(0,85), css, sombra:!!e.shadowRoot,
               posicional:css.includes(':nth-child('), visivel:!!e.getClientRects().length});
   for(const filho of e.children) visitar(filho,i,css,profundidade+1);
   if(e.shadowRoot) for(const filho of e.shadowRoot.children) visitar(filho,i,css,profundidade+1);
 }
 visitar(document.documentElement,-1,'',0);
 return itens;
}"""


def arvore(page):
    saida = []

    def visitar(frame, quadros, pai):
        if len(saida) >= 2000 or len(quadros) > 5:
            return
        inicio = len(saida)
        dados = frame.evaluate(ARVORE)[: 2000 - inicio]
        for item in dados:
            item["pai"] = pai if item["pai"] < 0 else inicio + item["pai"]
            item["quadros"] = " | ".join(quadros)
            saida.append(item)
        for j, item in enumerate(dados):
            if item["tag"] in ("iframe", "frame"):
                try:
                    filho = (
                        frame.locator("css=" + item["css"])
                        .element_handle(timeout=750)
                        .content_frame()
                    )
                    if filho:
                        visitar(filho, [*quadros, item["css"]], inicio + j)
                except Exception:
                    continue

    visitar(page.main_frame, [], -1)
    return saida
