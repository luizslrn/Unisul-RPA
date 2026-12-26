# Mensagens e histórico • Unisul RPA 0.17

[Baixar a prévia 1](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.17-preview.1/Unisul-RPA-0.17-pre.1.zip) · [Fluxo de exemplo](../exemplos/dialogos.json) · [Instalação](../README.md)

A 0.15 continua estável. Extraia a prévia em outra pasta. Abra `iniciar.bat` no Windows ou execute `bash iniciar.sh` no Linux X11. Salve seus testes com outro nome para preservar os fluxos anteriores.

## Simular a decisão sobre um pedido

1. Abra **Exemplos → Mensagens e histórico** e clique em **Executar**. A simulação usa o pedido fictício 1042 e dispensa planilha, navegador e ERP.
2. Selecione **Filial Norte** e clique em **OK**. A resposta fica em `filial`. A primeira mensagem registrada deve ser **Pedido 1042 • Filial Norte**.
3. Confira a filial na segunda janela e clique em **Não**. Abra **Histórico**, filtre por **Warn** e pesquise `1042`. Deve aparecer uma linha com o motivo. Use **Exportar CSV** para salvar apenas as linhas filtradas.
4. Limpe a busca e volte a **Todos os níveis**. Execute de novo e escolha **Sim**. Confira **Confirmação recebida** em Trace e **Pedido 1042 confirmado na simulação.** em Info.
5. Para testar o tempo limite, deixe a segunda janela aberta por 30 segundos. O resultado em `decisao` será **Tempo esgotado**. O bloco **Se / Senão** só confirma quando a resposta é exatamente **Sim**.

![Histórico após escolher Filial Norte e responder Não](imagens/historico-017.png)

## Montar seu fluxo

Encontre as três ações em **Dados e interação**. A referência de comportamento foi a documentação do UiPath para [Input Dialog](https://docs.uipath.com/activities/other/latest/workflow/input-dialog), [Message Box](https://docs.uipath.com/activities/other/latest/workflow/message-box) e [Log Message](https://docs.uipath.com/activities/other/latest/workflow/log-message). O Studio usa nomes em português e guarda os fluxos em JSON próprio.

### Solicitar entrada

![Seleção de filial](imagens/escolha-017.png)

Defina a pergunta e uma variável em **Salvar em**. O título e a pergunta aceitam variáveis como `{{pedido}}`. Use **Manter em primeiro plano** se outra janela puder cobrir a pergunta.

| Tipo de entrada | Como funciona |
| --- | --- |
| Texto | Recebe até 4.096 caracteres. Um texto vazio pode ser confirmado com OK. |
| Escolha | Digite `Matriz|Filial Norte|Filial Sul` ou use uma variável de lista como `{{filiais}}`. Com 2 ou 3 opções aparecem botões de seleção. De 4 a 500, aparece uma lista suspensa. Os itens devem ser distintos e preenchidos. O botão OK só é liberado após a escolha. |
| Senha | Oculta a digitação e mascara o resultado no histórico, no painel de variáveis e na depuração. Veja os limites abaixo. |

**Ao cancelar** vem configurado para interromper. Se escolher **Continuar**, cancelar ou fechar a janela deixa a resposta vazia. Para distinguir um texto vazio confirmado de um cancelamento, use outra variável em **Salvar estado em** e compare o estado com `OK` ou `Cancelar` antes de usar a resposta.

### Exibir mensagem

![Confirmação com três respostas e contagem regressiva](imagens/mensagem-017.png)

Escolha **OK**, **OK / Cancelar**, **Sim / Não** ou **Sim / Não / Cancelar**. Em **Salvar botão em**, informe uma variável como `decisao`. Em **Fechar após**, zero desliga o temporizador. O limite é de 86.400 segundos.

| Evento | Resultado |
| --- | --- |
| Clique em OK, Sim ou Não | O fluxo segue com o nome do botão escolhido. |
| Clique em Cancelar ou fechamento da janela | Interrompe por padrão. Com **Continuar**, devolve `Cancelar`. |
| Prazo esgotado | Interrompe por padrão. Com **Continuar**, devolve `Tempo esgotado`. |

Nos fluxos antigos, mensagens continuam com **OK / Cancelar** e entradas continuam em **Texto**. Segurar Esc permanece como comando global de parada do robô.

### Registrar mensagem

Informe um texto como `Pedido {{pedido}} conferido por {{filial}}`. A ação grava o evento e segue a execução. O nível classifica o evento. Mesmo **Fatal** permite executar o próximo passo. Para impedir uma operação, use uma condição no fluxo.

| Nível | Uso sugerido |
| --- | --- |
| Trace | Detalhe de uma tentativa ou decisão |
| Info | Etapa concluída |
| Warn | Exceção prevista, como um pedido ignorado |
| Error | Falha que precisa ser investigada |
| Fatal | Problema que compromete o lote |

Com **Ocultar conteúdo no histórico**, o evento exibe apenas `[Mensagem privada]`. O texto que você digitar diretamente nas propriedades ainda fará parte do JSON do fluxo. Evite incluir segredos no próprio fluxo.

## Consultar, guardar e excluir

**Histórico** mostra a última execução da aba, com horário, nível, passo, contexto e mensagem. Dê dois cliques para ver todos os campos. A busca e o nível são combinados. O CSV usa UTF-8 com BOM e separador de ponto e vírgula. Um apóstrofo protege textos que poderiam ser tratados como fórmulas.

**Guardar localmente** começa desligado. Ative antes de executar e confirme o aviso. A preferência vale para todas as abas e continua ativa ao reabrir o Studio. Ao terminar, o Studio grava o resultado, inclusive em caso de falha, em `Historico/execucoes.sqlite3` na pasta de dados locais do aplicativo. São mantidas até 50 execuções, com os últimos 20.000 eventos por execução. Mensagens acima de 10.000 caracteres são abreviadas.

Selecione uma execução salva na lista e clique em **Excluir** para removê-la do banco local. Desmarcar **Guardar localmente** interrompe as próximas gravações e mantém os registros existentes. A memória da aba e os CSVs exportados são independentes. **O banco e os CSVs ficam sem criptografia.** Revise os dados antes de compartilhar qualquer exportação.

## Limites do modo Senha

Use uma variável de senha apenas sozinha, como `{{senha}}`, em **Preencher campo** dentro de **Usar navegador**. Defina um elemento CSS ou XPath que identifique um único campo visível do tipo `input[type=password]`. Desative a conferência de preenchimento e as novas tentativas. O preenchimento protegido usa o Playwright diretamente, sem passar pela área de transferência. Veja a [instalação opcional do navegador](previa-016.md).

O Studio bloqueia o uso dessa entrada em campos comuns, janelas de desktop e RDP. Para testar, use somente dados fictícios em páginas confiáveis. O valor existe na memória durante a execução e a página de destino tem acesso ao que é preenchido. O recurso não oferece um cofre de credenciais. A proteção não se estende a dados digitados em modo Texto, capturas de tela ou arquivos externos.

## Validação

Os testes incluem [contrato e armazenamento](../testes/unitarios/test_interacao.py), [diálogos e painel](../testes/graficos/teste_dialogos.py) e [campo de senha no Firefox](../testes/graficos/teste_senha_web.py). A validação gráfica desta prévia foi feita em Linux X11. A execução nativa no Windows ainda precisa ser verificada.
