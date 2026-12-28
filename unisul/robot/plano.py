"""Lê o mesmo JSON do Studio e identifica os recursos de cada ramo ativo."""

import json
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from unisul.dados.celulas import Tabela, conferir_colunas
from unisul.dados.notas import Lote
from unisul.dados.operacoes import ARQUIVOS
from unisul.motor.contrato import desserializar
from unisul.motor.fluxo import ativos, ler, validar
from unisul.motor.logica import CELULAS, RAMOS, iterar, por_linha
from unisul.studio.edicao import aplicar_preferencias

LOCAIS = {
    "app",
    "window",
    "scope",
    "scroll",
    "click",
    "ocr",
    "key",
    "select",
    "exists",
    "until",
    "nfe",
    "message",
    "input",
}
ALVOS = {
    "fill",
    "smart",
    "choose",
    "hover",
    "table",
    "drag",
    "check_value",
    "attribute",
    "get_text",
    "wait_element",
}


def usa_tela(passos, web=False):
    for p in passos:
        tipo = p["tipo"]
        if (
            tipo in LOCAIS
            or p.get("capturar")
            or (not web and (tipo in ALVOS or p.get("depois", "Nenhuma") != "Nenhuma"))
        ):
            return True
        if any(usa_tela(p[k], web or tipo == "browser") for k in RAMOS.get(tipo, ())):
            return True
    return False


@dataclass
class Plano:
    nome: str
    assinatura: str
    passos: list
    todos: bool
    teste: bool
    planilha: Path | None
    pasta: Path | None
    tipos: set
    tela: bool

    @property
    def modo(self):
        if self.tela:
            return "Área de trabalho"
        return "Web em segundo plano" if "browser" in self.tipos else "Segundo plano"

    @property
    def riscos(self):
        avisos = []
        if self.tela:
            avisos.append(
                "Requer sessão gráfica desbloqueada. Pode controlar mouse, teclado e área de transferência."
            )
        if "browser" in self.tipos or "http" in self.tipos:
            avisos.append("Pode enviar dados a serviços externos.")
        if "nfe" in self.tipos:
            avisos.append(
                "Pode confirmar documentos no ERP e atualizar Registro. Confira o lote."
            )
        if self.teste:
            avisos.append("Modo de teste. As gravações de células serão simuladas.")
        elif "write_cell" in self.tipos:
            avisos.append("Pode gravar alterações na planilha.")
        if self.tipos & {"move_file", "rename_file", "copy_file", "write_range", "new_book", "web_download"}:
            avisos.append("Pode alterar arquivos na pasta de trabalho.")
        if any(p.get("capturar") for p in iterar(self.passos)):
            avisos.append("Pode salvar capturas locais da tela em caso de erro.")
        return avisos

    def dados(self):
        lote = tabela = None
        if "nfe" in self.tipos:
            lote = Lote(self.planilha)
            dados = lote.dados
        elif self.tipos.intersection(CELULAS):
            tabela = Tabela(self.planilha, simular=self.teste)
            tabela.preparar(self.passos)
            dados = tabela.dados
        else:
            dados = ler(self.planilha) if self.planilha else [{}]
        if por_linha(self.passos) and not dados:
            raise ValueError("A planilha não tem registros.")
        conferir_colunas(self.passos, dados)
        return (
            (dados if self.todos or por_linha(self.passos) else dados[:1]) or [{}],
            lote,
            tabela,
        )


def carregar(arquivo, planilha=None, pasta=None, assinatura=None):
    caminho = Path(arquivo).resolve(strict=True)
    raw = caminho.read_bytes()
    resumo = sha256(raw).hexdigest()
    d = json.loads(raw.decode("utf-8-sig"))
    if (
        not isinstance(d, dict)
        or d.get("versao") not in (1, 2, 3)
        or not isinstance(d.get("nome"), str)
        or any(type(d.get(k)) is not bool for k in ("todos", "teste"))
    ):
        raise ValueError("Arquivo de fluxo incompatível.")
    passos = desserializar(d["passos"], caminho.parent)
    validar(passos, False)
    aplicar_preferencias(passos, d.get("editor"))
    from unisul.motor.projetos import projeto
    passos, resumo = projeto(ativos(passos), caminho, resumo)
    if assinatura and resumo != assinatura:
        raise ValueError("O fluxo mudou. Revise o JSON e salve o cadastro novamente.")
    passos = validar(passos)
    tipos = {p["tipo"] for p in iterar(passos)}
    from unisul.motor.expressoes import usa_arquivo
    if any(usa_arquivo(p) for p in iterar(passos)):
        tipos.add("file_exists")
    tela = usa_tela(passos)
    if d["teste"] and (tela or tipos & {"http", "browser", *ARQUIVOS}):
        raise ValueError(
            "Este fluxo usa o formulário de teste. Execute no Studio ou revise o fluxo antes de desativar o teste."
        )
    arq = planilha or d.get("planilha")
    if arq:
        arq = (caminho.parent / Path(arq)).resolve()
    if por_linha(passos) and not arq:
        raise ValueError("Escolha uma planilha CSV ou XLSX.")
    base = Path(pasta).resolve() if pasta else None
    if tipos & ARQUIVOS and (not base or not base.is_dir()):
        raise ValueError(
            "Indique uma pasta de trabalho existente para as ações de arquivo."
        )
    return Plano(
        d["nome"], resumo, passos, d["todos"], d["teste"], arq, base, tipos, tela
    )
