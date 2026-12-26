# Unisul RPA

Studio de automação em português para Windows e Linux X11. Monte fluxos visuais para preencher formulários, ler planilhas, localizar elementos na tela e automatizar o navegador.

[**Baixar o Unisul RPA 0.21 para Windows e Linux**](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.21/Unisul-RPA-0.21.zip) · [Atualizar uma instalação existente](docs/atualizar.md) · [Histórico](CHANGELOG.md)

![O Studio compacta os passos de um cadastro e expande o campo selecionado](docs/imagens/studio.gif)

## Instalar e testar

Extraia o ZIP em uma pasta local com permissão de escrita. Use Python 3.10 a 3.15 de 64 bits e Tesseract com português. A primeira abertura precisa de internet.

- **Windows** — Instale o [Python](https://www.python.org/downloads/windows/) e o [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html). Abra `iniciar.bat`. [Guia para Windows](docs/manual.md#windows)
- **Linux** — Entre em uma sessão X11, instale os [pacotes do sistema](docs/manual.md#primeiro-teste-na-vm) e execute `bash iniciar.sh` na pasta do Studio.

Mantenha **Usar formulário de teste** marcado e clique em **Executar**. O exemplo cadastra três contatos fictícios localmente. Use **Parar** para interromper. Revise os passos de qualquer fluxo externo antes de executá-lo.

## Documentação

[Editor de fluxos](docs/editor-021.md) · [Manual](docs/manual.md) · [Laboratório de NF-e](docs/manual.md#laboratório-de-nf-e) · [Inspetor web](docs/inspetor-018.md) · [RPA Challenge](exemplos/input-forms) · [Mensagens e logs](docs/interacao-017.md) · [Atualizações e segurança](docs/atualizar.md)

A 0.21 foi testada em Linux X11. A validação nativa no Windows está pendente. Os pacotes têm SHA-256 e ainda não são assinados em produção.
