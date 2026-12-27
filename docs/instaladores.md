# Instalação experimental · 0.24 estável

A [prévia 0.29](relatorio-029.md) inclui migração opcional para uma pasta sem número de versão.

**Para atualizar**, feche o Studio e use **Sair** no Robot, inclusive na bandeja. Baixe o [instalador da versão 0.24](https://github.com/luizslrn/Unisul-RPA/releases/tag/v0.24) para renovar o programa e seus atalhos. O gerenciador interno continua disponível para atualizar o código na mesma pasta. O ZIP mantém a distribuição portátil.

Não renomeie a pasta de uma instalação existente. Ela poderá continuar com um número antigo para preservar os caminhos dos fluxos e do Python. Confira a versão na janela do Studio. Se já havia várias instalações, elas serão preservadas. Verifique seus fluxos, planilhas, agendamentos e backups antes de decidir se quer remover as antigas. Guarde projetos pessoais fora da pasta do aplicativo. Os arquivos distribuídos com o programa podem ser substituídos.

Quando as dependências continuam compatíveis, a preparação reutiliza o ambiente Python e o cache dos navegadores. Um ambiente ausente, alterado ou incompatível pode exigir internet e instalação de componentes.

**Primeira instalação** — veja os anexos da [versão 0.24](https://github.com/luizslrn/Unisul-RPA/releases/tag/v0.24). Use somente o pacote oficial para o seu sistema. Os instaladores são experimentais e não têm assinatura de produção. O ZIP portátil continua disponível. A primeira abertura precisa de internet para preparar as bibliotecas Python, os navegadores e o leitor de PDF. Aguarde o término no primeiro aplicativo antes de iniciar o segundo.

## Windows x64

Abra o instalador .exe normalmente, com a mesma conta, sem usar **Executar como administrador**. Por padrão, uma instalação nova fica em `%LOCALAPPDATA%\Programs\Unisul RPA\Aplicativo`. O assistente procura a última pasta registrada pelo instalador dessa conta. Se ela ainda existe, ele a atualiza sem trocar o caminho da `.venv`. Confira o destino se mudou de conta ou desinstalou a versão antiga. Ele cria atalhos para Unisul Studio e Unisul Robot no menu Iniciar e, opcionalmente, na área de trabalho. O assistente oferece o Python 3.12 e o Tesseract via WinGet quando não detecta o inicializador py ou o OCR. Se já tiver os programas, pode desmarcar as opções. A instalação do OCR pode solicitar elevação. Para reconhecer textos em português, confira se o idioma por está instalado.

Se o computador não tiver WinGet ou já tiver uma versão incompatível do Python, siga o [guia do Windows](manual.md#windows). Para remover o programa, use Aplicativos instalados. O desinstalador preserva arquivos pessoais, exemplos e o ambiente Python local.

### Se a prévia 7 só abrir como administrador

O aviso “Atualização em andamento” da prévia 7 também podia indicar falta de permissão. Cada instalação usa sua própria pasta `.atualizacoes`. Ela contém arquivos de controle e pode guardar backups. Não exclua essa pasta nem remova arquivos de bloqueio manualmente.

1. Encerre o Robot com **Sair** na bandeja, feche o Studio e aguarde qualquer atualização de fato terminar. Reinicie o Windows e abra a prévia 7 normalmente. Se ela abrir, use **Procurar atualizações → 0.24 estável → Atualizar e reiniciar**.
2. Se o erro persistir, use **Win + R** e abra `%LOCALAPPDATA%\Programs\Unisul RPA\0.24-pre.7`. Se instalou em outro local, confira o destino no atalho. Na pasta `.atualizacoes`, tente criar e excluir um novo documento de texto vazio, sem tocar em arquivos existentes.
3. Se o Windows negar a gravação, em **Propriedades → Segurança** dessa pasta confira a permissão **Modificar** da conta que usa o Studio. Em um computador pessoal, se faltar essa permissão, use **Editar** e permita **Modificar** somente para sua conta nessa pasta. Em máquina administrada, peça ajuda ao suporte. Não mude as permissões do perfil inteiro.
4. Teste de novo sem elevação e use o gerenciador para atualizar na mesma pasta. O nome da pasta e a versão registrada pelo instalador podem continuar indicando a prévia 7. Confira a versão na janela do Studio.
5. Se a gravação funciona e o aviso continua, ou se preferir evitar mudanças de permissão, confira a pasta registrada com o suporte antes de reinstalar com sua conta normal. Verifique os caminhos dos fluxos, das planilhas e da abertura no login antes de remover qualquer instalação antiga.

A prévia 8 mostra o PID quando existe um registro de processo e diferencia falhas de acesso de bloqueios sem identificação. Um arquivo vazio há mais de 30 segundos pode ser recuperado pelo Qt se estiver livre. O Studio interrompe a abertura se não conseguir registrar uma sessão segura. A atualização não redefine permissões de pastas existentes.

### Janelas e diagnóstico

Os atalhos abrem `Unisul.Studio.exe` e `Unisul.Robot.exe`. Cada um carrega o CPython no próprio processo. O preparo inicial exibe uma pequena janela se demorar. O processo de uma tarefa do Robot e outros auxiliares ainda podem aparecer como Python. Os logs locais de abertura ficam em `%LOCALAPPDATA%\Unisul RPA\Logs`. Confira o conteúdo antes de compartilhá-lo. Para diagnóstico manual, use `iniciar.bat` ou `iniciar.bat --robot`.

Para compilar, extraia o ZIP e defina `UNISUL_FONTE` com o caminho absoluto de Unisul-RPA e `UNISUL_VERSAO` como `0.24`. Em PowerShell, execute `./instalador/windows/compilar.ps1` com MSVC x64 e Windows SDK instalados. Em seguida compile `instalador/windows/unisul.iss` com Inno Setup 6. Para gerar novamente os ícones a partir dos SVGs, execute `python instalador/windows/icones.py` com PySide6.

## Lubuntu e Ubuntu x86-64 com X11

Abra o .deb no instalador de pacotes e confirme a instalação. Se preferir o terminal, na pasta de download execute `sudo apt install ./Unisul-RPA-0.24-amd64.deb`. É necessário que os repositórios do sistema forneçam as dependências do pacote. Abra **Unisul Studio** ou **Unisul Robot** pelo menu de aplicativos, usando sua conta normal.

Os atalhos abrem sem terminal. Consulte o log de preparação em `$XDG_DATA_HOME/unisul-rpa/inicio.log` ou, por padrão, em `~/.local/share/unisul-rpa/inicio.log`.

O pacote fornece atalhos e o ZIP em /usr/share/unisul-rpa. A primeira abertura prepara uma cópia individual em `$XDG_DATA_HOME/unisul-rpa/aplicativo`, normalmente em `~/.local/share/unisul-rpa/aplicativo`. Se já usava um pacote Debian anterior, a abertura reaproveita a pasta identificada pela marca `.instalacao-deb` com o maior número de versão no nome. A cópia fixa tem prioridade. Uma versão mais nova obtida pelo Studio é preservada. É nessa cópia que o gerenciador do Studio aplica as atualizações. A remoção pelo instalador do sistema ou por `sudo apt remove unisul-rpa` retira o pacote e os atalhos, preservando a cópia individual.

## Antes de remover ou trocar de instalação

Desative a abertura automática em **Robot → Preferências**. Encerre o Robot e o Studio, confira onde estão os JSONs e planilhas e faça backup. Os cadastros e o histórico ficam nos dados locais do usuário. Não mantenha duas versões executando automações ao mesmo tempo.

## Novidades do Studio

![Controles nas bordas internas dos dois painéis](imagens/paineis-024.png)

Clique na seta junto a **Projeto** ou **Propriedades** para recolher aquele painel. Para reabrir, use a seta correspondente na linha das abas do fluxo. **F11** alterna os dois painéis. O menu de organização continua disponível para restaurar as larguras.
