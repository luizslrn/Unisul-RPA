# Unisul RPA 0.32 prévia 1

As etapas 0.30 a 0.32 estão reunidas em uma versão de avaliação. A [0.24](https://github.com/luizslrn/Unisul-RPA/releases/tag/v0.24) continua estável. Baixe a [prévia](https://github.com/luizslrn/Unisul-RPA/releases/tag/v0.32-preview.1) ou use **Procurar atualizações** no Studio. Para testar separadamente, extraia o ZIP em outra pasta e abra cópias dos projetos. Ações novas exigem esta prévia. Os pacotes ainda não têm assinatura de produção.

## Comece por um pedido fictício

Abra [Conferencia.json](../exemplos/previa032/Conferencia.json) no Studio. O pedido tem registro vazio e total de 1.234,50. Execute e confira **Total pendente • 1234,50** no histórico. No primeiro passo, mude o registro para OK e execute novamente. O resultado passa a ser **Sem pendência**. O fluxo usa um dicionário local, sem planilha ou ERP.

![Fluxo de conferência no Studio](imagens/studio32.png)

## 0.30 · Trabalhar em fluxos longos

- Navegue pelos blocos usando o caminho acima do fluxo. Ajuste o zoom entre 75% e 150%. Acompanhe o passo em execução.
- Use **Ctrl+Shift+F** para pesquisar nomes, anotações, textos e referências a variáveis no fluxo atual. Use F2 para renomear um passo, Ctrl+Alt+A para anotar e Ctrl+Alt+D para desativar ou reativar. O menu **Arquivo → Atalhos de teclado** permite alterar sete atalhos.
- **Arquivo → Salvar rascunhos locais** começa ativo. Após uma pausa na edição, o Studio grava uma cópia na pasta de dados do aplicativo, em Rascunhos. Salvar ou descartar o trabalho limpa a cópia ativa. Alterações muito recentes podem se perder em uma interrupção.
- Depois de uma interrupção, escolha **Arquivo → Recuperar rascunho**. A cópia abre em outra aba. Confira o caminho da planilha, vincule-a novamente se necessário e salve o fluxo. O original permanece intacto. Rascunhos anteriores podem continuar no disco.
- Os arquivos JSON locais contêm os textos, caminhos e imagens incluídos no projeto em claro. Evite segredos em fluxos. Desative os rascunhos se a política local assim exigir.

## 0.31 · Calcular e conferir antes de executar

Em **Calcular expressão**, clique em **Editar expressão**. Use Ctrl+Espaço para completar, pesquise funções e consulte o exemplo de uso. A validação de sintaxe acompanha a edição. A prévia depende dos dados disponíveis no editor. Variáveis criadas na execução podem aparecer sem valor.

![Editor de expressão com dados fictícios](imagens/exp32.png)

| Expressão | Uso |
| --- | --- |
| `Agora().Formatar("dd/MM/yyyy")` | Data local |
| `linha["Total"].ParaDecimal() > 1000` | Comparação numérica |
| `linha["Registro"].EstaVazio()` | Testar um campo |
| `Arquivo.Existe(linha["CaminhoXML"])` | Consultar arquivo relativo à pasta de trabalho autorizada |
| `[10, 20, 30][1]` | Segundo item da lista |

O interpretador aceita operações e funções permitidas. O exemplo declara um dicionário chamado linha. Na interpolação de texto, o booleano verdadeiro de uma expressão vira `True`. Compare com esse texto no bloco Se / Senão. Uma ação que produz “sim” ou “não” continua usando esses valores.

## 0.32 · Distinguir controles repetidos

1. Em **Usar navegador**, abra o inspetor e escolha **Explorar árvore**. Localize um botão dentro de um iframe, revise o caminho gerado e confira seletores posicionais. Use CSS em raízes Shadow DOM abertas. Para quadros aninhados, separe os seletores CSS por `|`.
2. Para uma grade com botões Editar, use o contêiner `#pedidos tr`, as âncoras `12 | SC` e o seletor `button`. As duas palavras devem ocorrer na mesma linha. É possível usar `{{ID}} | {{UF}}`. Dentro de contêineres, XPath deve ser relativo, como `.//button`. Em caso de ambiguidade, refine o alvo.
3. Teste as alternativas. **Recuperar seletor** aproveita alternativas verificadas quando o seletor original deixa de funcionar. Revise antes de aplicar. Se nenhuma funcionar, indique o elemento novamente.
4. Use **Ler célula web** com coluna pelo cabeçalho e linha de dados a partir de 1. Use **Rolar componente** para mover uma área interna. Menus personalizados precisam expor opções acessíveis. A seleção verifica o resultado. Para cliques e preenchimento, configure a conferência posterior de acordo com a página.
5. No desktop, o explorador agrupa os controles acessíveis por tipo. A segunda âncora permite combinar linha e coluna. Na busca por imagem, habilite a variação de escala se a resolução da sessão remota mudar. Restrinja a área para reduzir o custo.

A árvore web tem limites de 1.500 itens por quadro, 2.000 no total e cinco níveis de quadros. A captura dentro de iframes é feita pela árvore. Shadow DOM fechado, linhas virtuais ainda fora do DOM e tabelas com células mescladas podem exigir outro caminho. O desktop não reproduz toda a hierarquia nativa. A busca em escalas predefinidas não cobre todas as resoluções.

## Validação reproduzível

Use um perfil de teste e o ambiente do projeto com Chromium e Firefox instalados pelo Playwright. Na raiz do projeto, execute os comandos abaixo.

```sh
python -m unittest discover -s testes/unitarios
python -m testes.graficos.teste_030
python -m testes.graficos.teste_032
python -m unisul.robot executar exemplos/previa032/Conferencia.json --confirmar --sem-log
```

No Linux, a referência 0.24 passou em 249 testes e a prévia anterior em 260. A nova suíte passou em 265 testes locais. Os testes gráficos cobriram recuperação de uma cópia, arraste no X11 e a conferência do pedido. Chromium e Firefox usaram uma página temporária com dois pedidos de mesmo ID em estados diferentes. O teste exige a linha de SC e recusa o ID sozinho. A âncora SC também foi testada como variável no executor, com confirmação de que o botão passou a mostrar OK. A leitura da célula 45 alimentou uma expressão com resultado 90.

Os testes de imagem usaram recortes sintéticos. Não houve acesso ao Sankhya de produção, a sessões RDP reais ou a dados fiscais. Faça um ensaio com cópias em ambiente de homologação antes de usar uma automação real.

Referências de projeto · [Studio do UiPath](https://docs.uipath.com/studio/standalone/latest/user-guide/the-user-interface) · [Localizadores do Playwright](https://playwright.dev/python/docs/locators) · [Quadros](https://playwright.dev/python/docs/frames) · [Verificações de interação](https://playwright.dev/python/docs/actionability) · [Gravação com QSaveFile](https://doc.qt.io/qtforpython-6/PySide6/QtCore/QSaveFile.html)
