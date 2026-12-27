# Instalação experimental · 0.24 prévia 7

**Para trocar os atalhos antigos**, use o [instalador da prévia 7](https://github.com/luizslrn/Unisul-RPA/releases/tag/v0.24-preview.7) para o seu sistema. O gerenciador do Studio atualiza o conteúdo do ZIP. Só o instalador registra os novos atalhos e inclui os executáveis gráficos do Windows.

Antes da troca, desative a abertura no login nas preferências do Robot e escolha **Sair** na bandeja. Feche o Studio e guarde uma cópia dos fluxos e planilhas. Abra a nova instalação com a mesma conta e reative a preferência, se desejar. Se tinha fixado o atalho antigo na barra de tarefas, desafixe e fixe o novo.

**Primeira instalação** — veja os anexos da [prévia 7](https://github.com/luizslrn/Unisul-RPA/releases/tag/v0.24-preview.7). Use somente o pacote oficial para o seu sistema. Os instaladores são experimentais e não têm assinatura de produção. O ZIP portátil continua disponível. A primeira abertura precisa de internet para preparar as bibliotecas Python, os navegadores e o leitor de PDF. Aguarde o término no primeiro aplicativo antes de iniciar o segundo.

## Windows x64

Execute o instalador de extensão .exe em uma pasta nova. Ele cria atalhos para Unisul Studio e Unisul Robot no menu Iniciar e, opcionalmente, na área de trabalho. O assistente oferece o Python 3.12 e o Tesseract via WinGet quando não detecta o inicializador py ou o OCR. Se já tiver os programas, pode desmarcar as opções. A instalação do OCR pode solicitar elevação. Para reconhecer textos em português, confira se o idioma por está instalado.

Se o computador não tiver WinGet ou já tiver uma versão incompatível do Python, siga o [guia do Windows](manual.md#windows). Para remover o programa, use Aplicativos instalados. O desinstalador preserva arquivos pessoais, exemplos e o ambiente Python local.

### Janelas e diagnóstico

Os atalhos abrem `Unisul.Studio.exe` e `Unisul.Robot.exe`. Cada um carrega o CPython no próprio processo. O preparo inicial exibe uma pequena janela se demorar. O processo de uma tarefa do Robot e outros auxiliares ainda podem aparecer como Python. Os logs locais de abertura ficam em `%LOCALAPPDATA%\Unisul RPA\Logs`. Confira o conteúdo antes de compartilhá-lo. Para diagnóstico manual, use `iniciar.bat` ou `iniciar.bat --robot`.

Para compilar, extraia o ZIP e defina `UNISUL_FONTE` com o caminho absoluto de Unisul-RPA e `UNISUL_VERSAO` como `0.24-pre.7`. Em PowerShell, execute `./instalador/windows/compilar.ps1` com MSVC x64 e Windows SDK instalados. Em seguida compile `instalador/windows/unisul.iss` com Inno Setup 6. Para gerar novamente os ícones a partir dos SVGs, execute `python instalador/windows/icones.py` com PySide6.

## Lubuntu e Ubuntu x86-64 com X11

Abra o .deb no instalador de pacotes e confirme a instalação. Se preferir o terminal, na pasta de download execute `sudo apt install ./Unisul-RPA-0.24-pre.7-amd64.deb`. É necessário que os repositórios do sistema forneçam as dependências do pacote. Abra **Unisul Studio** ou **Unisul Robot** pelo menu de aplicativos, usando sua conta normal.

Os atalhos abrem sem terminal. Consulte o log de preparação em `$XDG_DATA_HOME/unisul-rpa/inicio.log` ou, por padrão, em `~/.local/share/unisul-rpa/inicio.log`.

O pacote fornece atalhos e o ZIP em /usr/share/unisul-rpa. A primeira abertura prepara uma cópia individual em `$XDG_DATA_HOME/unisul-rpa/0.24-pre.7`, normalmente em `~/.local/share/unisul-rpa/0.24-pre.7`. É nessa cópia que o gerenciador do Studio aplica as atualizações. A remoção pelo instalador do sistema ou por `sudo apt remove unisul-rpa` retira o pacote e os atalhos, preservando a cópia individual.

## Antes de remover ou trocar de instalação

Desative a abertura automática em **Robot → Preferências**. Encerre o Robot e o Studio, confira onde estão os JSONs e planilhas e faça backup. Os cadastros e o histórico ficam nos dados locais do usuário. Não mantenha duas versões executando automações ao mesmo tempo.

## Novidades do Studio

![Controles nas bordas internas dos dois painéis](imagens/paineis-024.png)

Clique na seta junto a **Projeto** ou **Propriedades** para recolher aquele painel. Para reabrir, use a seta correspondente na linha das abas do fluxo. **F11** alterna os dois painéis. O menu de organização continua disponível para restaurar as larguras.
