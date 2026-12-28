// Executado somente durante a indicação no navegador de edição.
() => {
  const key = Symbol.for("unisul.indicar");
  if (window[key]) window[key].cancelar();
  const state = window[key] = {status: "aguardando"};
  const frame = document.createElement("div");
  frame.setAttribute("aria-hidden", "true");
  frame.style.cssText = "display:none;pointer-events:none;position:fixed;z-index:2147483647;outline:3px solid #df1128;background:rgba(223,17,40,.08);box-sizing:border-box";
  const tip = document.createElement("div");
  tip.style.cssText = "position:fixed;pointer-events:none;z-index:2147483647;padding:7px 10px;border-radius:3px;color:white;background:#18181b;font:13px sans-serif;top:8px;left:8px";
  tip.textContent = "Unisul RPA   •   Clique para indicar   ·   Esc para cancelar";
  document.documentElement.append(frame,tip);
  const shield = document.createElement("div");
  shield.style.cssText = "position:fixed;inset:0;z-index:2147483647;cursor:crosshair;background:transparent";
  document.documentElement.append(shield);
  const listeners=[];
  const listen = (name,fn) => { listeners.push([name,fn]); window.addEventListener(name,fn,{capture:true,passive:false}); };
  function stop(e) { e.preventDefault(); e.stopImmediatePropagation(); }
  function finish(status) {
    for(const [name,fn] of listeners) window.removeEventListener(name,fn,true);
    shield.remove(); frame.remove(); tip.remove(); state.status=status;
  }
  state.cancelar = () => finish("cancelado");
  function target(e) {
    let item=document.elementsFromPoint(e.clientX,e.clientY).find(n=>n!==shield && n!==tip && n!==frame);
    while (item?.shadowRoot) { const interno=item.shadowRoot.elementFromPoint(e.clientX,e.clientY); if(!interno || interno===item) break; item=interno; }
    if (!(item instanceof Element)) return null;
    const label=item.closest("label");
    if (label && label.control && !item.closest("button,a")) return label.control;
    return item.closest('button,a[href],input,select,textarea,[role="button"],[role="link"],[contenteditable="true"]') || item;
  }
  listen("pointermove", e => {
    const item=target(e);
    if (!item) return;
    const b=item.getBoundingClientRect();
    Object.assign(frame.style,{display:"block",left:b.left+"px",top:b.top+"px",width:b.width+"px",height:b.height+"px"});
    tip.style.top=e.clientY<60?"auto":"8px";
    tip.style.bottom=e.clientY<60?"8px":"auto";
  });
  for (const event of ["pointerdown","pointerup","mousedown","mouseup","auxclick","contextmenu","submit","dblclick"]) listen(event,stop);
  listen("keydown", e=>{ if(e.key==="Escape"){ stop(e); state.cancelar(); } else if(e.key==="Enter" || e.key===" ") stop(e); });
  listen("click", e=>{
    stop(e);
    const item=target(e);
    if (!item || !e.isTrusted) return;
    state.item=item;
    finish("indicado");
  });
}
