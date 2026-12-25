# Unisul RPA 0.16 • Prévia 1

A 0.15 continua estável. Extraia esta prévia em uma pasta nova e teste com cópias. O Studio controla aplicativos reais. Confira os passos e os valores importados antes de executar um fluxo de outra pessoa. Uma execução parcial também pode enviar entradas, escrever arquivos ou consultar serviços.

![Projeto, abas e preenchimento conferido](imagens/previa-016.png)

## Primeiro teste em menos de um minuto

Depois de abrir o Studio pelo instalador habitual, escolha **Abrir** e selecione [soma.json](../exemplos/previa016/soma.json). Clique em **Executar** e abra **Variáveis**. O exemplo percorre uma lista de três valores, soma com precisão decimal, escolhe um ramo e monta o resumo em um subfluxo. O resultado esperado é **Conferido • R$ 68,70**. Esse teste dispensa navegador, planilha e ERP.

Para verificar a leitura de XML, abra [arquivos.json](../exemplos/previa016/arquivos.json). Ao executar, selecione a pasta extraída `exemplos/previa016` como pasta de trabalho. O arquivo fictício pedido.xml deve produzir **192,35** em total.

## 2 • Preencher, ler e conferir

1. Adicione **Definir elemento**, escolha Desktop e indique o campo. Dê um nome curto, por exemplo campoTotal. Um alvo associado ao aplicativo ajuda a evitar janelas incorretas.
2. Em **Preencher campo**, abra **Alvo e preenchimento**. Escolha campoTotal. Habilite **Clicar antes de preencher**, **Substituir texto existente** e **Conferir o conteúdo final**. Com a referência vazia, o comportamento de colar no foco atual continua disponível.
3. A conferência compara o texto completo com o valor enviado antes de Tab ou Enter. Se o sistema aplica uma máscara, leia o campo como Decimal ou Data com **Obter texto** e compare em um passo separado. Para verificar um valor literal já existente, use **Verificar valor**.
4. Comece com zero novas tentativas. A prévia aceita até três repetições de preenchimento com substituição e conferência. A tecla final ocorre uma vez. Em **Clique** ou **Preencher campo**, abra **Conferir após a ação** e escolha um alvo para aparecer, desaparecer, ter um valor ou mudar de valor. A verificação aguarda o resultado sem reenviar a confirmação. Uma mensagem antiga já visível satisfaz Aparecer. Para uma transição, prefira Mudar valor ou confirme antes que a mensagem está ausente.

No desktop, Colar usa a área de transferência e Digitar envia letras ASCII, dígitos e espaço. Use Colar para acentos e pontuação. A escrita direta via propriedade de acessibilidade permanece pendente. No navegador, Colar e Definir valor web usam o preenchimento do Playwright quando há substituição. Digitar envia caracteres em sequência.

## 3 • Elementos compartilhados

Defina cada nome uma vez no fluxo. **Projeto → Elementos** permite localizar definições com um duplo clique. Elas são coletadas no início, mesmo dentro de blocos. Use referências em Clique no modo Elemento, Preencher campo, Obter texto, Obter atributo, Verificar valor, Aguardar Elemento, Passar o mouse e Arrastar e soltar. Renomear uma definição exige atualizar suas referências. O repositório pertence ao documento aberto.

| Origem | Indicação e limites |
| --- | --- |
| Desktop | UI Automation ou AT-SPI. Há busca estrita, nome aproximado, âncora, recorte e OCR conforme o método. Para rolar durante o clique, use o seletor diretamente no Clique. |
| Área OCR | Retângulo de leitura na janela ativa. Útil em RDP. Posição, escala e idioma afetam a leitura. |
| CSS e XPath | Digite um seletor único como #total ou //button[@id='salvar']. Use-o em Usar navegador. A captura visual do DOM, abas externas e iframes ainda ficam de fora. |

**Obter texto** pode ler Valor, Nome ou OCR no desktop. Automática usa o valor acessível quando disponível e pode recorrer ao nome ou ao OCR. Para valores críticos, prefira a leitura explícita. **Obter atributo** no desktop aceita name, role, id, enabled, rect e value. A busca interativa exige controle visível e habilitado. Para incluir ocultos em Aguardar Elemento, desmarque a visibilidade e use um seletor de desktop estrito sem área e sem âncora, ou use o DOM. O prazo das verificações pode ser excedido pela última consulta em andamento.

## 4 • Aplicativo e navegador

**Usar janela** procura um título único, permite abrir o executável local se ausente e aguarda a ativação. Coloque as ações dentro do bloco. A perda do foco interrompe a execução. Evite troca de aplicativo dentro do bloco. **Fechar ao concluir** também pode fechar uma janela que já estava aberta. O fechamento é solicitado apenas no caminho de sucesso. Não use esta opção com trabalho não salvo.

**Usar navegador** abre uma sessão nova e temporária em Firefox ou Chromium e fecha ao sair do bloco. A URL inicial deve usar HTTPS ou HTTP local em 127.0.0.1 ou localhost. A sessão não herda contas abertas. Programe esperas para páginas dinâmicas. As ações web atuam no DOM da página principal. O acesso via RDP continua usando os métodos visuais de desktop.

### Teste web opcional

Abra o Studio uma vez para criar o ambiente e feche-o. Os extras são opcionais e foram exercitados com Python 3.12. Instale-os no mesmo ambiente usado pelo Studio. No Linux X11, na raiz extraída, execute

~~~bash
.venv/bin/python -m pip install -r extras.txt
.venv/bin/python -m playwright install firefox
.venv/bin/python -m http.server 8765 --bind 127.0.0.1 --directory exemplos/previa016
~~~

