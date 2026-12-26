# Acompanhar uma execução e escolher uma versão

> Guia histórico. Desde a 0.21 estável, os ZIPs ficam nas releases. Para migrar das prévias, consulte o [guia de atualização](atualizar.md). Os gerenciadores antigos não baixam mais os ZIPs.

[Baixar a prévia 0.19](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.19-preview.1/Unisul-RPA-0.19-pre.1.zip) · [Instalação e requisitos](../README.md) · [Histórico](../CHANGELOG.md)

Quem está na 0.18 ou em versões anteriores precisa baixar a 0.19 uma vez. Extraia o ZIP em uma pasta nova. Dentro de **Unisul-RPA**, abra `iniciar.bat` no Windows ou rode `bash iniciar.sh` no Linux. A versão estável atual é a 0.21.

## Manter o Studio aberto

**Manter Studio aberto** vem marcado no rodapé. A preferência vale para o computador e fica salva fora dos arquivos JSON. Ao executar ou depurar, a janela passa para trás para dar espaço ao aplicativo de destino. Para ver as duas, deixe-as lado a lado antes de começar. Se preferir a janela oculta durante a execução, desmarque a opção.

![Studio acompanhando uma espera no passo 02, com o botão Parar ativo](imagens/execucao-019.png)

- Durante a execução, o editor bloqueia alterações. O rodapé mostra o progresso. Em fluxos completos sem passos desativados, a lista acompanha a ação em curso quando ela está expandida e visível na árvore. As propriedades continuam mostrando a seleção de edição.
- **Parar**, ao lado de **Executar**, pede a interrupção durante a preparação, a execução e as pausas. Se o robô estiver usando o mouse ou a janela estiver coberta, segure **Esc**. O painel de depuração também tem seu próprio comando de parada.
- A parada é cooperativa. Espere a edição ser liberada. Operações externas já enviadas podem terminar. Documentos confirmados, arquivos alterados e células gravadas permanecem assim. Se interromper um lote de NF-e, confira o último ID no ERP antes de retomar e use **Para cada NF-e → Revisar interrupção**.
- Deixe o destino em primeiro plano. Para o mouse e teclado do desktop, o Studio interrompe ações quando identifica que atingiriam o próprio editor. Em buscas por OCR ou imagem, delimite a área do aplicativo para evitar textos repetidos. A indicação de alvos e o teste sem clique continuam ocultando o editor durante a captura.

### Teste sem acessar um sistema externo

Crie um fluxo com **Aguardar** por 15 segundos e depois **Definir variável** com o nome `fim` e o texto `ok`. Desative o formulário de teste. Execute, espere o destaque em **Aguardar** e pressione **Parar**. Abra **Variáveis** e confira que `fim` ainda não recebeu valor. Execute novamente e espere concluir. Agora `fim` deve valer `ok`.

## Procurar atualizações

![Gerenciador mostrando a versão em uso, a estável e prévias anteriores](imagens/versoes-019.png)

1. Com o robô parado, clique em **Procurar atualizações** no rodapé. A consulta é manual. O catálogo mostra a versão em uso, a estável, as prévias e pacotes antigos, inclusive os do Trilha.
2. Selecione uma linha. **Notas da versão** abre a publicação no navegador. **Baixar ZIP** guarda apenas o arquivo. **Instalar em nova pasta** verifica e extrai a versão escolhida.
3. Escolha uma pasta de destino, como a pasta onde você guarda seus programas. Uma instalação da 0.19 cria a subpasta `Unisul-RPA-0.19-pre.1`. Se o nome já existir, escolha outro local. A pasta atual e seus fluxos são preservados.
4. Clique em **Abrir pasta**. Salve seu trabalho e abra o iniciador da versão escolhida. As dependências são preparadas no primeiro uso. Para voltar, abra o iniciador da pasta anterior. Atalhos existentes continuam apontando para a versão antiga.

Guarde os projetos em uma pasta própria e use cópias ao testar versões antigas. Ações mais recentes podem ser incompatíveis. O gerenciador não migra dependências, atalhos nem projetos e não inicia código baixado automaticamente.

### Rede e integridade

A consulta lê o [catálogo público](https://github.com/luizslrn/Unisul-RPA/blob/pacotes/SHA256SUMS) por HTTPS. O download pede ao GitHub somente o pacote escolhido. O recurso não envia fluxos, planilhas ou logs. Se a consulta falhar, confira o acesso a `raw.githubusercontent.com` e clique em **Verificar de novo**. O catálogo pode demorar alguns minutos para refletir uma publicação. Ao cancelar, uma leitura de rede em andamento pode levar alguns segundos para terminar.

O SHA-256 detecta divergências entre ZIP e catálogo. Ambos vêm do mesmo repositório e a verificação não equivale a uma assinatura independente. A instalação rejeita links simbólicos, caminhos fora da pasta e pacotes sem os iniciadores. Limites desta prévia são 32 MiB de download por ZIP, 128 MiB descompactados e 3.000 entradas.

### Verificação para desenvolvimento

Com as dependências instaladas, rode `python -m unittest discover -s testes/unitarios`. Para testar a interface, use `python -m testes.graficos.teste_execucao` em uma sessão gráfica de teste com escala de 100%. Esse ensaio usa entrada simulada, um catálogo local de teste e preferências temporárias. A validação gráfica desta prévia foi feita no Linux X11. A validação nativa no Windows continua pendente.
