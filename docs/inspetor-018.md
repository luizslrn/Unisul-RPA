# Inspetor web • Unisul RPA 0.18

[Baixar a prévia 1](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.18-preview.1/Unisul-RPA-0.18-pre.1.zip) · [Fluxo Input Forms](../exemplos/input-forms/Input-Forms.json) · [Planilha oficial](../exemplos/input-forms/challenge.xlsx)

Aponte para um campo no navegador para gerar seletores, comparar alternativas e vincular o alvo à ação. O inspetor usa uma janela temporária do Playwright, separada do navegador que você usa no dia a dia. A versão estável continua na 0.15. Extraia a prévia em uma pasta nova e guarde cópias dos fluxos anteriores.

## Preparação

Abra o Studio uma vez e feche-o para que a instalação crie o ambiente. No terminal, entre na pasta extraída que contém `extras.txt` e execute os comandos do seu sistema. O exemplo usa o Firefox do Playwright.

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

Para usar Chromium, instale também o navegador com `-m playwright install chromium` no mesmo Python. No Linux, instale as bibliotecas do sistema indicadas pelo Playwright caso apareça um aviso de dependências.

## Capturar First Name sem digitar CSS

1. Abra **Exemplos → RPA Challenge • Input Forms**. O bloco **Usar navegador** já contém a página e o navegador. Para criar seu próprio fluxo, adicione esse bloco e configure a URL antes de inserir ações dentro dele.
2. Dentro de **Para cada**, selecione o primeiro **Preencher campo** e clique em **Indicar elemento na página**. Em um passo de ação, o inspetor cria um elemento e vincula a referência àquele passo. Para alterar um elemento compartilhado por várias ações, abra o passo **Definir elemento** correspondente.
3. Clique em **Abrir página**. Se necessário, navegue até a tela desejada. Volte ao inspetor com Alt+Tab, clique em **Indicar na página** e mova o ponteiro sobre a caixa de entrada de **First Name**. Clique quando aparecer o contorno vermelho. Esc na página cancela a indicação.

![Contorno vermelho no formulário](imagens/indicacao-018.png)

4. Confira a identificação, dê um nome único ao elemento e revise os seletores marcados. A imagem abaixo mostra a captura iniciada pelo bloco **Usar navegador**, que também permite **Guardar e indicar outro**. As marcações acumuladas só entram no fluxo ao clicar em **Aplicar ao fluxo**.

![Seletores sugeridos para o campo First Name](imagens/inspetor-018.png)

5. Arraste uma linha pelo número para mudar a prioridade ou desmarque as opções que não deseja salvar. Depois de editar um seletor, clique em **Testar sem clicar**. Um resultado **Único** significa que a busca resolveu um alvo visível e único na página atual. Quando o elemento original ainda está disponível, o inspetor também verifica se é o mesmo nó indicado.
6. Em uma página onde seja seguro descartar o estado atual, use **Recarregar e testar**. **Reencontrado** indica correspondência única no novo carregamento. Confira se todas as alternativas continuam apontando para o campo pretendido. Uma recarga pode perder valores ou reenviar dados de formulário. O Studio pede confirmação antes dela.
7. Clique em **Aplicar ao fluxo**. No exemplo, mantenha o conteúdo do campo como `{{First Name}}`. Confira o nome no campo **Elemento** da ação. Use Ctrl+Z para desfazer a vinculação. Salve o fluxo com outro nome.

## Por que os campos podem trocar de lugar

No Input Forms, o atributo `ng-reflect-name` identifica a função do campo. O inspetor descartou o ID e o nome que pareciam aleatórios, testou cada candidato e sugeriu três formas de localizar o primeiro nome.

| Prioridade no exemplo | Seletor | O que identifica |
| --- | --- | --- |
| 1 | `input[ng-reflect-name="labelFirstName"]` | Atributo do campo |
| 2 | `//label[normalize-space(.)='First Name']/..//input` | Campo no mesmo grupo do rótulo |
| 3 | `//input[@ng-reflect-name='labelFirstName']` | Mesmo atributo com XPath |

