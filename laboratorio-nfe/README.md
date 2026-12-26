# Laboratório de NF-e · Unisul RPA 0.14

[Baixar kit de teste](https://github.com/luizslrn/Unisul-RPA/releases/download/v0.14/Kit-NFe.zip) · [Baixar vídeo de 46 s](Teste-NFe.mp4?raw=true) · [Planilha processada](notas-processadas.xlsx?raw=true) · [Ver fluxo](fluxo.json)

**Resultado no Linux X11**. O robô confirmou cinco notas fictícias, no valor total de R$ 5.609,64. O ID 2 manteve o valor Sim. O segundo acionamento encontrou zero pendências. Na [prova de divergência](recusa-ID-3.png), uma diferença de R$ 1,00 no ID 3 interrompeu o lote sem marcar a linha.

![Central ao fim das cinco confirmações, com a coluna Registro lida do XLSX](resultado.png)

O objetivo é acompanhar cada nota desde a leitura da linha até o OK na coluna Registro. O simulador local usa a Central de Compras do HTML como referência. Ele funciona sem navegador, sem rede e sem acesso ao Sankhya ou à SEFAZ. Use somente os dados fictícios incluídos.

## Como repetir o teste

1. Abra o Unisul RPA 0.14 pela primeira vez com iniciar.sh ou iniciar.bat para preparar o Python da aplicação. O Tesseract com o idioma português precisa estar instalado. Use X11 no Linux. O monitor principal precisa ter pelo menos 1200 × 700 e escala de 100% para o retângulo de OCR do fluxo.
2. Extraia o ZIP na pasta do Unisul. A pasta Laboratorio-NFe precisa ficar ao lado de iniciar.sh e iniciar.bat. Feche o Excel e o LibreOffice. Utilize uma pasta local com permissão de escrita.
3. Com o Studio aberto, inicie o simulador. No Linux, abra um terminal na pasta do Unisul e execute `bash Laboratorio-NFe/abrir_simulador.sh`. No Windows, abra `Laboratorio-NFe\abrir_simulador.bat`. Mantenha uma única instância. A central abre em tela cheia com o cursor no ID. Use Alt+Tab para voltar ao Studio.
4. No Studio, clique em **Abrir** e escolha **Laboratorio-NFe/fluxo.json**. Autorize a leitura de **notas.xlsx** da mesma pasta. Se o Studio solicitar a planilha, selecione esse arquivo. Em **Para cada NF-e → Ver notas pendentes**, confira os IDs 1, 3, 4, 5 e 6.
5. Deixe **Usar formulário de teste** desligado, pois a janela de destino é um aplicativo separado. Clique em **Executar** e confirme. O robô vai ativar a janela de título exato **Unisul - Laboratorio NF-e 014**. Deixe o teclado e o mouse livres. Para interromper, mantenha Esc pressionado.
6. Quando o Studio voltar, confira o histórico. Use Alt+Tab para ver a central. Feche-a em **Sair** e abra **notas.xlsx**. A coluna G deve conter, na ordem, **OK, Sim, OK, OK, OK, OK**. O Unisul cria uma cópia de segurança com o prefixo notas-antes-.

## O que acontece no laço

- O bloco **Para cada NF-e** seleciona as linhas com número de nota e Registro vazio. O ID 2 já traz Sim, portanto não precisa de XML.
- Em cada passagem, o fluxo preenche ID, NumNota, DataValidade, ArquivoXML e Total. Tab muda o campo. Ao sair do campo de arquivo, o simulador lê o XML na subpasta **xml**. Por exemplo, **101023.xml** é o arquivo do ID 1. Os nomes relativos permitem mover a pasta inteira. A soma de Valor01 e Valor02 é uma fórmula com resultado salvo no XLSX.
- O último Enter solicita a confirmação. O simulador valida a data, o número da nota, a soma dos itens e o total, recusa duplicatas e grava as confirmações em **confirmacoes.jsonl**. O painel da direita só lê o XLSX em disco.
- O Unisul verifica se a mensagem de sucesso já estava presente antes do Enter e espera até 7 segundos para ler **Nota confirmada** por OCR. Só então ele grava **OK** no ID atual, confere o arquivo e passa ao próximo. O botão **Simular em cópia** não executa essa interação.
- Se uma confirmação falhar, confira o diário, a planilha e o arquivo **notas.xlsx.trilha-pendente.txt** antes de retomar. Uma falha de OCR pode acontecer depois da confirmação. Não repita o lançamento sem conferir.

## Repetição e falha controlada

Com a mesma planilha concluída, clique em Executar novamente. O Studio informa que não há notas pendentes. Para repetir do zero, feche o simulador, renomeie a pasta do teste anterior, extraia outra cópia limpa e reabra o fluxo.

Para reproduzir a recusa em uma cópia limpa, abra **xml/101025.xml** em um editor de texto. Troque as duas ocorrências de **316.00** por **317.00** e **340.90** por **341.90**. Salve e rode o fluxo. O ID 1 recebe OK. O ID 2 conserva Sim. O ID 3 apresenta R$ 340,90 na planilha e R$ 341,90 no XML. O simulador recusa a nota e o Unisul interrompe o lote. Os registros de 3 a 6 continuam vazios.

## Escopo da verificação

Testado no Linux X11 com o Studio 0.14 e Tesseract em português. A execução foi iniciada por um ensaio automatizado que abriu o fluxo no Studio e respondeu aos diálogos. O próprio Unisul enviou as teclas, fez o OCR e salvou o XLSX. O vídeo inclui a consulta da planilha e a tentativa de nova execução.

A pasta **resultado** contém a planilha processada durante a gravação, o histórico, as confirmações, os tempos observados e uma captura da falha controlada em outra cópia. Use esses arquivos apenas para comparar.

Os XMLs têm estrutura simplificada, sem assinatura nem validade fiscal. O teste não valida os seletores, janelas, permissões, importador ou mensagens do ERP real. O fluxo usa campos e coordenadas deste laboratório. O inicializador do Windows foi incluído para uso local e não foi executado neste ensaio.
