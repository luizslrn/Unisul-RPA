# Unisul RPA

**Prévia 0.29** · [Relatório e primeiros testes](docs/relatorio-029.md) · [Pacotes para avaliação](https://github.com/luizslrn/Unisul-RPA/releases/tag/v0.29-preview.1)

Studio de automação em português para Windows e Linux X11. Monte fluxos visuais para preencher formulários, ler planilhas, localizar elementos na tela e automatizar o navegador.

[**Baixar o Unisul RPA 0.24 para Windows e Linux**](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.24/Unisul-RPA-0.24.zip) · [Atualizar uma instalação existente](docs/atualizar.md) · [Histórico](CHANGELOG.md)

[Windows x64](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.24/Unisul-RPA-0.24-Windows-x64.exe) · [Ubuntu e Lubuntu](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.24/Unisul-RPA-0.24-amd64.deb) · [Instalação](docs/instaladores.md) · [Unisul Robot e agendamento](docs/robot-024.md) · [Guia de elementos e seletores](docs/elementos-023.md)

![O Studio compacta os passos de um cadastro e expande o campo selecionado](docs/imagens/studio.gif)

## Instalar e testar

Extraia o ZIP em uma pasta local com permissão de escrita. Use Python 3.10 a 3.15 de 64 bits e Tesseract com português. A primeira abertura precisa de internet.

- **Windows** — Instale o [Python](https://www.python.org/downloads/windows/) e o [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html). Abra `iniciar.bat`. [Guia para Windows](docs/manual.md#windows)
- **Linux** — Entre em uma sessão X11, instale os [pacotes do sistema](docs/manual.md#primeiro-teste-na-vm) e execute `bash iniciar.sh` na pasta do Studio.

Na primeira abertura, o Studio instala Playwright e pypdf e prepara Chromium e Firefox. Os dois navegadores somam cerca de 300 MB de download no Linux. [Como retomar uma instalação interrompida](docs/atualizar.md#web-e-pdf-na-022).

Mantenha **Usar formulário de teste** marcado e clique em **Executar**. O exemplo cadastra três contatos fictícios localmente. Use **Parar** para interromper. Revise os passos de qualquer fluxo externo antes de executá-lo.

## Documentação

[Editor de fluxos](docs/editor-021.md) · [Manual](docs/manual.md) · [Laboratório de NF-e](docs/manual.md#laboratório-de-nf-e) · [Inspetor web](docs/inspetor-018.md) · [RPA Challenge](exemplos/input-forms) · [Mensagens e logs](docs/interacao-017.md) · [Atualizações e segurança](docs/atualizar.md)

A 0.24 é a versão estável. Os instaladores são experimentais. Os pacotes têm SHA-256 e ainda não são assinados em produção.
