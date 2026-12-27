# Elementos e seletores • 0.23 prévia 1

Use **Projeto → Elementos e seletores** ou **Ctrl+Shift+E**. O gerenciador reúne os passos **Definir elemento** da aba ativa. Os nomes são únicos em todo o fluxo, mesmo entre telas diferentes.

![O campo nome é usado na espera, no preenchimento e na verificação do valor](imagens/elementos-023.png)

## Conheça a tela sem enviar dados

1. Abra **Exemplos → RPA Challenge • Input Forms**. Para este ensaio, deixe **Executar** de lado.
2. Pressione **Ctrl+Shift+E** e procure por `labelFirstName`. O elemento **nome** tem três usos. Dê dois cliques em um uso para ir ao passo.
3. Abra o gerenciador novamente e use **Renomear e organizar**. Troque `nome` por `primeiro_nome`. A espera, o preenchimento e a verificação passam a usar o novo nome. A coluna da planilha permanece igual.
4. Feche o gerenciador e use **Ctrl+Z** para desfazer a mudança ou salve o fluxo com outro nome e reabra-o para verificar os grupos.

## Crie e reutilize um alvo

- Clique em **Novo elemento**, escolha um nome como `BotaoConfirmar`, o método de localização, a aplicação e a tela. As duas últimas informações servem para organizar a árvore. Elas não abrem aplicativos nem limitam a busca do robô.
- **Criar e indicar** adiciona a definição ao fim do fluxo principal e inicia a indicação. Para configurar manualmente, escolha **Criar elemento** e edite as propriedades. Se cancelar a indicação, conclua a definição ou exclua o passo antes de executar.
- Selecione uma ação compatível, abra o gerenciador, escolha o elemento e clique em **Vincular ao passo**. Isso associa o alvo principal. Para escolher o destino de um arraste ou o alvo de uma conferência, use as propriedades da ação.
- Em **Usar navegador**, escolha CSS ou XPath. Use **Desktop** nas ações locais, inclusive para o perfil visual em RDP. **Área OCR** delimita uma região de leitura.
- Para mudar um controle existente, escolha **Editar alvo**. Recapture o controle na mesma definição. Ao salvar a alteração, todos os usos compartilham o novo alvo. Revise a lista antes de executar.

## Confira o seletor sem executar o fluxo

**Web.** Selecione **Inspetor web**, confira a URL e abra a página. Navegue até a tela correta nessa sessão isolada. Use **Testar sem clicar** para ver o resultado por seletor. **Destacar** mostra um contorno vermelho temporário no navegador e pode rolar a página. A procura usa a ordem marcada e para se um seletor identificar vários alvos. Arraste os números das linhas para reordenar alternativas e teste antes de aplicar. Para recapturar, use **Indicar na página**. Quando uma captura é salva, o gerenciador mostra a imagem. Evite armazenar recortes com dados pessoais.

**Desktop.** Deixe o aplicativo de destino atrás do Studio e desative **Usar formulário de teste** para conferir a janela real. **Testar sem clicar** exibe um recorte com o alvo e o ponto detectados. Confira o método nas propriedades. O perfil automático permite usar imagem e OCR como alternativas. Em **Área OCR**, a opção **Redefinir área** substitui a região.

## Limites da prévia

- A lista conta vínculos diretos configurados, inclusive em passos desativados. Referências por variável, como `{{campo}}`, aparecem em um aviso separado. Confira manualmente os valores fornecidos por planilhas e expressões ao renomear.
- O Studio bloqueia a exclusão de uma definição que ainda tem vínculos diretos fora da seleção. Ao duplicar um grupo, ele cria nomes disponíveis e atualiza os vínculos internos da cópia.
- A organização é local a cada fluxo. Não há sincronização de bibliotecas entre arquivos. Os grupos ficam nos metadados do editor no JSON. Editores anteriores podem perder esses grupos ao salvar. Guarde uma cópia dos fluxos usados em produção.

## Referências de projeto

A hierarquia e o reaproveitamento de definições se inspiram no [Object Repository](https://docs.uipath.com/studio/standalone/latest/user-guide/about-object-repository) e no [guia de criação de repositórios](https://docs.uipath.com/studio/standalone/latest/user-guide/creating-an-object-repository). A inspeção e os testes de seletores seguem conceitos do [UI Explorer](https://docs.uipath.com/activities/other/latest/ui-automation/ui-explorer). O Unisul mantém os próprios formatos de fluxo e mecanismos de detecção.
