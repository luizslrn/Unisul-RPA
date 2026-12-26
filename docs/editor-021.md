# Unisul RPA 0.21 • Blocos abertos e compactos

Na 0.19 ou na 0.20, abra **Procurar atualizações** no rodapé, selecione **0.21 prévia 1** e escolha **Instalar em nova pasta**. Depois abra a nova pasta e execute `iniciar.bat` no Windows ou `bash iniciar.sh` no Linux. A instalação anterior continua disponível.

[Baixar o ZIP](https://github.com/luizslrn/Unisul-RPA/blob/pacotes/Unisul-RPA-0.21-pre.1.zip?raw=true) · [Instalação](../README.md) · [Seleção de várias ações](editor-020.md)

## Veja o fluxo completo

As ações novas mostram o título e o valor principal. **Se / Senão** e **Para cada** envolvem os passos que pertencem a cada ramo. O espaço lateral se ajusta à largura disponível.

![Cadastro com verificação com as ações abertas](imagens/aberto-021.png)

## Deixe aberto só o que estiver editando

1. Abra o exemplo **Cadastro com verificação**. No topo do fluxo, clique no botão com dois retângulos, **Compactar ações simples**. Em janelas pequenas, use **Organizar painéis → Compactar ações simples**.
2. Os blocos de lógica continuam como estavam. Clique na seta à direita de **Preencher campo** para ver o conteúdo abaixo do título. Você também pode selecionar o passo e usar **←** para recolher e **→** para expandir, ou o menu do botão direito.
3. Para mudar o conteúdo, selecione a ação e edite em **Propriedades**. Passe o mouse sobre o passo para ver o resumo quando o espaço for insuficiente.
4. Clique em **Salvar** para lembrar a apresentação no JSON. Para desfazer a última alteração, use **Ctrl+Z**.

![Fluxo compacto com o sexto passo aberto](imagens/misto-021.png)

**Expandir ações simples** reabre os detalhes sem mexer nos grupos. **Recolher tudo** e **Expandir tudo** também alcançam os grupos e as ramificações. Recolher uma ação mantém a execução do passo. Para ignorá-lo, use **Desativar passo**.

## Compatibilidade e testes

A preferência de cada ação simples usa os dados de apresentação já previstos na seção `editor` do fluxo. Na ausência dessa preferência a ação começa aberta. A versão 0.20 pode ignorar a apresentação compacta de ações simples.

Para testar sem controlar aplicativos externos no Linux, rode `QT_QPA_PLATFORM=offscreen python -m testes.graficos.teste_diagrama` no ambiente do Studio. O teste cobre dimensões, compactação, atalhos, seleção, desfazer e leitura e gravação do JSON. Testado no Linux. A conferência visual no Windows segue pendente.
