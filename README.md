# Trilha • Automação de desktop 0.2

Editor visual em português para Linux com X11. Tem um inicializador para Windows, ainda sem validação nesse sistema. O Trilha roda na máquina em que você abre o aplicativo. Para controlar janelas do Linux, instale-o dentro da VM Linux.

## Atualizar e testar “Usar aplicativo”

Extraia a versão 0.2 em uma pasta nova para preservar seus fluxos. Abra `iniciar.bat` no Windows ou `bash iniciar.sh` no Linux. Você pode carregar fluxos JSON anteriores. O instalador já escolhe o PySide6 compatível com a versão do Python. Se for a primeira instalação, consulte as seções de Linux e Windows abaixo.

**Para um teste rápido**, clique em **Abrir** e selecione `exemplos/abrir-windows.json` (Bloco de Notas) ou `exemplos/abrir-linux.json` (Mousepad). Os dois exemplos têm apenas o passo de abertura. Confira o caminho, clique em **Executar** e confirme. Se o programa não estiver instalado nesse local, escolha outro executável na sua máquina.

**Para montar um fluxo novo**

1. Clique em **Novo** e depois em **Usar aplicativo**, no topo da lista de ações. Deixe **Usar formulário de teste** desmarcado. A demonstração interna bloqueia a abertura de outros programas.
2. Clique em **Escolher programa** e selecione um executável local. No Windows, escolha o arquivo `.exe`, como `C:\Windows\System32\notepad.exe`. No Linux, escolha um arquivo com permissão de execução, como `/usr/bin/mousepad`. Também é possível colar o caminho absoluto, sem aspas. São aceitos espaços e acentos. Atalhos .lnk e .desktop, argumentos e variáveis de planilha no caminho não são suportados.
3. **Testar abertura** inicia o programa sozinho após confirmação. Feche a janela de teste antes de executar o fluxo para evitar uma segunda abertura.
4. Ajuste **Espera após abrir** (padrão de 2 segundos). Opcionalmente, em **Aguardar texto na tela**, digite uma expressão que só apareça quando a tela estiver pronta. Depois da espera inicial, o OCR procura essa expressão no monitor principal por até 20 segundos, sem clicar. Se faltar o texto, houver ambiguidade ou a confiança for baixa, o fluxo para. Deixe o campo vazio para usar apenas a espera fixa.
5. **Abrir só no primeiro registro** vem marcado. Ao repetir o fluxo para a planilha, o Trilha pula esse passo nas linhas seguintes. Desmarque se quiser solicitar uma abertura por registro. Cada acionamento de **Executar** inicia um novo ciclo, mesmo se já houver uma janela aberta. O próprio aplicativo pode reutilizar uma janela.
6. Acrescente os próximos passos. Por exemplo, clique em um campo vazio e preencha com `{{Nome}}`. Salve o fluxo. Ao trocar de máquina ou sistema operacional, selecione o executável correspondente novamente.

O Trilha apresenta os caminhos e a quantidade de aberturas antes de executar. Só confirme programas confiáveis. O OCR procura texto no monitor inteiro e pode encontrar palavras de outra janela. A versão 0.2 não verifica se a janela ativa pertence ao processo iniciado. Prefira um rótulo exclusivo e teste com dados fictícios. Segurar Esc interrompe o fluxo e deixa o programa aberto.

![Configuração da ação Usar aplicativo](exemplos/usar-aplicativo.png)

## Primeiro teste na VM

1. Use uma sessão gráfica X11, como o Xfce no Debian 12/13 ou no Xubuntu 24.04. Recomendo começar com um monitor em 1280 × 800 ou maior e escala de 100%. Deixe a sessão desbloqueada. Abra o terminal **dentro da VM**. O comando `echo "$XDG_SESSION_TYPE"` deve mostrar `x11`. Se mostrar `wayland`, encerre a sessão e selecione Xorg ou Xfce na tela de entrada.
2. Extraia o ZIP para uma pasta local com permissão de escrita. Abra o terminal na pasta **Trilha**, onde está o arquivo `iniciar.sh`. Instale os pré-requisitos no Debian ou Ubuntu.

```bash
sudo apt update
sudo apt install python3 python3-venv tesseract-ocr tesseract-ocr-por libgl1 libegl1 libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-image0 libxcb-render-util0 libxcb-xinerama0
bash iniciar.sh
```

3. A primeira abertura baixa os pacotes Python para uma pasta local chamada `.venv`. Nas próximas vezes, rode apenas `bash iniciar.sh`. Use seu próprio usuário, sem sudo para abrir o editor.
4. Mantenha **Usar formulário de teste** marcado. O fluxo **Cadastro de contatos** já vem aberto. Clique em **Testar sem clicar** no passo 5 para ver o retângulo azul em torno do texto e a mira vermelha. Feche a prévia e clique em **Executar**. Evite usar o mouse e o teclado até o fim.
5. Confira os registros de Lúcia Reis, Caio Lima e Ana Sá. O formulário guarda os dados em memória e o resumo aparece ao final. O botão **Histórico** exibe os passos da última execução. Para interromper, mantenha **Esc** pressionado até o editor retornar. A janela de destino também pode receber essa tecla.

## Automatizar outra janela

Comece com uma janela de teste, sem envios ou alterações importantes. O Trilha controla a sessão gráfica ativa. Antes de rodar, confira o foco, as ações, a posição das janelas e o conteúdo da planilha. Os passos já executados permanecem feitos se houver interrupção.

