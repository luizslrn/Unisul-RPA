# Unisul Robot · 0.24 prévia 8

O Robot roda fluxos JSON salvos no Studio. Você pode fechar o editor depois de abrir o painel. Cada execução usa um processo separado.

![Central do Robot depois de uma conferência agendada](imagens/robot-024.png)

## Primeiro teste em dois minutos

1. Em **Procurar atualizações**, escolha **0.24 prévia 8**. Outra opção é [baixar o pacote completo](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.24-preview.8/Unisul-RPA-0.24-pre.8.zip) e extraí-lo em uma pasta separada.
2. Abra **Robot** no rodapé do Studio. Para iniciar o painel diretamente, use `iniciar.bat --robot` no Windows ou `bash iniciar.sh --robot` no Linux X11, na pasta do programa.
3. Clique em **Nova automação** e localize [exemplos/robot024/conferencia.json](../exemplos/robot024/conferencia.json). Deixe [pedidos.csv](../exemplos/robot024/pedidos.csv) na mesma pasta. O exemplo apenas lê o arquivo e registra três mensagens.
4. Marque **Guardar os eventos no Histórico local do Studio**. Clique em **Verificar fluxo** e confira os três registros. Salve e clique em **Executar**. Em **Histórico → Ver resultado**, procure P001, P002 e P003.
5. Em **Automações → Editar → Agendamento**, selecione **Uma vez**. Escolha uma hora dois minutos à frente, marque **Ativar agendamento**, salve e confirme. Feche o Studio, deixe o Robot aberto e confira se aparece um segundo resultado com origem **Agenda**. O agendamento único termina aí.
6. Para testar a fila, use **Pausar fila**. A pausa continua após reabrir o Robot. Coloque a conferência e [Soma de três valores](../exemplos/previa016/soma.json) na fila. Ao retomar, o segundo fluxo aguarda o primeiro. **Cancelar pendente** retira uma tarefa antes do início. **Parar** pede a interrupção do processo atual. Uma operação já enviada pode levar algum tempo para terminar.

## Horários e continuidade

- A hora é a do computador. Dias úteis significa segunda a sexta, inclusive feriados. A opção mensal pula meses sem o dia escolhido. O intervalo é em minutos e começa ao salvar. O próximo intervalo é contado a partir da verificação do horário.
- Para disparar ao entrar na sessão, ative a abertura automática em **Preferências** e escolha **Ao iniciar sessão** no cadastro. O ajuste usa a inicialização do usuário do Windows ou o autostart XDG no Linux. Desative-o antes de mover ou remover a instalação. Abrir manualmente o painel não dispara o login.
- O computador precisa estar ligado, com sessão iniciada e Robot aberto ou na bandeja. Fechar pelo X envia o painel à bandeja quando disponível. Use **Sair** antes de atualizar o programa. Sem bandeja, mantenha a janela minimizada.
- O agendador verifica os horários a cada segundo. Atraso de mais de 60 segundos para detectar uma ocorrência gera **Requer atenção**. A fila pode esperar mais tempo se estiver pausada, houver uma janela de confirmação aberta ou o executor estiver ocupado. Novas ocorrências do mesmo cadastro em fila ou em execução são ignoradas.
- Uma falha, uma parada em andamento ou uma tarefa em aberto ao reiniciar suspende o cadastro. Confira o resultado e o sistema de destino. Em NF-e, verifique o ERP e use **Para cada NF-e → Revisar interrupção** no Studio antes de liberar o cadastro com **Editar → Salvar**. O Robot não desfaz efeitos externos e não garante processamento único no ERP.
- O Robot verifica o SHA-256 do JSON cadastrado antes de executar. Após editar o fluxo, revise e salve novamente. Planilhas e arquivos externos podem mudar entre execuções. Use apenas fluxos e fontes confiáveis. O painel armazena cadastros e resultados em SQLite nos dados locais do usuário e exibe os últimos 250 resultados. Os eventos detalhados são opcionais e compartilham o limite de 50 execuções do Studio.

## O que pode rodar em segundo plano

Planilhas, cálculos, arquivos, HTTP e fluxos web compatíveis dispensam mouse e teclado. O navegador fica oculto por padrão nesses fluxos. Para ações de arquivo, escolha a pasta de trabalho. Para trocar a origem dos dados, informe outro XLSX ou CSV no cadastro.

Fluxos de desktop precisam de uma sessão gráfica ativa e desbloqueada. Ao iniciar, há três segundos para focar o destino. Prefira identificar a janela no próprio fluxo. Não use o computador durante os cliques. Ações de tela agendadas dependem da verificação da sessão pelo Windows ou por `loginctl` no Linux X11. O modo de tela no Wayland não é suportado. Fluxos com caixas de mensagem ou entrada são manuais. Para o formulário de teste do Studio, use o editor.

## Terminal

Na pasta do programa, após a instalação, use o Python do ambiente local. No Windows, substitua `.venv/bin/python` por `.venv\Scripts\python.exe`.

```sh
.venv/bin/python -m unisul.robot validar exemplos/robot024/conferencia.json
.venv/bin/python -m unisul.robot executar exemplos/robot024/conferencia.json --confirmar
```

A validação confere os dados sem executar as ações. A execução direta emite eventos JSON por linha, aceita `--planilha`, `--pasta`, `--visivel` e `--sem-log` e usa o mesmo bloqueio de execução do Studio desta versão. O terminal executa fora da fila do painel. Os códigos de saída são 0 para sucesso, 1 para erro de execução, 2 para validação ou preparação, 75 para executor ocupado e 130 para interrupção.

## Testes do projeto

Execute `python -m unittest discover -s testes/unitarios` no ambiente preparado. Em um perfil de teste, use `python -m testes.graficos.teste_robot` para conferir a fila com processos reais e dados de exemplo. O teste não habilita a abertura automática do sistema.

## Windows • Robot abre apenas como administrador

1. No Robot anterior, use **Sair** pelo painel ou pela bandeja. Fechar no X pode deixar o processo ativo. Aguarde o fim das execuções e feche outras janelas do Studio.
2. No Studio, instale a **0.24 prévia 8** em **Procurar atualizações**. Abra normalmente e clique em **Robot**. Com a central já aberta, o botão deve trazê-la para frente.
3. Se o Windows negar gravação, confira o caminho exibido. Aceite o reparo apenas se for a pasta Robot do seu próprio perfil. Se o Windows impedir o reparo, abra o Robot uma vez com elevação **na mesma conta** e use **Preferências → Reparar acesso à pasta do Robot**. Se o Windows exigir credenciais de outra conta, solicite ajuda ao responsável pelo computador.
4. Escolha **Sair**, feche o Studio e teste novamente sem elevação. Se ainda falhar, guarde a mensagem exibida. Não apague a pasta Robot, o banco central.sqlite3 ou os arquivos de bloqueio.

O reparo é opcional. Ele usa o Windows para conceder à conta atual a permissão de modificar a pasta local do Robot e seus arquivos por herança. Não redefine permissões de outras contas. Políticas corporativas, restrições explícitas ou arquivos que não herdam as permissões podem exigir intervenção do administrador. Evite executar fluxos com privilégios elevados.
