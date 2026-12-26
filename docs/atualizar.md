# Atualizações do Unisul RPA

## Web e PDF na 0.22

Na 0.21 estável, salve os fluxos e escolha **Procurar atualizações → 0.22 → Atualizar e reiniciar**. Para uma instalação nova, [baixe o ZIP da 0.22](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.22/Unisul-RPA-0.22.zip), extraia-o e abra `iniciar.bat` no Windows ou execute `bash iniciar.sh` no Linux X11.

A primeira abertura prepara Playwright e pypdf no ambiente do Studio e baixa os navegadores Chromium e Firefox do Playwright que estiverem faltando. Mantenha a conexão ativa e aguarde a janela de progresso fechar. O Studio reutiliza as versões compatíveis nas próximas aberturas. A instalação automática só altera pacotes Python no ambiente local do iniciador (`.venv` ou `.venv-unisul`).

Se houver falha, confira o terminal e selecione **Tentar novamente**. Com **Continuar**, o Studio abre com os recursos disponíveis e tenta completar a instalação na próxima abertura. Em redes corporativas, verifique o acesso ao PyPI e aos downloads do Playwright. No Linux, bibliotecas do sistema indicadas pelo Playwright ainda podem precisar de instalação pelo administrador. O Tesseract continua sendo um pré-requisito externo.

## Se você já usa uma prévia 0.19, 0.20 ou 0.21

O gerenciador dessas prévias procura os ZIPs antigos na branch `pacotes`. Eles agora ficam nos anexos das releases. A transição para a 0.21 estável é feita **uma vez** por um destes caminhos.

**Manter a pasta atual.** Salve suas abas, feche todas as janelas do Studio e faça uma cópia dos seus projetos. Baixe [atualizar.py](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.21/atualizar.py) para a pasta que contém `iniciar.bat` e `iniciar.sh`. Confira se o nome ficou exatamente `atualizar.py`. Abra um terminal nessa pasta e execute o comando do seu sistema.

Windows PowerShell

```powershell
.\.venv\Scripts\python.exe .\atualizar.py
```

Se o iniciador usa `.venv-unisul`, troque `.venv` por `.venv-unisul`.

Linux X11

```bash
.venv/bin/python atualizar.py
```

Confira a pasta e a versão apresentadas antes de digitar **s**. A migração precisa da internet. Use apenas arquivos obtidos de uma origem em que você confia. A assinatura de produção ainda não está ativa.

**Usar uma pasta nova.** Baixe o [ZIP da versão 0.21](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.21/Unisul-RPA-0.21.zip), extraia em uma pasta vazia e abra o iniciador. Esse também é o caminho para versões anteriores à 0.19 ou quando o ambiente Python antigo não funciona.

## A partir da 0.21 estável

1. Pare o robô e salve todas as abas. Feche outras instâncias que usam a mesma instalação.
2. No rodapé, clique em **Procurar atualizações** e selecione uma versão mais recente.
3. Clique em **Atualizar e reiniciar** e confira o destino. A confirmação fecha as abas. Após o reinício, reabra seus projetos salvos pelo menu **Abrir**.
4. Para testar outra versão separadamente, use **Instalar em nova pasta**. **Só baixar ZIP** salva o arquivo sem alterar o Studio.

A troca no local exige a instalação portátil oficial e dependências compatíveis. Cópias Git, versões antigas, código alterado e mudanças em `requirements.txt` requerem instalação separada. A apresentação da versão em uso não ativa uma reinstalação.

## O que acontece durante a troca

O Studio baixa o ZIP original e o escolhido e confere as duas somas SHA-256. Compara os arquivos instalados com os originais e identifica conflitos. Enquanto prepara o lote, você pode cancelar. Após o preparo, encerra a interface, cria cópias dos arquivos a substituir, aplica as mudanças e inicia o editor. A troca ignora arquivos externos ao pacote, incluindo ambientes virtuais, projetos pessoais e logs. Exemplos e planilhas de demonstração modificados são mantidos. Guarde seus projetos fora da instalação sempre que possível.

## Recuperação

Em caso de erro de escrita, o assistente tenta reverter as mudanças já aplicadas. Se o novo processo encerrar antes de abrir o editor, também tenta restaurar a instalação anterior. Se o processo ficar aberto sem confirmar o início por 45 segundos, a troca não é desfeita automaticamente. Examine o terminal. Queda de energia ou encerramento forçado podem interromper a recuperação.

Na pasta do Studio, abra `.atualizacoes/versao-…` da operação mais recente. No Linux, use **Ctrl+H** para exibir pastas ocultas. Consulte `arquivos.txt` e a subpasta `backup`. Com o Studio fechado, restaure os originais nos caminhos indicados e confira os itens marcados como novos antes de movê-los para fora. Para uma instalação limpa, extraia a [versão anterior](https://github.com/luizslrn/Unisul-RPA/releases) em outra pasta e abra seus fluxos salvos. Evite publicar backups, que podem incluir informações locais.

## Integridade e autenticidade

Os ZIPs ficam nas releases. O [catálogo](https://github.com/luizslrn/Unisul-RPA/blob/pacotes/SHA256SUMS) lista os hashes SHA-256. Isso detecta corrupção do download. Se alguém puder modificar o catálogo e os anexos, poderá substituir ambos. **A versão 0.21 não possui uma chave de produção fixada.**

O verificador opcional autentica os bytes exatos do catálogo com Ed25519 via OpenSSH. Para ativá-lo em uma distribuição futura, o responsável deve guardar a chave privada fora do GitHub, em local protegido e com cópia de segurança. Crie uma chave de publicação dedicada em uma máquina confiável. Escolha uma senha forte.

```bash
ssh-keygen -t ed25519 -f unisul-publicacao -C "Unisul RPA"
```

1. Inclua apenas os dois primeiros campos de `unisul-publicacao.pub` em `CHAVE_PUBLICA` de `unisul/sistema/versoes.py`. Distribua essa primeira versão confiável por um canal autenticado e confira a impressão digital fora do GitHub.
2. Confira os anexos e prepare o catálogo na máquina de assinatura. Assine o arquivo exato com `ssh-keygen -Y sign -f /caminho/privado/unisul-publicacao -n unisul-rpa SHA256SUMS`.
3. Publique juntos `SHA256SUMS` e `SHA256SUMS.sig` na branch `pacotes`. Não altere as quebras de linha. Nunca envie a chave privada. O cliente com chave fixada precisa de `ssh-keygen` com suporte a `-Y verify` e recusa assinatura ausente ou inválida. A assinatura por si só não garante que o catálogo seja o mais recente.