1. Deixe a janela de destino visível atrás do editor no monitor principal. Escolha **Novo**. O formulário interno fica desativado. Dê um nome ao fluxo no topo do painel central.
2. Para um clique fixo, adicione **Clicar no ponto → Marcar ponto na tela**. O editor se oculta. Clique uma vez no local desejado. Essa marcação apenas grava as coordenadas. Escolha clique simples, duplo ou direito.
3. Para procurar um texto que pode mudar de posição, adicione **Clicar em texto → Indicar texto na tela**. Arraste sobre as palavras do botão, por exemplo “Cadastrar”. Confira e corrija o texto lido. Você também pode digitá-lo. Use **Esc** para cancelar a seleção.
4. Por padrão, a busca por OCR percorre o monitor principal a cada execução. **Delimitar área** restringe a busca a um retângulo fixo. Deixe margem para a movimentação esperada. Se quiser clicar no campo ao lado de um rótulo, ajuste X e Y em pixels a partir do centro das palavras. X positivo vai para a direita e Y positivo para baixo. Use **Testar sem clicar** para conferir a posição. A mira fica visível quando o ponto está dentro da área mostrada.
5. Adicione **Preencher campo** após focar um campo com um clique ou com Tab. Insira um texto fixo ou uma coluna da planilha. A opção de substituir seleciona o conteúdo anterior. Um valor vazio nesse modo apaga o conteúdo. Para navegar em listas com teclado, experimente **Pressionar tecla → Baixo**, depois **Enter**. **Selecionar tudo** envia Ctrl+A. Acrescente **Aguardar** se o aplicativo levar tempo para responder.
6. As ações entram após o passo selecionado. Use as setas do painel de propriedades para reordenar. **Salvar** escreve um arquivo JSON local. **Abrir** carrega os passos e pede confirmação para abrir a planilha associada quando a encontra. Ao mover o fluxo entre máquinas, importe a planilha novamente se necessário e refaça as coordenadas fixas.
7. Teste com uma única linha. Ao clicar em **Executar** e confirmar, você tem 3 segundos para focar a janela de destino. A automação não verifica qual aplicativo está em primeiro plano fora do modo de teste.

## Planilhas

Importe um **CSV em UTF-8** separado por vírgula, ponto e vírgula ou tabulação, ou a **primeira aba de um XLSX**. Use nomes únicos na primeira linha. Para preservar zeros iniciais, salve os códigos como texto no Excel. Fórmulas usam o último resultado calculado e salvo na planilha. O Trilha não recalcula nem altera o arquivo.

Clique no nome da planilha para ver até 100 registros. Use **Inserir coluna** ou escreva, por exemplo, `{{Nome}} mora em {{Cidade}}`. Respeite os nomes das colunas. **Repetir por registro** executa a sequência inteira para cada linha não vazia. Desmarcado, usa somente a primeira. O editor lê os dados ao importar ou abrir o fluxo. Importe de novo se editar a planilha durante a sessão.

## Windows

Use CPython padrão de 64 bits, da versão 3.10 até a 3.15, com o inicializador `py` e Tesseract 5 com o idioma português. O projeto [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) lista opções de instalação para Windows. Inclua a pasta do programa no PATH ou use `C:\Program Files\Tesseract-OCR`. Confirme com `tesseract --list-langs` se estiver no PATH. Extraia o pacote e abra **iniciar.bat**. Não compartilhe a pasta .venv entre Windows e Linux. A primeira instalação requer internet.

### Correção da instalação no Windows

Se a versão anterior falhou com a mensagem `No matching distribution found for PySide6-Essentials==6.9.3`, extraia esta versão em outra pasta e abra `iniciar.bat`. Pode manter o Python já instalado. O instalador seleciona o PySide6 6.12.1 para Python 3.14 e 3.15 e mantém o 6.9.3 para versões anteriores. O pip pode exibir `Ignoring` para o pacote do outro grupo de versões e para `python-xlib`, exclusivo do Linux. Isso é esperado.

## Limites e cuidados

- O reconhecimento é visual, por palavras na mesma linha, sem distinguir caixa ou acentos. Pontuação importa. A execução para se o texto não for detectado, se o motor detectar várias ocorrências ou se a menor confiança de palavra for inferior a 50 na escala do Tesseract. Ele pode errar ou deixar de ver uma repetição. Um ícone sem texto exige clique por ponto.
- O OCR roda localmente em português, com inglês como alternativa se faltar o modelo português. As capturas são processadas em memória. A busca não acompanha a estrutura interna de botões nem garante que o clique teve o efeito esperado.
- O preenchimento usa Ctrl+V. O Trilha tenta restaurar o texto anterior da área de transferência, mas formatos como imagens podem se perder. Outros aplicativos e gerenciadores de histórico podem ler os dados copiados. Evite senhas e informações sensíveis. Textos fixos e o caminho da planilha são salvos no JSON sem criptografia. Só abra fluxos de confiança.
- O modo de teste usa o campo Nome como ponto padrão e limita o OCR ao botão Cadastrar quando não há área definida. Escolha **Novo** para automatizar outro aplicativo. A versão atual usa apenas o monitor principal. Não há suporte a Wayland, tela bloqueada ou janelas elevadas do Windows.

## Verificação técnica

A versão foi exercitada em Debian 13, Xorg virtual com XTEST e Xfwm, Python 3.12 e 3.15, Tesseract 5.5 em português e escala de 100%. A demonstração preencheu três registros do CSV. O teste em outro processo usou a seleção por arraste, mudou a posição do botão e verificou o valor recebido e a interrupção com Esc. O teste unitário cria e lê um XLSX temporário.

Após a instalação no Linux, rode os testes de dados e validação com `.venv/bin/python -m unittest -v test_fluxo test_app`. Os comandos abaixo movimentam o mouse e enviam teclas. Use-os apenas em uma sessão X11 isolada de teste com escala de 100%, sem outros aplicativos abertos.

```bash
.venv/bin/python teste_tela.py --sessao-isolada
.venv/bin/python teste_aplicativo.py --sessao-isolada
```
