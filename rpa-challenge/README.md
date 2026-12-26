# RPA Challenge • Input Forms com o Excel original

**100% de acerto** · 70 de 70 campos · 10 rodadas · 76,267 segundos no cronômetro do site

[Baixar o kit completo](https://github.com/luizslrn/Unisul-RPA/blob/pacotes/rpa-challenge/Kit-Input-Forms.zip?raw=true) · [Gravação da execução](https://github.com/luizslrn/Unisul-RPA/blob/pacotes/rpa-challenge/Input-Forms.mp4?raw=true) · [Fluxo JSON](Input-Forms.json) · [Excel original](challenge.xlsx?raw=true) · [Histórico](historico.csv)

![Placar final da execução](placar.png)

O fluxo abre o Firefox, acessa [RPA Challenge](https://rpachallenge.com/), clica em **Start** e envia dez formulários. Use apenas a base fictícia do desafio. Cada execução transmite os valores da planilha ao site público.

## Primeira execução

1. Extraia o kit em uma pasta nova. Use o Studio que está na subpasta **Unisul-RPA**. É a prévia 0.17 com uma correção de leitura do Excel. A 0.15 não tem a ação **Usar navegador**. A prévia 0.17 publicada anteriormente rejeita a coluna vazia do arquivo oficial.
2. Na pasta **Unisul-RPA**, abra o Studio uma vez com `iniciar.bat` no Windows ou `bash iniciar.sh` no Linux X11 e feche-o para criar o ambiente. Para instalar o Firefox do Playwright, abra o terminal nessa mesma pasta, onde fica `extras.txt`. Execute os comandos do seu sistema, um por vez.

**Linux X11**

```bash
.venv/bin/python -m pip install -r extras.txt
.venv/bin/python -m playwright install firefox
bash iniciar.sh
```

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m pip install -r extras.txt
.\.venv\Scripts\python.exe -m playwright install firefox
.\iniciar.bat
```

3. Mantenha `Input-Forms.json` e `challenge.xlsx` na mesma pasta. No Studio, clique em **Abrir** e selecione o JSON. Responda **Sim** ao pedido de carregar a planilha. Confira os dez registros e mantenha **Usar formulário de teste** desligado.
4. Clique em **Executar**, confirme o acesso à página e aguarde. O próprio fluxo abre o navegador e inicia a prova. Para interromper, segure Esc.
5. O placar fica visível por oito segundos antes de a janela fechar. Confira **Variáveis → resultado** ou pesquise `success rate` em **Histórico**. O objetivo é acertar os 70 campos. Um aviso de fluxo concluído por si só não informa a nota.

## Como o fluxo lida com as mudanças

Abra **Seletores do formulário**. Os sete elementos usam o atributo `ng-reflect-name`, que permanece associado à função do campo mesmo quando o site troca a posição e o ID. As ações de preenchimento dentro de **Para cada** voltam a localizar o elemento a cada passagem.

| Coluna do Excel | Referência no Studio | Valor de ng-reflect-name |
| --- | --- | --- |
| First Name | nome | labelFirstName |
| Last Name | sobrenome | labelLastName |
| Company Name | empresa | labelCompanyName |
| Role in Company | cargo | labelRole |
| Address | endereco | labelAddress |
| Email | email | labelEmail |
| Phone Number | telefone | labelPhone |

O bloco **Usar navegador** envolve o laço inteiro para manter a mesma sessão. Cada **Preencher campo** confere o conteúdo gravado e permite uma nova tentativa em caso de divergência. O robô clica uma vez em **Submit**. Nas nove primeiras rodadas, confere se o primeiro nome voltou a ficar vazio. Na décima, aguarda e lê o placar do site em inglês. Se o site mudar esses atributos ou os textos, revise os seletores no grupo inicial.

## Como verificar que o arquivo foi preservado

O [Excel oficial](https://rpachallenge.com/assets/downloadFiles/challenge.xlsx) já está incluído no kit. O download foi feito antes do teste. O JSON abre o navegador, acessa o site, inicia as rodadas e trabalha com a planilha local. Ele não faz o download nem grava na planilha. A cópia incluída pode ser substituída por outro download idêntico, mantendo o nome `challenge.xlsx`.

O arquivo declara uma área de oito colunas e mil linhas. Na cópia testada, só A1:G11 contém dados. O leitor do kit verifica se há conteúdo ou fórmulas nas colunas sem título à direita antes de ignorá-las em memória. Mantém as posições físicas e continua recusando lacunas internas, títulos duplicados e dados sem cabeçalho. Os títulos são lidos sem os espaços das extremidades. O Excel permanece intacto, inclusive o espaço final em Last Name.

O SHA-256 abaixo identifica os 34.124 bytes baixados para o teste. Para conferir, use `sha256sum challenge.xlsx` no Linux ou `Get-FileHash .\challenge.xlsx` no PowerShell, na pasta do fluxo.

```text
cf1a8c04a298cc12cb481a0a6c88b078b209dc59c4983f6ca78714d611c04d37
```

## Sobre esta execução

O Studio do kit usa a tag `v0.17-preview.1` com a correção em `leitura-xlsx.patch` já aplicada, incluindo os testes. Não é necessário aplicar o arquivo de diferenças. A correção é geral e independe do endereço do site e dos nomes das colunas.

O teste foi feito em Linux X11 com Python 3.12, Playwright 1.62 e Firefox. A execução nativa no Windows ainda precisa de validação. O Firefox de teste usou o certificado de rede do ambiente, sem desativar a verificação de HTTPS. O executor de teste selecionou o JSON e aceitou as confirmações do Studio automaticamente. A partir daí o próprio fluxo controlou o navegador. Não é necessário um script auxiliar para reproduzir a prova.

O tempo do placar começa em **Start**. A gravação também inclui a abertura e o fechamento do navegador. Durante a inicialização, o Studio oculta a janela e a área de trabalho virtual pode ficar preta por alguns segundos.
