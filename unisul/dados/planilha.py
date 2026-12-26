"""Valida a entrada sem converter arquivos ou alterar a planilha original."""

from contextlib import contextmanager
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from zlib import error as ErroCompressao

from openpyxl import load_workbook

ORIENTACAO = (
    "No Calc, pressione Ctrl+Shift+S e escolha Excel 2007–365 (.xlsx) em Tipo. "
    "No Excel, use Salvar como e escolha Pasta de Trabalho do Excel (.xlsx). "
    "Salve com outro nome, feche o editor e importe a cópia. "
    "Mudar só a extensão não converte o arquivo."
)
INCOMPLETO = (
    "O arquivo parece incompleto ou danificado. Baixe ou copie o arquivo inteiro "
    "para uma pasta local e tente novamente. "
)


def conferir_nome(caminho):
    nome = Path(caminho).name
    if nome.startswith(("~$", ".~lock.")):
        raise ValueError(
            "Você selecionou um arquivo temporário do Excel ou Calc. "
            "Feche a planilha e escolha o arquivo original, sem o prefixo ~$ ou .~lock."
        )
    if Path(caminho).suffix.lower() in (".xls", ".ods", ".fods"):
        raise ValueError(
            "Para importar esta planilha, crie uma cópia em XLSX. " + ORIENTACAO
        )


def diagnostico(amostra):
    if not amostra:
        return "O arquivo está vazio (0 bytes). Confira o download ou faça outra exportação."
    if amostra.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return (
            "Este arquivo pode ser um XLS antigo ou uma planilha criptografada com senha de abertura. "
            "O Unisul RPA requer um XLSX sem senha de abertura. " + ORIENTACAO
        )
    if amostra.startswith(b"PK"):
        return INCOMPLETO + ORIENTACAO
    texto = amostra.decode("utf-8-sig", errors="replace").strip().lower()
    if texto.startswith(("<html", "<!doctype html", "<table", "<?xml", "<workbook")):
        return "O conteúdo parece uma página HTML ou uma exportação XML. " + ORIENTACAO
    if "\x00" not in texto and any(sep in texto.partition("\n")[0] for sep in ",;\t"):
        return (
            "O conteúdo parece texto delimitado (CSV). Para leitura simples, exporte como CSV UTF-8. "
            "Para registrar NF-e, use XLSX. " + ORIENTACAO
        )
    return "O conteúdo não corresponde a uma planilha XLSX legível. " + ORIENTACAO


@contextmanager
def primeira_aba(arquivo):
    """Aceita um arquivo binário aberto ou a cópia em memória do lote de NF-e."""
    amostra = arquivo.read(4096)
    arquivo.seek(0)
    try:
        with ZipFile(arquivo) as pacote:
            nomes = set(pacote.namelist())
            if "content.xml" in nomes and "META-INF/manifest.xml" in nomes:
                raise ValueError(
                    "O arquivo parece ser do LibreOffice (ODS). " + ORIENTACAO
                )
            if "[Content_Types].xml" not in nomes:
                raise ValueError(
                    "O arquivo não contém uma pasta de trabalho XLSX compatível. "
                    + ORIENTACAO
                )
            if any(info.flag_bits & 1 for info in pacote.infolist()):
                raise ValueError("Use uma planilha XLSX sem senha de abertura.")
        arquivo.seek(0)
        wb = load_workbook(arquivo, read_only=True, data_only=True, keep_links=False)
        try:
            if not wb.worksheets:
                raise ValueError("A pasta de trabalho não contém uma aba de dados.")
            yield wb.worksheets[0]
        finally:
            wb.close()
    except BadZipFile as erro:
        raise ValueError(diagnostico(amostra)) from erro
    except (KeyError, ErroCompressao, EOFError, SyntaxError) as erro:
        raise ValueError(INCOMPLETO + ORIENTACAO) from erro


@contextmanager
def dados_xlsx(arquivo):
    """Mantém as posições físicas e ignora apenas a margem vazia à direita."""
    with primeira_aba(arquivo) as aba:
        cabecalho = next(aba.values, ())
        largura = len(cabecalho)
        while largura and cabecalho[largura - 1] in (None, ""):
            largura -= 1
        if not largura or largura == len(cabecalho):
            yield aba._worksheet_path, aba.values
            return

        # data_only pode ocultar fórmulas sem resultado em cache. Antes de
        # limitar a leitura, confira a margem também com as fórmulas visíveis.
        arquivo.seek(0)
        original = load_workbook(
            arquivo, read_only=True, data_only=False, keep_links=False
        )
        try:
            margem = original.worksheets[0].iter_rows(
                min_col=largura + 1, values_only=True
            )
            for numero, linha in enumerate(margem, 1):
                if any(v not in (None, "") for v in linha):
                    raise ValueError(
                        f"Coluna sem título com conteúdo na linha {numero}. "
                        "Informe o cabeçalho na primeira linha."
                    )
        finally:
            original.close()
        yield aba._worksheet_path, aba.iter_rows(max_col=largura, values_only=True)
