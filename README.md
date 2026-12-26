# Unisul RPA 0.21 • Prévia 1

[Baixar a prévia 0.21](https://github.com/luizslrn/Unisul-RPA/blob/pacotes/Unisul-RPA-0.21-pre.1.zip?raw=true) · [Guia do editor](docs/editor-021.md) · [Execução e atualizações](docs/execucao-019.md) · [Instalar e usar o inspetor web](docs/inspetor-018.md) · [Input Forms com Excel original](exemplos/input-forms) · [Mensagens e histórico](docs/interacao-017.md) · [Recursos da 0.16](docs/previa-016.md)

Na 0.19 ou na 0.20, use **Procurar atualizações → 0.21 prévia 1 → Instalar em nova pasta**. O fluxo abre com os detalhes das novas ações à vista. Use a seta de cada ação ou **Organizar painéis → Compactar ações simples**. Salve o fluxo para manter a apresentação.

![Cadastro com verificação com o sexto passo aberto](docs/imagens/misto-021.png)

Se baixou o ZIP, extraia em uma pasta nova e abra `iniciar.bat` no Windows ou rode `bash iniciar.sh` no Linux. **Manter Studio aberto** vem marcado no rodapé. Acompanhe o passo atual e use **Parar** ao lado de **Executar** ou segure **Esc**. **Procurar atualizações** permite escolher uma versão e baixar o ZIP ou instalar em outra pasta.

Para usar o inspetor web, siga a instalação do Firefox do Playwright no [guia do inspetor](docs/inspetor-018.md). Abra **Exemplos → RPA Challenge • Input Forms**, selecione **Usar navegador** e clique em **Indicar elemento na página**. Abra a página e escolha um campo para revisar os seletores gerados. Para rodar a prova, mantenha a planilha de exemplo. Os dez registros serão enviados ao site do desafio. A 0.15 continua estável.

![Inspetor web com sugestões para o primeiro nome](docs/imagens/inspetor-018.png)

Editor visual em português para Linux X11 e Windows. A versão foi exercitada no Linux. O leitor UI Automation foi verificado com respostas simuladas e ainda precisa de validação em uma instalação real do Windows. O Unisul RPA roda na máquina em que você abre o aplicativo. Para controlar janelas do Linux, instale-o dentro da VM Linux.

[Baixar a versão 0.15](https://github.com/luizslrn/Unisul-RPA/blob/pacotes/Unisul-RPA-0.15.zip?raw=true) · [Histórico de versões](CHANGELOG.md) · [Todas as publicações](https://github.com/luizslrn/Unisul-RPA/releases)

## Laboratório de NF-e

1. Abra **Exemplos → Laboratório de NF-e** e escolha uma pasta local. Cada teste cria uma subpasta nova, com fluxo, planilha e cinco XMLs fictícios. Aceite abrir o simulador em tela cheia.
2. Volte ao Studio com **Alt+Tab**. No passo **Para cada NF-e**, clique em **Ver notas pendentes**. Confira os IDs 1, 3, 4, 5 e 6. O ID 2 já tem Sim.
3. Com o Excel e o Calc fechados, deixe **Usar formulário de teste** desligado e clique em **Executar**. O fluxo ativa a janela exclusiva da sessão, envia os campos com Tab e confirma com Enter. Não mexa no teclado ou mouse durante o lote. Para interromper, segure Esc.
4. Ao terminar, confira o histórico e o painel da central. O total esperado é R$ 5.609,64. A coluna Registro deve conter **OK, Sim, OK, OK, OK, OK**. Uma nova tentativa com a mesma planilha deve informar que não há pendências.
5. Feche o simulador em **Sair**. Para repetir com dados limpos, abra o exemplo de novo. Guarde a pasta anterior se quiser conferir os lançamentos no arquivo local `confirmacoes.jsonl`.

O laboratório usa Tesseract em português, monitor principal de pelo menos 1200 × 700 e escala de 100%. No Linux, use X11. Os XMLs são simplificados e sem validade fiscal. Mantenha a pasta de modelos `Laboratorio-NFe` original. A sessão criada pelo menu usa um título de janela exclusivo. Para reabri-la, execute o Python do Unisul com `Laboratorio-NFe/simulador.py` e o caminho absoluto da pasta de sessão como argumento. Abra o fluxo da mesma sessão.

### Conferir os XMLs da sua planilha

Em **Para cada NF-e**, ative **Conferir XMLs antes do lote**. Escolha a coluna que contém o caminho ou o nome de arquivo de cada nota. Para uma célula com `101023.xml` e a subpasta `xml` ao lado da planilha, informe `xml` em **Pasta dos XMLs**. Se o arquivo estiver junto do XLSX, deixe a pasta vazia. Um caminho absoluto na célula tem prioridade.

Use **Ver notas pendentes** para verificar o lote sem executar as ações. O Studio confere todas as pendentes antes de abrir a prévia de até 100 linhas e repete a conferência antes de iniciar o robô. Ele compara NumNota com nNF, desconsiderando zeros iniciais, e Total com vNF em centavos. Um XML ausente, inválido, com divergência ou repetido entre pendentes bloqueia o lote. A verificação de duplicidade usa o conteúdo do arquivo e o atributo Id de infNFe quando disponível. A leitura aceita NFe e nfeProc no namespace oficial, até 10 MiB por arquivo e sem DTD.

No campo de seleção de arquivo do ERP, use **{{CaminhoXMLValidado}}** para inserir o caminho completo verificado. O simulador usa **{{ArquivoXML}}** porque procura o nome na sua própria pasta xml. O robô verifica novamente o conteúdo do XML antes de iniciar a nota e antes da ação final. O recurso não consulta a SEFAZ, não valida assinatura fiscal, não confere o conteúdo exibido pelo ERP e não identifica duplicidades fora das linhas pendentes. Use apenas arquivos locais de origem conhecida.

### Revisar uma interrupção

![Decisão sobre a nota interrompida no Studio](docs/imagens/revisao-015.png)

Se o ERP confirmou uma nota e o OCR não leu a mensagem, tentar de novo pode duplicar o lançamento. Consulte a nota diretamente no ERP, resolva eventuais documentos em aberto, feche a planilha e confirme que nenhuma execução continua ativa. Selecione **Para cada NF-e → Revisar interrupção**.

| Situação conferida no ERP | Decisão no Studio |
| --- | --- |
| Nota já lançada | Gravar OK ou LANÇADO, conforme a configuração do bloco. Uma cópia da planilha é criada antes da gravação. |
| Nota não lançada e sem documento em aberto | Manter na fila. O Registro continua vazio. |
| Registro já preenchido e correto | Preservar o valor existente. |
| Situação incerta | Cancelar. O bloqueio permanece. |

Marque a declaração de conferência e clique em **Salvar decisão**. A decisão fica em um arquivo local ao lado do XLSX. Confira **Ver notas pendentes** e a janela de destino antes de clicar em **Executar**. O fluxo recomeça pelo início e recalcula a fila pelo Registro. Isso inclui repetir os passos de preparação anteriores ao bloco.

O aviso da 0.15 permite conferir se os dados da linha, exceto Registro, mudaram desde a interrupção. Avisos da 0.14 permitem comparar somente o ID e o número da nota. Se os dados divergirem, preserve o aviso e confira a planilha original. Proteja as cópias e os registros locais, que podem conter dados fiscais.

## Planilhas e filtros

![Fluxo com filtro de registros vazios e controles do laço](docs/imagens/planilha-014.png)

Abra **Exemplos → Planilha e filtros**. O [fluxo de exemplo](exemplos/planilha.json) usa [seis registros fictícios](exemplos/pendentes.csv). Deixe **Usar formulário de teste** ligado e clique em **Ver registros filtrados** no passo 02. Cinco registros ainda têm a coluna Registro vazia. Execute para ver o resultado simulado.

| ID | Resultado esperado |
|---|---|
| 1 | Já contém OK. O filtro exclui a linha. |
| 2 e 4 | Recebem OK em D3 e D6. A linha vazia no arquivo é preservada. |
| 3 | A ação Próximo item pula o restante da iteração. |
| 5 | A ação Interromper loop encerra o Para cada. |
| 6 | Permanece inalterado porque o laço já terminou. |

### Trabalhar com a linha atual

1. Importe um CSV ou XLSX com títulos únicos na primeira linha. Em **Para cada**, escolha **Linhas da planilha**.
2. Marque **Filtrar registros**, selecione a coluna **Registro** e a condição **Está vazio**. A prévia exibe até 100 registros e usa os dados importados. Um filtro com uma variável do fluxo precisa do valor disponível durante a execução.
3. Dentro de **Repetir**, use as referências da linha, como `{{Nome}}`. Se for necessário, use **Se / Senão** com **Próximo item** ou **Interromper loop**. Esses comandos atuam sobre o **Para cada** mais próximo. A interrupção continua no passo seguinte ao laço.
4. Depois de verificar o sucesso da operação no sistema de destino, adicione **Escrever célula**. Escolha **Coluna da linha atual**, selecione **Registro** e informe `OK`. A ação de escrita por si só não verifica se um documento foi lançado.
5. Para conferir o valor, adicione **Ler célula** no mesmo modo e guarde o resultado em uma variável. O painel **Histórico** identifica os endereços utilizados. Para conferir os dados antes da escrita, marque o passo com F9 e inicie com F5.

O filtro aceita uma condição por laço, com as comparações do **Se / Senão**. Para combinar condições, use uma decisão dentro do laço. O filtro seleciona os itens ao entrar no bloco. A seleção se mantém até o fim desse laço. Um novo **Para cada** refaz a seleção com os valores atualizados.

### Endereços e variáveis

- **Endereço da célula** aceita referências como `B2`. Para uma coluna fixa na linha atual, use `D{{linha_planilha}}`. O endereço considera a primeira aba do XLSX ou os registros do CSV, incluindo a linha de títulos e as linhas em branco. Uma quebra de linha dentro de um campo CSV entre aspas continua no mesmo registro.
- **Coluna da linha atual** usa o título e só funciona dentro de **Para cada → Linhas da planilha**. É a escolha recomendada para atualizar uma coluna mesmo se ela mudar de posição.
- `{{indice}}` conta os itens selecionados a partir de 1. Nos fluxos com ações de célula, `{{linha_planilha}}` é reservado ao número original da linha. Não use esse nome para colunas ou variáveis nesses fluxos.
- O fluxo principal roda uma vez quando há ações de célula. Para repetir ações por linha, insira um **Para cada** explícito. Mantenha o processamento dedicado de **Para cada NF-e** em outro fluxo. Ele faz as próprias verificações e gravações.

### Gravação e segurança

Com **Usar formulário de teste** ligado, as mudanças ficam em memória. No fim, o editor mostra a tabela simulada. Ao desligar o formulário e confirmar a execução ou depuração, cada mudança é salva imediatamente no arquivo importado. Feche o Excel ou o Calc antes de executar. Uma cópia `-antes-` é criada na mesma pasta antes da primeira alteração real. O caminho aparece no Histórico. Se o processo parar, as gravações concluídas permanecem no arquivo. Uma alteração externa detectada antes da gravação interrompe o fluxo.

A escrita salva texto em células de registros e colunas existentes. Para apagar um valor, marque **Limpar conteúdo**. O robô rejeita um resultado vazio inesperado. Não apaga o único valor de uma linha, não altera títulos nem substitui fórmulas. A gravação em XLSX requer uma primeira aba sem proteção ou mesclagens e uma pasta de trabalho sem assinatura digital. As fórmulas existentes mantêm os resultados salvos. Recalcule a pasta no Excel ou Calc antes de usar resultados que dependam de células alteradas. Em CSV, a gravação preserva a codificação e o delimitador detectados e recusa texto com aparência de fórmula. Para bases grandes, teste o tempo em uma cópia. Cada gravação confere o arquivo inteiro.

## Tratar erro

![Editor com os ramos Tentar e Em caso de erro e as opções de repetição e captura](docs/imagens/tratamento-013.png)

Abra **Exemplos → Tratamento de erros** e mantenha **Usar formulário de teste** ligado. Marque o passo **04** com F9 e pressione F5. O [exemplo](exemplos/tratamento.json) procura o texto “Exportar”, que não existe no formulário. Ele espera 1 segundo, aguarda mais 0,5 segundo e faz uma segunda busca. Durante a pausa, confira se `passo_erro` e `tentativa` valem **2**. Pressione F5. O cadastro fictício recebe o nome “Revisar passo 2”. Veja o motivo na aba **Histórico**.

### Como montar o bloco

1. Adicione **Lógica → Tratar erro**. Em **Tentar**, coloque os passos que dependem uns dos outros. Se todos funcionarem, o robô pula o ramo de erro e segue o fluxo.
2. No ramo **Em caso de erro**, adicione as ações para lidar com a falha. A primeira falha interrompe os passos restantes de **Tentar**. As ações já executadas permanecem feitas.
3. Escolha o que acontece depois do tratamento. **Interromper o fluxo** é o padrão e preserva o erro original. **Continuar após o bloco** retoma na ação seguinte ao bloco. Uma falha no próprio tratamento passa ao bloco externo, se houver.
4. Para pular uma linha com problema, coloque **Tratar erro** dentro de **Para cada** e deixe todos os passos daquela linha dentro de **Tentar**. Selecione **Continuar após o bloco**. Se colocar o laço dentro de **Tentar**, uma falha sai do laço inteiro.

### Dados disponíveis no ramo de erro

| Nome | Conteúdo |
|---|---|
| `{{erro}}` | Mensagem da falha |
| `{{passo_erro}}` | Número do passo no editor |
| `{{tentativa}}` | Número da tentativa que falhou, contando a primeira como 1 |
| `{{captura_erro}}` | Caminho do PNG local ou texto vazio se não houver captura |

Esses valores aparecem no depurador e têm prioridade sobre nomes iguais da planilha enquanto o tratamento estiver em andamento. Use **Definir variável** com outro nome para manter um valor depois do bloco.

### Quando repetir

**Novas tentativas de busca** aceita de 0 a 5 repetições além da primeira, com intervalo de 0,1 a 60 segundos. Cada tentativa usa novamente o tempo limite da ação. A política vale para a busca do Clique por elemento, imagem ou OCR, para esperas de texto e elemento e para **Controlar janela → Aguardar**. A busca pode voltar a rolar a página se a ação estiver configurada assim. O robô não reinicia o bloco nem repete um clique já enviado, uma tecla, uma abertura de programa ou uma gravação.

Se **Aguardar Elemento** estiver configurado para seguir por **Não Encontrado**, esse resultado é uma decisão normal. Para acionar as tentativas e o tratamento por tempo esgotado, selecione a opção de interromper com erro. A mesma distinção vale para uma espera OCR que devolve “não”. Dados inválidos e erros de configuração não ganham novas tentativas.

**Segurança.** Esc, as proteções de foco e as falhas de validação anteriores à execução continuam interrompendo o fluxo. Em **Para cada NF-e**, o editor exige **Interromper o fluxo** após tratar uma falha. Assim, um erro no preenchimento não faz o robô avançar automaticamente à confirmação. Confira o documento no ERP antes de repetir uma operação interrompida.

### Captura local opcional

**Salvar imagem da janela na falha** vem desmarcada. Quando ativada, o Studio pede confirmação antes de executar e salva até 10 imagens por execução, depois de esgotar as tentativas. O PNG registra a parte da janela ativa visível no monitor principal e pode incluir sobreposições. O caminho fica no **Histórico**, na pasta local de dados do aplicativo, em `Falhas`. As imagens permanecem no computador até serem apagadas. Evite ativar a opção em telas com dados sensíveis. Se a captura falhar, o histórico informa o motivo e o tratamento recebe a falha original.

## Editor de fluxos

[Como selecionar ações e organizar blocos](docs/editor-020.md)

Escolha **Exemplos → Exemplo com decisão** para explorar o editor sem abrir outro programa. Mantenha o formulário de teste ligado. Em janelas estreitas, esse controle se chama **Teste**.

| O que você quer fazer | Como fazer |
|---|---|
| Adicionar uma ação | Use **Ctrl+F** para pesquisar na aba **Ações**. Pressione Enter para inserir o primeiro resultado. |
| Selecionar várias ações | Use **Ctrl + clique** para ações separadas ou **Shift + clique** para um intervalo. Clique com o botão direito na seleção para copiar, duplicar ou excluir. |
| Inserir em uma posição específica | Clique no **+** do passo para inserir logo depois dele, ou no **+** de um ramo para adicionar ao fim desse ramo. Use **Ctrl+Shift+T** para abrir a busca na seleção atual. O menu do botão direito também permite inserir antes ou depois. |
| Localizar um passo existente | Use **Ctrl+J** na aba **Estrutura**. Pesquise pelo nome, número, tipo ou resumo. Clique no resultado ou use Enter. O editor expande os blocos necessários. |
| Dar um nome à ação | Com o passo em foco, pressione **F2** ou escolha **Renomear** no menu do botão direito. Deixe vazio para restaurar o nome padrão. |
| Ver menos detalhes | Use a seta do bloco para recolher os passos internos ou o botão **Recolher tudo** ao lado do título do fluxo. A execução inclui os passos ocultos. |
| Ajustar um valor | Selecione a ação e edite o painel **Propriedades**. Ao clicar no resumo do passo já selecionado, o editor procura o primeiro campo editável visível. |
| Desfazer e refazer | Use as setas do cabeçalho, **Ctrl+Z** e **Ctrl+Y**. Dentro de uma caixa de texto, os atalhos podem editar apenas aquele campo. |
| Ajustar os painéis | Arraste as divisórias. No menu **Organizar painéis**, ao lado de Recolher tudo, oculte ou restaure os painéis laterais. |

## Depurar um fluxo

![Pausa no passo 06 mostrando os valores da primeira linha e as variáveis do fluxo](docs/imagens/depuracao-012.png)

Para experimentar, abra **Exemplos → Exemplo com decisão** e deixe **Usar formulário de teste** ligado. Selecione o passo **06 • Preencher campo**, pressione **F9** e depois **F5**. O robô para antes de preencher o nome. Confira se `cliente` e `Nome` têm o mesmo valor. Com **F10**, o nome entra no campo e o robô para antes do Tab. Com **F5**, ele termina o cadastro e volta a parar no passo 06 da próxima linha. Confira a mudança de `indice`, `Nome` e `Cidade`.

| Comando | O que acontece |
|---|---|
| F9 | Marca ou desmarca uma parada. Você também pode clicar na margem à esquerda do número ou usar o botão direito. Em **Atividades**, marque uma ação dentro do grupo. |
| Depurar · F5 | Segue até o primeiro ponto de parada que o fluxo alcançar. Sem pontos marcados, para antes da primeira ação. Durante a pausa, continua até a próxima parada ou o fim. |
| Próximo · F10 | No editor, inicia antes da primeira ação mesmo com pontos marcados. Em pausa, executa a ação destacada e para antes da próxima, inclusive dentro de um ramo ou laço. |
| Parar · Esc | Interrompe durante a pausa. Enquanto o painel estiver oculto, segure Esc para interromper. O que já foi feito em outros aplicativos permanece feito. |
| Executar | Roda o fluxo sem parar nos pontos marcados. |

O painel mostra os valores disponíveis **antes da ação**, com a origem de cada um. Se o nome se repetir, o valor do laço prevalece sobre o do fluxo, e o do fluxo prevalece sobre o da planilha. Os dados são somente para consulta. Passe o mouse sobre uma célula para ler um valor longo. Evite expor informações sensíveis ao compartilhar a tela.

Salve o fluxo para manter os pontos no campo `editor` do JSON. Para limpar as marcas, abra **Organizar painéis → Remover todos os pontos de parada**. Um ponto dentro de um ramo que o robô não percorre não provoca pausa.

**Atenção ao usar sistemas reais.** Fora do formulário de teste, depurar pode clicar, digitar, confirmar documentos e gravar na planilha. O painel fica oculto durante as ações. Ao retomar, o robô tenta reativar a janela anterior e verifica sua identidade. Se perder a janela de destino, interrompe o fluxo. A mesma janela pode mudar de aba ou campo durante a pausa. Confira o contexto antes de continuar. Em uma NF-e, a pausa na confirmação ocorre antes das verificações finais do lote e da mensagem de sucesso.

### Conferir o fluxo

Abra **Validação** no rodapé para verificar a configuração sem executar o robô. O painel aponta a primeira pendência. Quando ela corresponde a um passo, use **Ir ao passo**. Corrija o campo para atualizar a verificação. A validação não confirma a existência dos elementos na tela nem verifica os valores de todas as linhas da planilha.

**Variáveis** e **Histórico** mostram o resultado da última execução. Clique de novo na aba ativa para fechar o painel.

O editor guarda até 40 edições na sessão. Abrir outro fluxo ou trocar ou remover a planilha reinicia esse histórico. Desfazer não reverte ações executadas em programas externos ou gravações na planilha. Nomes personalizados e o estado dos blocos são salvos com o JSON. Os dados de apresentação novos ficam no campo opcional `editor` e não alteram as ações do executor. O tamanho dos painéis vale para a sessão atual.

## Aguardar Elemento

Use **Tela e janelas → Aguardar Elemento** para esperar sem clicar. O bloco tem dois ramos. Depois de executar um deles, o robô retoma o fluxo logo abaixo do bloco.

| Condição | Encontrado | Não Encontrado |
|---|---|---|
| Aparecer | O alvo atende aos critérios de presença e estabilidade | O prazo terminou antes da confirmação |
| Desaparecer | O alvo está ausente, mesmo que já estivesse ausente na primeira consulta | O prazo terminou sem confirmar a ausência |

Para uma tela de carregamento que ainda pode demorar a surgir, use primeiro **Aparecer** e, no ramo **Encontrado**, inclua **Desaparecer**. A opção **Interromper com erro** lança `TimeoutError` e impede a execução de **Não Encontrado**. O histórico registra o caminho seguido.

### Testar sem usar o ERP

1. Abra [espera.html](exemplos/espera.html) no Firefox ou Chrome e abra [espera.json](exemplos/espera.json) no Studio. Mantenha **Usar formulário de teste** desligado.
2. Execute e volte à janela do navegador na contagem regressiva. Com **Editar** visível, confira `resultado = Pronto` em **Variáveis**. O fluxo só lê a tela e define uma variável.
3. Na página, pressione **Ocultar alvo** e repita. Após 10 segundos, o valor deve ser `Tempo esgotado`.
4. Com o alvo oculto, troque a condição para **Desaparecer** e execute de novo. O valor deve voltar a `Pronto`. Para testar uma transição, use **Inverter em 6 segundos** na página.

### Indicar e ajustar o alvo

- Deixe a janela de destino atrás do Studio. Selecione **Indicar na tela** e aponte para o controle. O Studio preenche a aba do sistema atual e grava no JSON um PNG em base64. Ele pode incluir informações privadas. Confira o recorte antes de compartilhar o arquivo ou use **Remover imagem de reserva**. A captura de um novo controle substitui a imagem comum aos dois sistemas.
- Edite separadamente as abas **Windows** e **Linux** se o mesmo fluxo for usado nos dois sistemas. Nome, tipo, ID e aplicativo restringem a pesquisa quando preenchidos. Use pelo menos um nome ou ID para consultar a árvore. Se alterar o alvo manualmente, retire ou recapture a imagem anterior. Se só houver imagem para o sistema atual, a consulta visual começa na metade do prazo.
- O prazo inicial é 10000 ms e o intervalo é 200 ms. O motor usa um relógio monotônico. Cada leitura consulta a janela ativa uma vez, sem repetir a busca dentro do driver. A duração da consulta ao sistema e a resolução do temporizador do Studio podem espaçar as leituras.
- **Exigir visibilidade** considera os estados de acessibilidade e o tamanho positivo. Desmarque para contar controles presentes na árvore mesmo que ocultos. Um controle desabilitado pode estar visível. A confirmação de presença não garante um clique livre de sobreposições. A ação **Clique** mantém a verificação própria.
- **Exigir posição e tamanho estáveis** só vale para **Aparecer**. Duas leituras seguidas precisam devolver o mesmo retângulo. Uma ausência ou leitura inconclusiva reinicia a contagem.
- Se a árvore não confirmar a presença, o OpenCV procura a imagem na parte da janela ativa que está no monitor principal, a partir de 50% do prazo. Com imagem, **Desaparecer** também aguarda essa verificação antes de confirmar a ausência. Mantenha o mesmo zoom, escala e tema. A comparação usa o tamanho original. No RDP é possível fornecer um recorte pelo JSON quando a sessão não expõe controles.
- No Linux, use X11. No Lubuntu, instale `sudo apt install python3-pyatspi python3-gi at-spi2-core`. A espera pode consultar o AT-SPI2 pelo Gio se o módulo pyatspi não estiver disponível. Se o sistema bloquear coordenadas, o controle pode ser identificado sem ter visibilidade confirmada. O Studio completo continua exigindo X11. No Windows a consulta usa UI Automation via comtypes.

### Contrato JSON

O arquivo de exemplo mostra `action: wait_element` dentro de `passos`. A primeira ação inicia o nível. `next_if_found` e `next_if_timeout` apontam para IDs no mesmo nível. Nas demais ações ligadas por ID, `next` indica a continuação. Um destino nulo encerra o nível. O Studio converte os destinos em ramos ao abrir, reúne continuações comuns e renumera as ações ao salvar. Use blocos **Para cada** para repetições. Ciclos, referências ausentes e ramos incompatíveis com blocos estruturados são rejeitados.

Os seletores aceitam `name`, `automation_id`, `app` e `control_type` no Windows ou `role` no Linux. Podem usar variáveis como `{{Nome}}`. O campo opcional `target.fallback_image` aceita base64, uma URI de dados ou o caminho de uma imagem PNG, JPG, BMP ou WebP. Caminhos relativos são resolvidos a partir da pasta do fluxo ao abrir no Studio.

## Clique sob um cabeçalho fixo

Em **Clique → Elemento**, o navegador pode informar que um link está visível mesmo quando só aparece a borda. A versão 0.9.1 consulta a acessibilidade no ponto de clique e logo acima e abaixo. Se outro controle ocupa esses pontos, o robô evita o clique. A mesma proteção vale para o resultado estrutural de **Automático**, sem recorrer a imagem ou OCR para ignorar a cobertura.

- **Rolar até encontrar** refaz a busca após rolar. Com direção **Automática**, um alvo encoberto na metade superior faz o robô rolar para cima. Na metade inferior, ele rola para baixo. Ele só envia o clique depois de verificar novamente o alvo.
- **Aguardar** dá tempo para o obstáculo desaparecer. Se o alvo continuar coberto até o limite, o passo termina com erro sem clicar. **Interromper** avisa na primeira tentativa.
- **Testar sem clicar** confere a situação atual sem rolar. Na execução, consulte **Histórico** para ver quantas buscas encontraram o alvo encoberto antes do clique.

### Teste local no Chrome ou Firefox

1. Extraia o ZIP em uma pasta nova. Execute `iniciar.bat` no Windows ou `bash iniciar.sh` no Linux X11.
2. Abra `exemplos/cabecalho.html` no navegador. A página deixa uma faixa do link **Minhas disciplinas** aparecendo sob a barra superior. Mantenha essa posição.
3. Abra `exemplos/cabecalho.json` no editor. O exemplo usa **Elemento**, direção **Automática**, limite de 30 s e pausa de 0,30 s. Deixe a página ativa durante a execução.
4. Confira se o link saiu de trás da barra e a página exibiu **Disciplinas abertas**. Recarregue a página para repetir.

A proteção depende do que o aplicativo informa ao Windows UI Automation ou ao AT-SPI. Não se aplica a Ponto fixo, Texto (OCR) ou Visual (RDP). Se um ajuste X/Y levar o clique para fora do controle, a verificação de cobertura se refere ao centro do controle usado como referência. Para clicar no próprio link, mantenha X e Y em zero. Um resultado de execução concluída indica que os passos terminaram, sem comprovar que o destino abriu. Para validar a navegação, acrescente **Aguardar texto (OCR)** com um texto exclusivo da página seguinte.

## Rolagem

Use **Rolar mouse** quando souber quantos movimentos da roda precisa enviar. Para achar uma opção que pode mudar de posição, use **Clique → Se não encontrar → Rolar até encontrar**. O robô procura antes de rolar. Se o alvo já estiver visível, ele pode clicar sem mexer na roda.

![Configuração do Clique com rolagem no editor](docs/imagens/rolagem-09.png)

### Como selecionar uma opção no fim de uma lista

1. Crie um fluxo em **Novo**. Deixe **Usar formulário de teste** desmarcado. Se a lista começar fechada, adicione um **Clique** para abri-la e aguarde a abertura.
2. Adicione outro **Clique**. Em **Localizar por**, escolha **Elemento** e informe o nome da opção. Se a opção não estiver acessível pela estrutura, experimente **Texto (OCR)** ou **Visual (RDP)**. Use **Delimitar área** para limitar a busca à parte da lista em que as opções aparecem, especialmente se o texto também existir fora dela.
3. Em **Se não encontrar**, escolha **Rolar até encontrar**. Comece com **Para baixo**, pausa de **0,5 s** e limite de **30 s**. Se o alvo estiver acima, use **Para cima**. Em **Automática**, a busca tenta descer primeiro e depois sobe quando a imagem para de mudar ou passa um terço do tempo.
4. Em **Onde rolar**, escolha **Ponto indicado → Indicar onde rolar**. O editor se oculta por três segundos para você abrir a lista. Quando a tela de seleção aparecer, marque um ponto no meio das opções, dentro da área de busca. O robô posiciona o ponteiro ali e envia a roda sem clicar na barra. Se a janela mudar de lugar, marque o ponto e a área novamente.
5. Volte ao estado inicial do fluxo. Ao **Executar**, ative a janela de destino na contagem de três segundos. **Testar sem clicar** só inspeciona o que já está visível. Segure **Esc** para interromper a execução.

**Centro da área** usa o centro da região delimitada ou da janela ativa no monitor principal. **Posição do mouse** usa o local do ponteiro no início da rolagem. Em uma lista com rolagem própria, confirme que o ponteiro estará dentro dela. Aplicativos e sessões remotas podem encaminhar a roda ao controle em foco ou à página externa quando a lista chega ao fim.

### Teste local

Abra `exemplos/rolagem.html` no Firefox maximizado e depois `exemplos/rolagem.json` no Unisul RPA. O exemplo espera que o centro da janela fique sobre a lista. Execute com o navegador em foco. A página deve mostrar **Cidade selecionada • Recife**. Para testar a volta, troque o alvo por **Aracaju** e a direção por **Para cima**. A página funciona sem internet e não grava dados.

### Quantidade fixa, espera e limites

- Em **Tela e janelas → Rolar mouse**, escolha a direção, de 1 a 100 movimentos da roda, o intervalo e a posição. Essa ação não seleciona um item. A distância de cada movimento depende da configuração do sistema e do aplicativo.
- Se **Ctrl + Home** já resolve o caso, use **Pressionar tecla → Ctrl+Home** antes do clique. **Ctrl+End** vai ao fim em aplicativos que aceitam esse atalho. Deixe o foco no conteúdo desejado.
- No **Clique**, **Aguardar** repete a busca sem usar a roda. **Interromper** mantém o comportamento de uma tentativa dos fluxos anteriores. Essas opções se aplicam a Elemento, Automático, Visual (RDP) e Texto (OCR). Ponto fixo não tem alvo para procurar.
- A busca com rolagem avança um movimento por vez. O limite é de 1 a 120 segundos, com no máximo 100 movimentos. Se a região deixar de mudar, o robô pode aguardar conteúdo novo até o limite. Ele cancela o clique se detectar troca de janela, ambiguidade ou tempo esgotado. Ao terminar, consulte o **Histórico** para conferir as buscas e rolagens.
- A busca considera o que o aplicativo expõe. O robô pode pular itens se a roda avançar uma distância maior que a parte visível da lista. Ajuste o tamanho da janela ou a configuração de rolagem do sistema nesse caso. Teste primeiro em uma tela sem ações irreversíveis.

## Clique

Escolha **Novo** e adicione **Tela e janelas → Clique**. Na coluna **Propriedades**, escolha **Localizar por** e depois o **Tipo de clique** (simples, duplo ou botão direito). Para trocar de método, basta selecionar o passo no fluxo. O cartão mostra o método, o alvo e a âncora, quando definida.

![Ação Clique com o botão Editar e a âncora Beta](docs/imagens/clique-081.png)

| Localizar por | Quando usar |
| --- | --- |
| **Elemento** | Para um controle da janela ativa. O editor escolhe UI Automation no Windows e AT-SPI no Linux X11. Confere os campos preenchidos de aplicativo, tipo acessível, ID e nome. É a opção inicial. |
| **Texto (OCR)** | Para o antigo **Clicar em texto**. Procura palavras no monitor principal ou na área indicada, com Tesseract local. |
| **Ponto fixo** | Para o antigo **Clicar no ponto**. Use **Marcar ponto na tela** e mantenha a janela na mesma posição. |
| **Visual (RDP)** | Para imagens e textos em uma sessão remota visível. Procura um recorte idêntico na janela ativa e pode recorrer ao OCR. |
| **Automático** | Para tentar primeiro a estrutura e depois a imagem ou o OCR quando o alvo estiver ausente. A busca visual não confere ID nem tipo. Um aplicativo especificado precisa ser confirmado pela estrutura. |

O editor reconhece os três formatos antigos de clique. Os passos da versão 0.8 com **Estrutura (Linux)** aparecem como **Elemento**. Ao alternar entre ponto e texto, é possível recuperar as configurações anteriores durante a edição. O JSON salva o passo no formato do método escolhido. Guarde uma cópia do fluxo original antes de editá-lo.

### Primeiro teste no Windows

1. Extraia o ZIP em uma pasta nova. Execute **iniciar.bat**. O instalador inclui `comtypes` no ambiente Python do Windows. Para uma primeira instalação, confira também a seção [Windows](#windows).
2. Abra `exemplos/alvos.html` no navegador. Mantenha a página visível no monitor principal, logo atrás do editor. Comece com escala de 100%. Deixe **Usar formulário de teste** desmarcado.
3. Em **Clique → Elemento**, use **Indicar controle na tela** e selecione **Cadastrar**. Confira o nome, o tipo, o executável e o ID, se disponível. Use **Testar sem clicar** para ver a posição. Ao executar, ative a página durante a contagem de três segundos. O botão deve mudar para **Pronto**.
4. Para verificar o leitor sem enviar nenhum clique, feche o editor e rode `.\.venv\Scripts\python.exe -m testes.graficos.teste_windows` no terminal da pasta extraída. Use `.venv-unisul` se essa for a pasta escolhida pelo inicializador. O teste abre uma janela local com dois botões **Editar**, procura o da linha Beta e confere a correspondência aproximada. Deixe a janela em foco até terminar.

A acessibilidade varia entre aplicativos. Use o editor e o alvo com o mesmo nível de permissão. Ao levar um fluxo do Linux para o Windows, indique o controle novamente se os atributos mudarem. O Firefox pode aparecer como `Firefox` em um sistema e `firefox.exe` no outro. O leitor consulta a janela ativa e ignora controles ocultos e campos identificados como senha. Para acessar uma área de trabalho remota pelo cliente RDP, selecione **Visual (RDP)**.

### Teste no Firefox do Lubuntu

1. Se o editor já funcionava, instale os componentes de acessibilidade com `sudo apt install at-spi2-core python3-gi`. Para uma instalação do zero, consulte [Primeiro teste na VM](#primeiro-teste-na-vm). Use X11 com escala de 100%. Abra o editor com `bash iniciar.sh`.
2. Abra `exemplos/alvos.html` no Firefox local. Volte ao editor e use **Abrir** para carregar `exemplos/clique-inteligente.json`. O fluxo contém só um clique de teste, no botão **Cadastrar**.
3. Selecione a ação e use **Testar sem clicar**. Confira o método, o retângulo do alvo e o ponto vermelho. Para testar o clique de verdade, escolha **Executar** e confirme. Você tem três segundos para ativar o Firefox. O botão deve mudar para **Pronto**. Recarregue a página para repetir.
4. Experimente **Indicar controle na tela**. Quando a imagem da janela aparecer, clique no segundo **Editar** para preencher os atributos. A indicação só seleciona o controle. Como os dois botões são iguais, **Testar sem clicar** deve avisar que existe mais de um alvo.
5. Em **Texto da âncora**, digite `Beta` e deixe **À esquerda**. Teste de novo. O alvo deve ser o botão da segunda linha, à direita de Beta. Ao executar, a página exibe **Linha Beta selecionada**. O histórico do editor informa o método e as coordenadas usadas.

Se o Firefox não expuser a página, confira a acessibilidade da sessão e reinicie o navegador. Para consultar o estado do AT-SPI, use o primeiro comando abaixo. Se a resposta for `false` e quiser ativá-lo para a sua sessão, use o segundo. O editor não muda essa configuração.

```bash
gdbus call --session --dest org.a11y.Bus --object-path /org/a11y/bus --method org.freedesktop.DBus.Properties.Get org.a11y.Status IsEnabled
gdbus call --session --dest org.a11y.Bus --object-path /org/a11y/bus --method org.freedesktop.DBus.Properties.Set org.a11y.Status IsEnabled '<true>'
```

O seletor usa os atributos que o aplicativo expõe ao sistema operacional. Não lê diretamente o DOM, a URL ou um caminho XML. A página, o navegador e a distribuição podem expor atributos diferentes. Se o tipo do botão variar, indique o controle de novo. Uma consulta incompleta ou grande demais interrompe a busca. Para interfaces desenhadas ou com pouca informação acessível, experimente **Visual (RDP)**.

### Uso em uma sessão RDP

1. Deixe a sessão remota aberta, visível e desbloqueada. No editor local, escolha **Visual (RDP)**. O cliente RDP mostra os pixels da tela remota, sem fornecer a árvore dos controles de dentro da sessão.
2. Para um ícone, use **Capturar imagem** e arraste em torno de um detalhe estável e exclusivo, entre 6 × 6 e 480 × 240 pixels. **O recorte fica salvo no JSON**. Não inclua dados sensíveis. Mantenha o zoom, o tema e a escala. A compressão do RDP ou uma mudança de cor pode impedir a correspondência exata.
3. Para um botão com legenda, digite **Nome ou texto do alvo** ou use **Indicar texto na tela**. Confira a grafia reconhecida. Se houver uma imagem e um texto, o texto serve de alternativa quando a imagem não aparecer. O OCR exige palavras na mesma linha e confiança mínima de 75 por palavra. Não há modelo de IA para reconhecer ícones.
4. Em **Delimitar área de busca**, inclua o alvo e a âncora. Essa área é fixa no monitor. Se a janela mudar de lugar, limpe ou refaça a área. Teste com **Testar sem clicar** antes de executar.

### Como evitar cliques errados

- O seletor **Estrito** exige igualdade dos atributos preenchidos. **Aceitar nome aproximado** só é usado se não houver correspondência exata. Tolera variações no nome com similaridade mínima de 88%, preservando os números. Tipo e ID continuam exatos. Para operações sensíveis, prefira o modo Elemento com a aproximação desligada.
- A âncora deve ser única e estar alinhada na linha ou coluna do alvo. No modo visual, a âncora precisa ser legível por OCR. O nome e a âncora aceitam variáveis como `{{Cliente}}`. A prévia usa a primeira linha da planilha e os resultados disponíveis.
- Escolha clique simples, duplo ou com botão direito. O ajuste X/Y em pixels parte do centro do resultado. Por exemplo, para clicar num campo sem nome à direita de um rótulo, localize o rótulo e ajuste X. Confira o ponto final na prévia.
- Se restarem dois alvos, o robô para. Em Elemento, Visual e Automático, ele também verifica se a janela ativa e os pixels próximos ao ponto de clique mudaram durante a busca. A detecção pode errar ou deixar de ver outros alvos. Use **Controlar janela → Ativar** com um título exclusivo e, se necessário, **Aguardar texto (OCR)** antes do clique. Segure **Esc** para interromper.

## Importar CSV do Excel

No Excel Online, prefira **CSV UTF-8** para leitura ou **XLSX** para lançar NF-e e atualizar a coluna Registro. O CSV comum exportado em Windows-1252 também pode ser importado desde a versão 0.7.2.

Ao ler um CSV sem marcador de codificação, o editor tenta UTF-8 primeiro. Se um caractere impedir a leitura, tenta Windows-1252 desde o início do arquivo. Arquivos com marcador de UTF-8 ou UTF-16 seguem a codificação indicada. A importação mantém o arquivo original intacto.

Confira os acentos, os códigos e os valores antes de executar. Se a origem usar outra codificação ou houver caracteres estranhos, exporte novamente em **CSV UTF-8**. Use vírgula, ponto e vírgula ou tabulação como separador. Em um CSV separado por vírgulas, coloque valores como `"1287,50"` entre aspas.

## Importar uma planilha do LibreOffice Calc

Se a versão 0.6 mostrou “Arquivo não é ZIP”, não compacte o arquivo. A estrutura interna do XLSX usa ZIP. Desde a versão 0.7.1, o editor verifica o formato ao importar e informa se uma planilha anterior continua selecionada após uma falha.

1. Abra o original no Calc. Confira se a primeira aba tem os cabeçalhos e os dados esperados.
2. Pressione **Ctrl+Shift+S**. Em **Tipo**, escolha **Excel 2007–365 (.xlsx)** ou **Excel 2007–2021 (.xlsx)**, conforme a versão. Ative a extensão automática e use outro nome em uma pasta local. Confirme o uso do formato Excel se o Calc perguntar. Guarde o original.
3. Feche o Calc. Importe o novo arquivo no Unisul RPA. Ignore arquivos que começam com `~$` ou `.~lock.`. Não basta trocar o nome de um arquivo ODS, CSV ou XLS para XLSX. O programa não abre pastas de trabalho com senha de abertura.
4. Confira o nome da planilha selecionada e os dados antes de executar. Para NF-e, use **Ver notas pendentes** e **Simular em cópia**. Verifique datas, zeros à esquerda e totais calculados. Se houver uma execução pendente, resolva-a no ERP antes de trocar a base, evitando duplicatas.

Para verificar a instalação sem dados reais, importe `exemplos/notas.xlsx`. A tabela tem oito linhas de dados e duas notas pendentes. O bloco **Para cada NF-e** requer XLSX. Para dados gerais, **Escrever célula** também aceita CSV.

## Organizar o fluxo com Atividades

Em **Exemplos → Atividades**, o fluxo *Cadastro por etapas* usa um formulário local e três contatos fictícios. Deixe **Usar formulário de teste** ligado. Recolha todos os grupos e clique em **Executar** para conferir os três cadastros.

![Atividades com grupos abertos e recolhidos](docs/imagens/atividades-07.png)

1. Escolha **Lógica → Atividades**. Escreva o **Nome do grupo** em **Propriedades**. Para renomear depois, clique com o botão direito e escolha **Renomear** ou selecione o grupo e pressione **F2**.
2. Clique em **Adicionar ao grupo** e escolha uma ação. Para mover um passo existente, arraste-o até o centro da linha do grupo. Uma borda vermelha indica que o passo ficará dentro do grupo. As bordas superior e inferior inserem antes e depois. Outra opção é clicar com o botão direito no passo e escolher **Mover para outro bloco**.
3. Use a seta ao lado do nome ou as teclas **←** e **→** para recolher e expandir. Em telas largas, o contador mostra quantos passos estão visíveis. A numeração permanece a mesma do histórico. **Recolher mantém todas as ações ativas.** O editor salva o nome e o estado de cada grupo no JSON.
4. Você pode aninhar grupos, copiar e duplicar o conjunto ou colar uma ação em um grupo fechado com **Colar dentro**. O grupo se abre ao receber um passo. **Colar** insere depois do grupo. O limite de oito níveis e 500 passos inclui os próprios grupos.

Por exemplo, dentro de **Para cada NF-e**, crie os grupos *Criar documento*, *Importar XML* e *Conferir e confirmar*. O último passo executável ainda precisa ser o clique de confirmação ou Enter. O teste de confirmação do ERP e a gravação de Registro continuam valendo com os grupos recolhidos.

## Correção do inicializador Linux

Extraia o ZIP completo, incluindo a pasta `instalador`. Na pasta que contém `iniciar.sh`, execute `bash iniciar.sh` sem sudo. Se faltar o pip na pasta `.venv`, o programa instala uma cópia local antes de verificar as dependências. O Python do sistema permanece inalterado. O primeiro download das bibliotecas do editor ainda requer internet.

O arquivo `instalador/pip-26.3-py3-none-any.whl` vem do pacote ensurepip do CPython 3.15.2. As licenças do pip e de seus componentes estão no próprio arquivo, em `pip-26.3.dist-info/licenses/`.

## Primeiros passos

Extraia o ZIP em uma pasta nova. No Windows, abra **iniciar.bat**. No Linux, abra a pasta **Unisul-RPA** no terminal de uma sessão X11 e execute **bash iniciar.sh**. A primeira instalação precisa de internet. Mantenha os arquivos SVG na pasta do programa.

[Ver a interface atual](#novo-editor-de-fluxos)

- O cabeçalho reúne **Novo**, **Abrir**, **Salvar** e o menu **Exemplos**. O botão vermelho **Executar** inicia o fluxo. Deixe **Usar formulário de teste** ligado para a demonstração com contatos.
- Use **Ctrl+F** para buscar uma ação por nome, inclusive sem acentos. Clique para inserir depois do passo selecionado ou arraste para a posição desejada. **Ctrl+N**, **Ctrl+O** e **Ctrl+S** criam, abrem e salvam fluxos.
- A linha destacada em vermelho indica o passo selecionado. Os recuos mostram quais ações pertencem a cada ramo. Edite no painel **Propriedades** e use o menu de três pontos ao lado do número para mover ou excluir.
- Para abrir um fluxo antigo, use **Abrir** e escolha seu JSON. Preserve a planilha e os avisos de pendência da versão anterior. Se o arquivo de dados mudou de pasta, importe-o novamente.

## Editar com o botão direito

Clique com o botão direito em um passo já inserido. O menu atua na linha clicada, mesmo que outra estivesse selecionada. Os mesmos comandos aparecem no menu de três pontos em **Propriedades**.

[Ver a interface atual](#novo-editor-de-fluxos)

| Comando | Atalho | Resultado |
|---|---|---|
| Duplicar | Ctrl+D | Insere uma cópia logo abaixo do passo e mantém a cópia anterior disponível para colar. |
| Copiar | Ctrl+C | Guarda o passo no editor, com as configurações e todos os passos internos. |
| Colar | Ctrl+V | Insere uma cópia independente logo depois do passo selecionado. |
| Excluir passo | Delete | Remove o passo. Se o bloco tiver ações internas, pede confirmação antes de excluir. |

Para colar no fim de um ramo, clique com o botão direito em **Então**, **Senão** ou **Repetir** e escolha **Colar**. Isso funciona inclusive com o ramo vazio. Para colar no fim do fluxo ou em um fluxo novo, use a faixa **Adicionar ao fluxo principal**.

Os atalhos valem quando o foco está na lista de passos. Nos campos de texto, continuam editando o texto. A cópia fica na memória desta janela até copiar outro passo ou fechar o programa. Você pode abrir outro fluxo na mesma janela e colar nele. A planilha de origem não é copiada.

As cópias mantêm os nomes das variáveis, as coordenadas e os caminhos do original. Revise esses dados antes de executar. Cada fluxo aceita apenas um bloco **Para cada NF-e**, no nível principal. Para reutilizar esse bloco, copie-o para um fluxo sem outro laço de planilha.

## Para cada NF-e

### Teste de dois minutos sem acessar o ERP

1. Extraia o ZIP em uma pasta nova. Abra **iniciar.bat** no Windows ou rode **bash iniciar.sh** no Linux. Instale os pré-requisitos indicados abaixo.
2. No menu **Exemplos**, escolha **Notas fiscais**. A planilha de teste será carregada. Selecione **Para cada NF-e**. Role o painel da direita se necessário.
3. Clique em **Ver notas pendentes**. Dos oito IDs, entram apenas **1 e 4**. O 2 contém Sim, o 5 contém OK e os outros quatro ainda não têm número de nota.
4. Escolha **OK** ou **LANÇADO** e clique em **Simular em cópia**. Abra o novo arquivo `SIMULACAO-…xlsx` indicado na mensagem. Apenas G2 e G5 receberam a marca. O original permanece como estava. A simulação testa o filtro e a gravação em uma cópia, sem executar os passos da tela. Mantenha essa cópia separada da base real.

![Bloco Para cada NF-e e opções de teste](docs/imagens/notas-05.png)

O exemplo contém três variáveis para começar a configurar o fluxo. A mensagem de sucesso, a área do OCR e os cliques dependem da tela do seu ERP. Enquanto faltarem esses dados, **Executar** fica protegido pela validação. Use os dois botões de teste acima.

### Como montar o fluxo

- Use um XLSX local, com os cabeçalhos na primeira linha da primeira aba. No modelo, a ordem é `ID`, `NumNota`, `DataValidade`, `Valor01`, `Valor02`, `Total`, `Registro`. As duas parcelas são opcionais. O exemplo soma as parcelas com uma fórmula. O robô usa o total já calculado e salvo pelo Excel ou LibreOffice. Recalcule, salve e **feche a planilha** antes de executar. Trabalhe em um arquivo local, sem edição simultânea ou sincronização durante o lote.
- O bloco percorre a planilha na ordem das linhas, mesmo com filtros. IDs podem ter lacunas e precisam ser únicos. Qualquer conteúdo em Registro, incluindo zero ou um espaço, faz a linha ser ignorada. Linhas sem NumNota também são ignoradas. O Unisul RPA valida o ID, a data e o total dos pendentes antes de iniciar. Evite fórmulas em Registro e não mescle células nem proteja a aba.
- Adicione a abertura do programa e a entrada no portal no fluxo principal, antes de **Para cada NF-e**. Use esse bloco uma única vez, fora de outros laços. Coloque em **Repetir** somente os passos de uma nota. A opção de formulário de teste deve ficar desmarcada para execução real.
- Para lançar a nota, crie um documento, preencha `{{DataValidade}}`, salve e aguarde o elemento que indica que a importação está disponível. Use `{{NumNota}}` para localizar o XML. Se os nomes corresponderem exatamente ao número, pode preencher o caminho da pasta seguido de `{{NumNota}}.xml`. Use o caminho válido na máquina em que o robô roda. O bloco não procura automaticamente arquivos nomeados pela chave de acesso. Salve códigos com zeros à esquerda em formato de texto.
- Aguarde a importação, confira o documento e use `{{Total}}` no campo apropriado. Dentro do bloco, a data segue o padrão `18/10/2026` e o valor é escrito como `689133,08`. O Unisul RPA não compara automaticamente o XML com o lançamento. Valide o procedimento em homologação, primeiro com uma única nota.
- Termine o bloco com o clique que confirma o documento ou com Enter se esse for o atalho correto. No bloco, digite a **mensagem completa e exclusiva de sucesso** em uma linha e delimite apenas a área onde ela aparece. Se a mensagem incluir o número da nota, use `{{NumNota}}`. Pontuação e espaços entre palavras importam. Não use textos genéricos como OK, Salvar ou Confirmar. **Testar sem clicar** permite conferir a leitura do texto na tela.
- O Unisul RPA verifica se a mensagem já estava visível antes da última ação. Se já estava, interrompe. Depois da ação, espera o texto na região indicada e exige confiança de pelo menos 80 na leitura. O reconhecimento visual pode errar e não consulta a base do ERP. Garanta que a tela volte ao estado adequado antes da próxima nota.
- Após o retorno esperado, o Unisul RPA encontra a linha pelo ID, prepara uma gravação temporária, confere os registros e substitui o XLSX antes de passar ao próximo ID. Ele relê o arquivo ao iniciar cada execução. Cada lote com notas cria uma cópia `…-antes-…xlsx` ao lado do arquivo original antes de começar. Nunca use o backup como fila sem conferir os lançamentos já efetuados.

### Se o lote parar

O Unisul RPA mantém um aviso `.trilha-pendente.txt` enquanto uma nota está em andamento. Em caso de interrupção, consulte a nota no ERP e use [Revisar interrupção](#revisar-uma-interrupção). A execução permanece bloqueada até a conferência.

A demonstração de NF-e foi validada contra uma janela local de teste no Linux X11 com Tesseract e Python 3.12 e 3.15. A instalação no Windows e a tela real do Sankhya ainda precisam de validação.

## Demonstração com contatos

Extraia o ZIP em uma pasta nova. No Windows, abra **iniciar.bat**. No Linux, abra um terminal dentro da pasta Unisul-RPA e execute **bash iniciar.sh**. A instalação inicial exige internet. Para os pré-requisitos, veja as seções Windows e Primeiro teste na VM.

O fluxo **Cadastro com verificação** vem aberto. Mantenha **Usar formulário de teste** marcado e clique em **Executar**. O Unisul RPA procura “Cadastrar”, grava o resultado em `encontrado` e decide o que fazer. Se encontrou o texto, percorre a planilha e cadastra os três contatos fictícios. No fim, abra **Histórico** para ver os ramos executados e **Variáveis** para conferir os últimos valores em memória. Mantenha **Esc** pressionado para interromper.

**Experimente o caminho alternativo.** No primeiro passo, troque “Cadastrar” por um texto que não existe e reduza o limite para 2 segundos. Mantenha desmarcada a opção **Parar se o tempo esgotar**. Ao executar, nenhum cadastro será feito. Feche o aviso e confira em **Variáveis** os valores `encontrado = não` e `status = Botão ausente`. No menu **Exemplos**, use **Exemplo com decisão** para restaurar o original.

**Veja as duas decisões na mesma execução.** Abra `exemplos/dois-ramos.json` e aceite carregar a planilha de exemplo. O fluxo verifica se “Cadastrar” está visível e compara a cidade de cada linha com Belém. Para o registro de Belém, acrescenta “Norte” ao nome. Para os demais, acrescenta “Outras”. A opção **Exemplo simples** do menu **Exemplos** mantém a demonstração linear da versão anterior.

## Aguardar e verificar elementos

- **Aguardar texto (OCR)** repete a leitura até detectar um texto visível. O limite inicial é 20 segundos, ajustável de 0,1 a 600 s. A ação funciona em qualquer ponto do fluxo e não clica. Com **Parar se o tempo esgotar** marcado, a ausência encerra a execução. Desmarque para poder tratar a ausência no Senão.
- **Verificar elemento** faz uma única captura e devolve o resultado. Use quando quiser decidir imediatamente, sem esperar o carregamento.
- No campo **Texto a localizar**, digite a expressão ou use **Indicar texto na tela** e arraste sobre ela. Use **Delimitar área** para buscar em uma região fixa. A busca padrão usa o monitor principal. Na demonstração, o botão Cadastrar é a região padrão. **Testar sem clicar** faz uma prévia com a primeira linha disponível e as últimas variáveis. A prévia não roda os passos anteriores.
- O resultado é o texto `sim` ou `não`. Dê um nome distinto a cada resultado que quiser preservar. Para aguardar e depois clicar, adicione **Clique → Texto (OCR)** no ramo Então com o mesmo alvo e a mesma área. O clique procura novamente o alvo para acompanhar mudanças de posição.
- A busca usa OCR local e exige texto legível na mesma linha. Uma ocorrência ambígua, leitura de baixa confiança ou erro do Tesseract interrompe o fluxo. Ícones sem legenda e elementos invisíveis não são identificados. Prefira uma região pequena para tornar a leitura mais rápida e reduzir falsos positivos.

## Montar decisões e repetições

1. **Definir variável** guarda texto. Por exemplo, nome `cliente` e valor `{{Nome}} de {{Cidade}}`. Insira `{{cliente}}` em **Preencher campo**. Não use chaves no campo de nome. Use nomes sem espaços e diferentes das colunas, pois uma variável de mesmo nome tem prioridade. Para atualizar o valor, use uma nova atribuição com o mesmo nome.
2. Em **Se / Senão**, preencha o valor a verificar com `{{encontrado}}`, escolha **Igual a** e compare com `sim`. Clique em **＋ Então** e escolha uma ação à esquerda. Faça o mesmo em **＋ Senão**. Um dos ramos pode ficar vazio. O fluxo continua depois do bloco. Comparações de texto ignoram maiúsculas e espaços nas pontas. Comparações numéricas aceitam vírgula ou ponto decimal, sem separador de milhar.
3. Em **Para cada**, escolha **Linhas da planilha** ou **Lista de valores**. Na lista, separe os valores com `|`, por exemplo `Sul | Norte | Centro`. Use `{{item}}` ou o nome escolhido dentro do bloco. `{{indice}}` começa em 1 e acompanha o laço mais interno. As colunas de cada linha são acessíveis dentro do laço da planilha.
4. Quando houver **Para cada** de planilha, o fluxo principal roda uma vez e cada bloco desse tipo percorre as linhas selecionadas quando alcançado. A opção antiga **Repetir por registro** fica desativada para evitar repetição dupla. Variáveis definidas no corpo persistem entre iterações. No modo antigo, cada repetição do fluxo inteiro começa com variáveis vazias.
5. Arraste uma ação ou bloco para a faixa **Então**, **Senão**, **Repetir** ou **Fluxo principal** para colocar no final. Solte sobre a metade superior ou inferior de uma linha para inserir antes ou depois. Também é possível selecionar uma faixa e clicar na ação ou usar o menu de três pontos do passo. Há suporte para até oito níveis e 500 ações. Um bloco não pode entrar dentro de si mesmo.

**Compatibilidade.** A prévia 0.20 abre fluxos JSON do Unisul RPA 0.5 a 0.19 e das versões 0.1 a 0.4 do Trilha. Os arquivos com passos desativados usam o formato 3. Os demais mantêm o formato 2. Elementos salvos pelo inspetor com alternativas exigem a prévia 0.18 ou posterior. Registrar mensagem e as novas opções de diálogo exigem a 0.17 ou posterior. Os recursos de navegador e elementos reutilizáveis exigem a 0.16 ou posterior. Fluxos com conferência de XML exigem a 0.15 ou posterior. As ações de célula, o filtro e os comandos de laço exigem a versão 0.14 ou posterior. O bloco Tratar erro exige a versão 0.13 ou posterior. Fluxos com Aguardar Elemento exigem a versão 0.10 ou posterior. A espera antiga por OCR mantém o tipo `until` e aparece como Aguardar texto (OCR). Para abrir fluxos com rolagem, espera integrada ou os novos atalhos, use a versão 0.9 ou posterior. Para abrir novos fluxos com o método Elemento, use a versão 0.8.1 ou posterior. As versões anteriores à 0.7 não reconhecem o bloco Atividades. Salve com outro nome para manter uma cópia compatível com editores antigos. Os valores definidos na execução ficam disponíveis em memória até abrir outro fluxo ou executar de novo. Evite dados sensíveis.

## Controlar uma janela

Use **Controlar janela → Escolher janela** ou informe parte do título. O controle procura entre janelas do sistema pelo título, sem distinguir maiúsculas. Use **Título exato** se houver nomes semelhantes. Duas janelas correspondentes interrompem a ação. O limite inclui a procura e a confirmação do estado solicitado.

- **Aguardar** espera uma janela existir, inclusive minimizada. Para interagir com ela, use **Ativar** em seguida.
- **Ativar**, **Maximizar** e **Restaurar** verificam se a janela ficou em primeiro plano. Se ela perder o foco antes de uma ação de teclado, clique ou espera por texto, o fluxo para. Essa proteção termina ao abrir outro aplicativo, minimizar, fechar ou selecionar outra janela para ativação.
- **Minimizar** recolhe a janela. **Fechar** pede um fechamento normal, sem forçar o encerramento nem aceitar mensagens de salvamento. Se um diálogo aparecer, o programa pode continuar aberto.
- O OCR continua pesquisando na área de tela escolhida. O controle de foco não limita as coordenadas dos cliques aos limites da janela. Em Linux, use um gerenciador X11 com EWMH, como Xfwm. No Windows, o sistema pode impedir que uma janela receba foco. O Unisul RPA para se não conseguir confirmar a ativação.

Exemplo de ordem para uma aplicação externa — **Usar aplicativo → Controlar janela (Ativar) → Aguardar texto (OCR) → Se / Senão**. Teste com uma janela descartável e dados fictícios antes de executar sobre registros reais.


## Usar aplicativo

Extraia a prévia 0.20 em uma pasta nova para preservar seus fluxos. Abra `iniciar.bat` no Windows ou `bash iniciar.sh` no Linux. Você pode carregar fluxos JSON anteriores. O instalador já escolhe o PySide6 compatível com a versão do Python. Se for a primeira instalação, consulte as seções de Linux e Windows abaixo.

**Para um teste rápido**, clique em **Abrir** e selecione `exemplos/abrir-windows.json` (Bloco de Notas) ou `exemplos/abrir-linux.json` (Mousepad). Os dois exemplos têm apenas o passo de abertura. Confira o caminho, clique em **Executar** e confirme. Se o programa não estiver instalado nesse local, escolha outro executável na sua máquina.

**Para montar um fluxo novo**

1. Clique em **Novo** e depois em **Usar aplicativo**, no topo da lista de ações. Deixe **Usar formulário de teste** desmarcado. A demonstração interna bloqueia a abertura de outros programas.
2. Clique em **Escolher programa** e selecione um executável local. No Windows, escolha o arquivo `.exe`, como `C:\Windows\System32\notepad.exe`. No Linux, escolha um arquivo com permissão de execução, como `/usr/bin/mousepad`. Também é possível colar o caminho absoluto, sem aspas. São aceitos espaços e acentos. Atalhos .lnk e .desktop, argumentos e variáveis de planilha no caminho não são suportados.
3. **Testar abertura** inicia o programa sozinho após confirmação. Feche a janela de teste antes de executar o fluxo para evitar uma segunda abertura.
4. Ajuste **Espera após abrir** (padrão de 2 segundos). Opcionalmente, em **Aguardar texto na tela**, digite uma expressão que só apareça quando a tela estiver pronta. Depois da espera inicial, o OCR procura essa expressão no monitor principal por até 20 segundos, sem clicar. Se faltar o texto, houver ambiguidade ou a confiança for baixa, o fluxo para. Deixe o campo vazio para usar apenas a espera fixa.
5. **Abrir só no primeiro registro** vem marcado. Ao repetir o fluxo para a planilha, o Unisul RPA pula esse passo nas linhas seguintes. Desmarque se quiser solicitar uma abertura por registro. Cada acionamento de **Executar** inicia um novo ciclo, mesmo se já houver uma janela aberta. O próprio aplicativo pode reutilizar uma janela.
6. Acrescente os próximos passos. Por exemplo, clique em um campo vazio e preencha com `{{Nome}}`. Salve o fluxo. Ao trocar de máquina ou sistema operacional, selecione o executável correspondente novamente.

O Unisul RPA apresenta os caminhos e a regra de abertura antes de executar. Só confirme programas confiáveis. O OCR procura texto no monitor inteiro e pode encontrar palavras de outra janela. Para verificar o foco, inclua Controlar janela e escolha Ativar com um título exclusivo. Prefira um rótulo exclusivo e teste com dados fictícios. Segurar Esc interrompe o fluxo e deixa o programa aberto.

![Configuração da ação Usar aplicativo](docs/imagens/aplicativo-05.png)

## Primeiro teste na VM

1. Use uma sessão gráfica X11, como o Xfce no Debian 12/13 ou no Xubuntu 24.04. Recomendo começar com um monitor em 1280 × 800 ou maior e escala de 100%. Deixe a sessão desbloqueada. Abra o terminal **dentro da VM**. O comando `echo "$XDG_SESSION_TYPE"` deve mostrar `x11`. Se mostrar `wayland`, encerre a sessão e selecione Xorg ou Xfce na tela de entrada.
2. Extraia o ZIP para uma pasta local com permissão de escrita. Abra o terminal na pasta **Unisul-RPA**, onde está o arquivo `iniciar.sh`. Instale os pré-requisitos no Debian ou Ubuntu.

```bash
sudo apt update
sudo apt install python3 python3-venv python3-gi python3-pyatspi at-spi2-core tesseract-ocr tesseract-ocr-por libgl1 libegl1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-image0 libxcb-render-util0 libxcb-xinerama0
bash iniciar.sh
```

3. A primeira abertura baixa os pacotes Python para uma pasta local chamada `.venv`. Nas próximas vezes, rode apenas `bash iniciar.sh`. Use seu próprio usuário, sem sudo para abrir o editor.
4. Mantenha **Usar formulário de teste** marcado. O fluxo **Cadastro com verificação** já vem aberto. Clique em **Testar sem clicar** no passo 1 para ver o retângulo vermelho em torno do texto e a mira vermelha. Feche a prévia e clique em **Executar**. Evite usar o mouse e o teclado até o fim.
5. Confira os registros de Lúcia Reis, Caio Lima e Ana Sá. O formulário guarda os dados em memória e o resumo aparece ao final. O botão **Histórico** exibe os passos da última execução. Para interromper, mantenha **Esc** pressionado até o editor retornar. A janela de destino também pode receber essa tecla.

## Automatizar outra janela

Comece com uma janela de teste, sem envios ou alterações importantes. O Unisul RPA controla a sessão gráfica ativa. Antes de rodar, confira o foco, as ações, a posição das janelas e o conteúdo da planilha. Os passos já executados permanecem feitos se houver interrupção.

1. Deixe a janela de destino visível atrás do editor no monitor principal. Escolha **Novo**. O formulário interno fica desativado. Dê um nome ao fluxo no topo do painel central.
2. Para um clique fixo, adicione **Clique → Ponto fixo → Marcar ponto na tela**. O editor se oculta. Clique uma vez no local desejado. Essa marcação apenas grava as coordenadas. Escolha clique simples, duplo ou direito.
3. Para procurar um texto que pode mudar de posição, adicione **Clique → Texto (OCR) → Indicar texto na tela**. Arraste sobre as palavras do botão, por exemplo “Cadastrar”. Confira e corrija o texto lido. Você também pode digitá-lo. Use **Esc** para cancelar a seleção.
4. Por padrão, a busca por OCR percorre o monitor principal a cada execução. **Delimitar área** restringe a busca a um retângulo fixo. Deixe margem para a movimentação esperada. Se quiser clicar no campo ao lado de um rótulo, ajuste X e Y em pixels a partir do centro das palavras. X positivo vai para a direita e Y positivo para baixo. Use **Testar sem clicar** para conferir a posição. A mira fica visível quando o ponto está dentro da área mostrada.
5. Adicione **Preencher campo** após focar um campo com um clique ou com Tab. Insira um texto fixo ou uma coluna da planilha. A opção de substituir seleciona o conteúdo anterior. Um valor vazio nesse modo apaga o conteúdo. Para navegar em listas com teclado, experimente **Pressionar tecla → Baixo**, depois **Enter**. **Selecionar tudo** envia Ctrl+A. Acrescente **Aguardar** se o aplicativo levar tempo para responder.
6. As ações entram após o passo selecionado. Use o menu de três pontos do painel de propriedades para reordenar. **Salvar** escreve um arquivo JSON local. **Abrir** carrega os passos e pede confirmação para abrir a planilha associada quando a encontra. Ao mover o fluxo entre máquinas, importe a planilha novamente se necessário e refaça as coordenadas fixas.
7. Teste com uma única linha. Ao clicar em **Executar** e confirmar, você tem 3 segundos para focar a janela de destino. Para restringir o foco, use Controlar janela antes das ações de entrada.

## Planilhas

Importe um **CSV em UTF-8, Windows-1252 ou UTF-16 com marcador** separado por vírgula, ponto e vírgula ou tabulação, ou a **primeira aba de um XLSX**. Use nomes únicos na primeira linha. Para preservar zeros iniciais, salve os códigos como texto no Excel. Fórmulas usam o último resultado calculado e salvo na planilha. O Unisul RPA não recalcula o arquivo. As ações Escrever célula e Para cada NF-e podem gravar na planilha durante a execução.

Clique no nome da planilha para ver até 100 registros. Use **Inserir coluna** ou escreva, por exemplo, `{{Nome}} mora em {{Cidade}}`. Respeite os nomes das colunas. Sem ações de célula ou laços de planilha, **Repetir por registro** executa a sequência inteira para cada linha não vazia. Desmarcado, usa somente a primeira. O editor lê os dados ao importar ou abrir o fluxo. Importe de novo se editar a planilha durante a sessão.

## Windows

Use CPython padrão de 64 bits, da versão 3.10 até a 3.15, com o inicializador `py` e Tesseract 5 com o idioma português. O projeto [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) lista opções de instalação para Windows. Inclua a pasta do programa no PATH ou use `C:\Program Files\Tesseract-OCR`. Confirme com `tesseract --list-langs` se estiver no PATH. Extraia o pacote e abra **iniciar.bat**. Não compartilhe a pasta .venv entre Windows e Linux. A primeira instalação requer internet.

### Correção da instalação no Windows

Se a versão anterior falhou com a mensagem `No matching distribution found for PySide6-Essentials==6.9.3`, extraia esta versão em outra pasta e abra `iniciar.bat`. Pode manter o Python já instalado. O instalador seleciona o PySide6 6.12.1 para Python 3.14 e 3.15 e mantém o 6.9.3 para versões anteriores. O pip pode exibir `Ignoring` para o pacote do outro grupo de versões e para `python-xlib`, exclusivo do Linux. Isso é esperado.

## Limites e cuidados

- O reconhecimento é visual, por palavras na mesma linha, sem distinguir caixa ou acentos. Pontuação importa. A execução para se o texto não for detectado, se o motor detectar várias ocorrências ou se a menor confiança de palavra for inferior a 50 na escala do Tesseract. Ele pode errar ou deixar de ver uma repetição. Para um ícone sem texto, use **Clique → Visual (RDP)** com um recorte ou **Clique → Ponto fixo**.
- O OCR roda localmente em português, com inglês como alternativa se faltar o modelo português. As capturas são processadas em memória. A busca não acompanha a estrutura interna de botões nem garante que o clique teve o efeito esperado.
- O preenchimento usa Ctrl+V. O Unisul RPA tenta restaurar o texto anterior da área de transferência, mas formatos como imagens podem se perder. Outros aplicativos e gerenciadores de histórico podem ler os dados copiados. Evite senhas e informações sensíveis. Textos fixos e o caminho da planilha são salvos no JSON sem criptografia. Só abra fluxos de confiança.
- O modo de teste usa o campo Nome como ponto padrão e limita o OCR ao botão Cadastrar quando não há área definida. Escolha **Novo** para automatizar outro aplicativo. A versão atual usa apenas o monitor principal. Não há suporte a Wayland, tela bloqueada ou janelas elevadas do Windows.

## Organização do projeto

Abra o programa com `iniciar.bat` ou `bash iniciar.sh`, na raiz. O inicializador `unisul_rpa.py` continua aceitando execução direta. Mantenha as pastas juntas ao mover o programa.

| Pasta | Conteúdo |
| --- | --- |
| `unisul/studio` | Editor, propriedades, depuração e histórico de edição |
| `unisul/motor` | Execução, fluxo JSON, lógica, espera e tratamento de erros |
| `unisul/sistema` | Janelas, acessibilidade, cliques, OCR e rolagem |
| `unisul/dados` | Planilhas, células, XML e revisão de NF-e |
| `recursos/icones` e `docs/imagens` | Ícones da interface e imagens do guia |
| `testes/unitarios` e `testes/graficos` | Testes de código e ensaios com o Studio |
| `exemplos` e `Laboratorio-NFe` | Fluxos, dados fictícios e simulador local |
| `instalador` | Pacote auxiliar do pip |

Os arquivos JSON de versões anteriores mantêm o formato. Scripts Python externos que importavam módulos internos precisam usar os novos nomes, como `from unisul.motor.fluxo import validar`.

## Verificação técnica

A versão foi exercitada em Debian 13, Xorg virtual com XTEST e Xfwm, Python 3.12 e 3.15, Tesseract 5.5 em português e escala de 100%. A demonstração preencheu três registros do CSV. O teste em outro processo usou a seleção por arraste, mudou a posição do botão e verificou o valor recebido e a interrupção com Esc. Os testes também cobrem a espera por um rótulo que aparece com atraso, o tempo limite, as duas decisões, janelas, arraste de blocos e a leitura de um XLSX temporário.

Após a instalação no Linux, rode os testes de dados e validação com `.venv/bin/python -m unittest discover -s testes/unitarios -v`. O ensaio de Clique no Linux usa também GTK 3 (pacote `gir1.2-gtk-3.0`) e AT-SPI ativo. Os comandos abaixo movimentam o mouse e enviam teclas. Use-os apenas em uma sessão X11 isolada de teste com escala de 100%, sem outros aplicativos abertos.

```bash
.venv/bin/python -m testes.graficos.teste_interface
.venv/bin/python -m testes.graficos.teste_estudio
.venv/bin/python -m testes.graficos.teste_depuracao --sessao-isolada
.venv/bin/python -m testes.graficos.teste_tratamento --sessao-isolada
.venv/bin/python -m testes.graficos.teste_planilha --sessao-isolada
.venv/bin/python -m testes.graficos.teste_espera --sessao-isolada
.venv/bin/python -m testes.graficos.teste_inteligente --sessao-isolada
.venv/bin/python -m testes.graficos.teste_rolagem --sessao-isolada
.venv/bin/python -m testes.graficos.teste_atividades --sessao-isolada
.venv/bin/python -m testes.graficos.teste_menu --sessao-isolada
.venv/bin/python -m testes.graficos.teste_tela --sessao-isolada
.venv/bin/python -m testes.graficos.teste_aplicativo --sessao-isolada
.venv/bin/python -m testes.graficos.teste_blocos --sessao-isolada
.venv/bin/python -m testes.graficos.teste_janelas --sessao-isolada
.venv/bin/python -m testes.graficos.teste_nfe --sessao-isolada
.venv/bin/python -m testes.graficos.teste_revisao --sessao-isolada
```