A segunda opção é independente do atributo da primeira. A terceira depende do mesmo atributo. Outros sites podem expor rótulos associados por `for`, atributos de teste, nomes acessíveis ou texto do botão. As regras para atributos dinâmicos são heurísticas. Angular pode omitir `ng-reflect-name` em outras versões ou aplicações.

O executor volta a localizar o alvo em cada ação. Quando um seletor não encontra nenhum nó, tenta o seguinte na ordem salva. Se houver vários alvos, o Studio sinaliza ambiguidade. Um alvo oculto permanece indisponível para ações visíveis. O robô não repete um clique que já tentou executar para experimentar outro método. Alterar o seletor principal diretamente nas propriedades descarta as alternativas e o recorte anteriores. Use o inspetor para editá-los em conjunto.

### Reserva visual opcional

Durante a indicação de um botão ou link, o inspetor tenta capturar um recorte de até 480 × 240 pixels. Revise a miniatura antes de marcar a opção para gravá-la no JSON. Imagens e seletores podem conter dados da página. Evite salvar informações pessoais. O inspetor não usa o valor digitado em um campo de senha como seletor.

A reserva visual serve apenas para **Clique**. Quando todos os seletores retornam zero nós, o Studio procura o recorte exato na parte visível da página, exige uma única ocorrência na mesma posição em duas capturas e verifica se o centro está sobre um botão ou link. Zoom, tema, animação e destaque do mouse podem invalidar o recorte. Não use a reserva visual em operações sensíveis.

## Reproduzir a prova

Abra o exemplo original pelo menu, mantenha **Usar formulário de teste** desligado e confira que a fonte é `challenge.xlsx`. Clique em **Executar** e confirme. O fluxo abre o Firefox, acessa [rpachallenge.com](https://rpachallenge.com/), clica em Start e percorre dez linhas. Cada preenchimento é conferido antes do envio. No fim, procure a variável `resultado` ou pesquise `success rate` em **Histórico**. Use apenas os dados fictícios fornecidos pelo site.

![Resultado das dez rodadas no Firefox](imagens/placar-018.png)

No ensaio desta prévia, a indicação por mouse foi automatizada pelos rótulos para reproduzir a seleção de uma pessoa. O inspetor gerou os seletores dos sete campos e dos botões Start e Submit. O fluxo reutilizou a lógica das rodadas e o seletor do placar do teste anterior. Os nove alvos foram reencontrados após recarregar. O site registrou **100% de acerto, 70 de 70 campos em 86,970 segundos**. O tempo varia conforme o computador e a rede.

A planilha já acompanha o exemplo e não é baixada durante a execução. O leitor ignora colunas vazias à direita em memória após verificar se há valores ou fórmulas sem cabeçalho. A cópia do [Excel original](https://rpachallenge.com/assets/downloadFiles/challenge.xlsx) permaneceu idêntica após a prova, com SHA-256 `cf1a8c04a298cc12cb481a0a6c88b078b209dc59c4983f6ca78714d611c04d37`.

## Limites e testes

A indicação atende ao documento principal na janela aberta pelo Studio. Iframes, Shadow DOM, outras abas, sessões já abertas e o conteúdo remoto de uma janela RDP ficam fora desta prévia. A execução inicia outra sessão. Reproduza no fluxo qualquer navegação que tenha feito durante a captura. Para ações web, mantenha o elemento dentro do contexto de **Usar navegador**. Os seletores podem ser definidos no fluxo principal e reutilizados pelo nome.

O teste gráfico foi executado em Linux X11 com Firefox, Python 3.12 e Playwright 1.62. O perfil de teste confiava no certificado da rede do ambiente. Não há alteração de certificados no ZIP. A validação nativa no Windows e a execução com Chromium permanecem pendentes. O [ensaio local](../testes/graficos/teste_inspetor.py) verifica captura, edição, prioridade, recarga, âncora, privacidade de senha, recorte duplicado e desfazer. Os [testes unitários](../testes/unitarios/test_inspetor.py) cobrem o JSON e cenários de erro.
