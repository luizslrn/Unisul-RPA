# Editor de fluxos • 0.20 prévia 1

> Guia histórico. Desde a 0.21 estável, os ZIPs ficam nas releases. Para migrar das prévias, consulte o [guia de atualização](atualizar.md). Os gerenciadores antigos não baixam mais os ZIPs.

Se já usa a 0.19, abra **Procurar atualizações** no rodapé, selecione **0.20 prévia 1** e clique em **Instalar em nova pasta**. Abra a pasta e use `iniciar.bat` no Windows ou `bash iniciar.sh` no Linux. A instalação anterior continua disponível.

[Baixar o ZIP](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.20-preview.1/Unisul-RPA-0.20-pre.1.zip) · [Requisitos](../README.md) · [Gerenciador de versões](execucao-019.md)

## Excluir dois cliques de uma vez

No fluxo, clique no primeiro **Clique**, segure **Ctrl** e clique no segundo. Apenas os dois passos destacados em vermelho serão excluídos. Confira a contagem no painel direito e pressione **Delete**. Se o fluxo tiver um **Preencher campo** depois de cada clique, verifique se esses preenchimentos apontam para os campos corretos. **Ctrl+Z** desfaz a exclusão inteira.

![Dois passos selecionados em um laço dentro do ramo Então](imagens/selecao-020.png)

| Comando no fluxo | Resultado |
| --- | --- |
| Ctrl + clique | Inclui ou remove uma ação da seleção. |
| Shift + clique | Seleciona o intervalo entre a primeira e a última ação indicadas. |
| Ctrl + Shift + clique | Acrescenta um intervalo à seleção. |
| Ctrl + A | Seleciona todos os passos visíveis na árvore, inclusive os que estão fora da área de rolagem. |
| Esc | Volta ao passo atual durante a edição. Durante a execução, segure Esc para parar o robô. |
| Ctrl + C e Ctrl + V | Copia os passos na ordem do fluxo e cola no destino escolhido. Entre ramos, são colados juntos no novo destino. |
| Ctrl + D | Duplica cada item selecionado logo após o original, no seu ramo. |
| Delete | Exclui os itens em uma só operação de edição. |

Os atalhos de seleção valem com o foco em uma ação. Em um campo de texto, os comandos de edição continuam valendo para o texto. O menu do botão direito em uma das ações selecionadas e o painel **Propriedades** também oferecem operações em lote. O arraste continua individual.

**Blocos incluem o conteúdo**, mesmo recolhido. Se você selecionar o bloco e um dos filhos, a operação inclui o filho só uma vez. O Studio pede confirmação antes de excluir blocos com conteúdo. Ao copiar definições de elementos, escolha nomes únicos e confira as referências antes de executar.

## Ler e editar o diagrama

- Cabeçalhos cinza delimitam os blocos. As bordas mostram onde cada um termina. **Então** e **Senão** têm áreas próprias.
- As setas indicam a sequência. Passe o mouse sobre a seta entre duas ações e clique para inserir outra naquele ponto. Use o **+** do ramo para adicionar ao fim dele.
- As categorias recolhidas em **Ações** continuam recolhidas ao criar, abrir ou trocar de fluxo na mesma sessão. A pesquisa revela temporariamente os resultados. Ao limpar a busca, as categorias voltam à disposição escolhida.

## Indicar um elemento no navegador

Em **Usar navegador**, entre no [inspetor web](inspetor-018.md), abra a página e clique em **Indicar na página**. O Studio e o inspetor saem da frente mesmo com **Manter Studio aberto** ativado. Selecione o alvo no navegador ou pressione **Esc** na página para cancelar. O inspetor volta para a revisão. A indicação também termina se a página fechar ou se passarem dois minutos sem escolha.

Ao inserir **Preencher campo** logo depois de um **Clique** simples ativo com referência web no mesmo ramo, o Studio preenche **Elemento** com a mesma referência, usa **Definir valor web** e desmarca **Clicar antes de preencher**. Confira o alvo e mude a referência se quiser preencher outro campo. Se o campo já tiver um seletor, você também pode usar apenas **Preencher campo** com **Clicar antes de preencher** marcado.

**Fluxos anteriores** mantêm seus valores. Para corrigir um preenchimento sem alvo no navegador, selecione o passo indicado e abra **Alvo e preenchimento → Elemento**. Escolha o nome definido em **Definir elemento**. A execução web continua exigindo uma referência CSS ou XPath.

## Verificação

Com as dependências instaladas, rode `python -m unittest discover -s testes/unitarios` e `python -m testes.graficos.teste_selecao`. O ensaio `python -m testes.graficos.teste_inspetor` usa um formulário local, Playwright e Firefox. A interface foi verificada em Linux X11. A validação nativa no Windows continua pendente.
