# Unisul RPA 0.29 prévia 1

A [0.24](https://github.com/luizslrn/Unisul-RPA/releases/tag/v0.24) permanece estável. As etapas 0.24.1 a 0.29 estão reunidas nesta prévia para avaliação. Instale com sua conta normal. Para experimentar sem mudar a instalação atual, extraia o ZIP em outra pasta e use cópias dos seus fluxos. Fluxos com ações novas exigem esta prévia.

## Como conferir em poucos minutos

1. Abra `exemplos/projeto029/Principal.json` no Studio, mantendo `Calcular.json` na mesma pasta. Clique em **Executar**. O histórico deve mostrar **Resultado calculado • 42**. O exemplo usa 21 como entrada e devolve o dobro. Não acessa o ERP.
2. Na pasta do programa, com o ambiente Python do Unisul ativo, execute `python -m unisul.robot executar exemplos/projeto029/Principal.json --confirmar --sem-log`. O Robot deve terminar os quatro passos do projeto expandido. O terminal mostra os passos. Consulte o valor no Studio.
3. Em um fluxo novo, declare uma variável do tipo **Tabela** com a expressão `'[]'`. Use **Adicionar linha** duas vezes com `{"ID":1}` e `{"ID":2}`. Escreva em um arquivo novo com **Escrever intervalo**. Leia A1:A3 com **Ler intervalo** e use **Contar linhas**. O resultado deve ser 2. Se repetir, escolha outro nome para a saída.
4. Registre uma mensagem fictícia como `senha=exemplo`. Confira a substituição por **[protegido]** no histórico e ao exportar. Nunca teste com senhas reais.

## Entregas e limites

| Etapa | O que mudou | O que observar |
| --- | --- | --- |
| 0.24.1 | Migração opcional da instalação antiga para uma pasta sem versão. | A atualização comum preserva o caminho registrado. Ver instruções abaixo. |
| 0.25 | Declarar variável, tipo e escopo de fluxo ou bloco. Inventário pesquisável no painel Projeto, validação de expressões e operadores lógicos com avaliação curta. | Um grupo Atividades continua organizando a tela. Use blocos lógicos para limitar a vida das variáveis. A sugestão de nomes não prova que um ramo foi executado. |
| 0.26 | Filtrar, ordenar, buscar, contar, adicionar, remover, deduplicar e combinar tabelas. Criar XLSX, ler e escrever intervalos. | Tabela é uma lista de linhas com colunas iguais. A posição começa em 1. Combinar sem chave empilha linhas. Com chave, mantém as linhas da primeira tabela e exige chaves únicas na segunda. |
| 0.27 | **Chamar fluxo** abre uma rotina JSON local com entradas e saídas explícitas. A assinatura do cadastro do Robot cobre o conteúdo das rotinas ativas. | Alterar uma dependência exige revisar e salvar o cadastro. Esta conferência de conteúdo não assina o pacote de distribuição. |
| 0.28 | Redação de valores identificados por rótulos como senha, password, token, cookie, authorization e API key. Protege mensagens, histórico, exportação e mensagens do Robot. | A proteção é parcial. Um valor solto ou um rótulo desconhecido pode aparecer. Marque **Ocultar conteúdo no histórico** para toda mensagem privada. |
| 0.29 | Abas e pop-ups, retorno à inicial, espera por estado web, envio e download. Nova conferência antes do clique visual em elemento de desktop referenciado. | Os testes de navegador usam Chromium com página local. O comportamento em Firefox, RDP e no ERP precisa de validação no ambiente de destino. |

### Migração opcional da pasta antiga

Feche o Studio e saia do Robot pela bandeja. Guarde cópias dos dados. Desative o início automático do Robot antes de mudar o caminho. Revise os cadastros, atalhos personalizados e caminhos absolutos depois da mudança. O gerenciador de ZIP não move pastas. Não apague as instalações antigas por conta desta atualização.

- Windows x64, no PowerShell aberto na pasta do instalador, execute `.\Unisul-RPA-0.29-pre.1-Windows-x64.exe /PADRONIZAR=1`. Use uma conta sem elevação. A opção atende ao caminho registrado em `%LOCALAPPDATA%\Programs\Unisul RPA\0.24-pre.*` e move para `Aplicativo` se o destino estiver livre.
- Ubuntu ou Lubuntu x64 com X11, após instalar o DEB, execute `/usr/bin/unisul-rpa --padronizar --preparar` como seu usuário. O destino é `unisul-rpa/aplicativo` dentro da pasta de dados do usuário.
- Os testes conferem a preservação do ambiente do Unisul e de arquivos de exemplo alterados. Executáveis de terceiros com caminhos absolutos e instalações com várias cópias exigem revisão. Os instaladores não têm assinatura de produção.

### Planilhas e projetos

O limite de intervalo é 200 mil células. Use cabeçalhos preenchidos e únicos. A leitura usa os valores salvos das fórmulas, sem recalcular. A escrita grava texto literal, inclusive quando começa com sinal de igual. O modelo XLSX é opcional e a saída deve ser nova. Recursos avançados do Excel podem não ser preservados pelo openpyxl. Use um disco local com suporte a links físicos para publicar XLSX e downloads.

Salve o fluxo principal e escolha uma rotina na mesma pasta ou em subpasta. Use pares **interna=externa** separados por vírgulas, tanto nas entradas quanto nas saídas. O exemplo usa `base=valor` e `dobro=total`. O retorno ocorre após sucesso. Variáveis ficam isoladas, mas as ações podem acessar os recursos da execução. Abra apenas projetos confiáveis. Mantenha os nomes de elementos únicos em todo o projeto. O limite é de 500 ações expandidas, até oito chamadas aninhadas e 16 MB de rotinas, respeitados os limites do motor. As rotinas não podem trazer planilha vinculada, formulário de teste ou laço de planilha. A numeração dos passos expandidos pode diferir da tela principal.

### Navegador e privacidade

Dentro de **Usar navegador**, defina elementos CSS ou XPath. Após um clique que abre uma aba, use **Selecionar aba ou pop-up** com um trecho único do título ou URL. **Aguardar alvo web** pode aguardar estabilidade, habilitação ou ausência. **Enviar arquivo** requer um campo HTML de arquivo. **Baixar arquivo** faz um clique e aguarda o início do download. O tempo de transferência pode superar o limite. **Voltar à aba inicial** pode fechar a aba anterior. Estas ações não se conectam a abas pessoais já abertas.

O filtro de logs descarta o restante da mensagem ao detectar um padrão sensível. Capturas automáticas de erro são inibidas quando o fluxo ativo contém entrada de senha ou mensagem privada. Isto não limpa históricos antigos, arquivos de captura existentes, campos de depuração, telas, JSON ou dados gravados pelo próprio fluxo. Não insira segredos no JSON. O cofre de credenciais e a assinatura de produção ficaram adiados.

## Evidência e referências

- [Validação da versão estável](https://github.com/luizslrn/Unisul-RPA/actions/runs/52165149501) e [distribuição da 0.24](https://github.com/luizslrn/Unisul-RPA/actions/runs/52165581157).
- [Migração, reinstalação e preservação de dados](https://github.com/luizslrn/Unisul-RPA/actions/runs/52166602416) em Windows e Ubuntu, partindo da 0.24 prévia 8 em perfis de teste. O teste não reproduz todas as permissões de uma instalação corporativa.
- [Verificação intermediária](https://github.com/luizslrn/Unisul-RPA/actions/runs/52167033364) com 257 testes, abertura dos 18 painéis, chamada com resultado 42, ida e volta de duas linhas XLSX e Chromium em servidor local. O teste de upload seleciona um arquivo fictício e confere a reação da página. Não envia conteúdo para um servidor externo.
- Os resultados da revisão empacotada estão vinculados nas notas da pré-release. O código dos cenários está em `testes/graficos/teste_029.py`, `testes/unitarios` e `instalador`.
- Para estudar o desenho das ações foram consultados os exemplos públicos [UiPath Coded Automations](https://github.com/UiPath/codedautomations-samples) e [UI Automation Samples](https://github.com/UiPath/UIAutomation-Samples), em particular passagem de argumentos, escopo de planilhas, proteção de registros e operações de arquivos no navegador. São referências de comportamento. O formato de fluxo continua sendo o JSON do Unisul.