No Windows PowerShell, use

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r extras.txt
.\.venv\Scripts\python.exe -m playwright install firefox
.\.venv\Scripts\python.exe -m http.server 8765 --bind 127.0.0.1 --directory exemplos/previa016
~~~

Mantenha o servidor local aberto, inicie o Studio e execute [web.json](../exemplos/previa016/web.json). O teste registra um pedido fictício e fecha a janela. Em Variáveis, confira **mensagem = Registrado**, **unidade = Sul** e uma única linha em **linhas** com total **125,40**. Pressione Ctrl+C no terminal para parar o servidor. Para usar Chromium, instale chromium pelo mesmo comando do Playwright e troque o navegador no bloco. O Playwright pode exigir bibliotecas adicionais no Linux.

## 5 • Ações e limites

- **Selecionar opção** usa o rótulo em um select HTML. **Extrair tabela web** exige tabela HTML retangular com títulos únicos e sem células mescladas. Controles nativos de lista e grades virtualizadas ainda não têm um extrator dedicado.
- **Verificar arquivo**, **Listar arquivos**, **Copiar arquivo**, **Mover arquivo** e **Renomear arquivo** usam caminhos relativos à pasta escolhida a cada execução. A lista inclui apenas arquivos diretos. Destinos existentes são recusados. Mover e renomear copiam antes de remover a origem. As operações não são transacionais. Trabalhe em uma pasta local confiável, sem alterações simultâneas.
- **Ler XML** busca uma tag única pelo nome local. **Ler PDF** usa pypdf para texto extraível em até 100 páginas sem senha. O limite de entrada é 16 MiB por documento. Digitalizações precisam de OCR separado.
- **Consultar API** aceita GET HTTPS sem redirecionamento, texto UTF-8 ou JSON, até 1 MiB. Confira a URL e as variáveis antes de liberar dados para a rede. Não grave credenciais em fluxos. Uma chamada já enviada pode terminar mesmo com Esc.
- **Enquanto** testa antes do corpo. **Repetir até** testa depois. Ambos aceitam limite, Próximo item e Interromper loop. **Escolher caso** compara dois valores textuais e oferece um ramo padrão.
- **Subfluxo** organiza passos locais e importa uma cópia de outro JSON. A planilha vem do fluxo principal. A opção de restaurar variáveis preserva os valores anteriores ao bloco. Arquivos e ações externas permanecem alterados. Não há sincronização posterior com o JSON importado.
- **Exibir mensagem** e **Solicitar entrada** aguardam interação. Cancelar interrompe o fluxo.

## 6 • Dados e expressões

Em **Calcular expressão**, informe o nome de saída e escolha Automático, Texto, Inteiro, Decimal, Booleano, Data, Lista, Tabela, Dicionário ou Elemento. Listas e dicionários aceitam texto JSON. Tabela é uma lista de dicionários. Elemento é uma referência pelo nome. Para usar uma variável como alvo, escreva {{variavel}} no campo de referência editável.

| Expressão | Uso |
| --- | --- |
| Valor01 + Valor02 | Soma numérica de duas colunas, inclusive com vírgula decimal |
| Moeda(Numero(Total)) | Valor com duas casas e vírgula |
| FormatarData(Hoje() + Dias(7)) | Data daqui a sete dias |
| Concatenar("Olá, ", Limpar(Nome)) | Limpeza e concatenação |
| Item(item, "Total") | Acesso à coluna do item de uma tabela |
| contador < 5 | Condição booleana |

O preenchimento sugere funções e variáveis no início da expressão. **Testar expressão** usa a primeira linha e os resultados disponíveis. A linguagem aceita um conjunto limitado de funções e operações, sem executar código Python arbitrário. Em Para cada, escolha Lista e use uma variável inteira como {{linhas}}. O painel Variáveis mostra o último resultado e o escopo do fluxo. Valores locais de laços ficam disponíveis na pausa do depurador.

## 7 • Edição e depuração

Use **+** para abrir uma aba em branco antes de abrir um segundo JSON. Cada aba mantém histórico de edição, dados e resultados próprios. Salve cada documento individualmente. A aba Projeto lista fluxos abertos, elementos e subfluxos. As seções das propriedades podem ser recolhidas.

No menu de contexto, anote ou desative uma ação. O formato 3 impede que editores antigos abram um fluxo com passos desativados. Execute somente uma ação ou a partir dela no nível principal. A execução parcial começa sem variáveis anteriores e faz uma checagem preliminar de dependências, sem garantir todas as combinações de ramos. NF-e exige o fluxo completo com todos os passos ativos. Depois de uma execução completa sem passos desativados, a margem verde ou vermelha reflete a última passagem do passo. Veja o Histórico para detalhes de repetições.

## Validação da prévia

Os testes funcionais usam uma sessão isolada Linux X11, um formulário Qt em outro processo e uma página local no Firefox. O laboratório de NF-e usa dados fictícios. Windows UI Automation e a resposta da API foram simulados. Chromium, Wayland, RDP real, arraste entre aplicativos, sites de produção e o Sankhya real não foram homologados. Esta versão é para avaliação.

Com o ambiente ativado, rode os testes unitários e, em uma sessão gráfica isolada, os ensaios opcionais. O último comando exige os extras e o Firefox do Playwright.

~~~text
python -m unittest discover -s testes/unitarios
python -m testes.graficos.teste_abas
python -m testes.graficos.teste_previa --sessao-isolada --web
~~~
