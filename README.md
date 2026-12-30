# Shogi Cat B40

Jogo de Shogi contra IA, com interface de links HTML sem JavaScript e
processamento no servidor Flask. O navegador não precisa de conta, cookies ou
armazenamento local.

## Enderecos publicados

- GitHub Pages: https://taismercadolivre53-lgtm.github.io/shogi-cat-b40/
- Backend Render: https://shogi-cat-b40.onrender.com/

O Pages contem a entrada estatica e encaminha JOGAR, EVENTOS, REGRAS e
CONFIGURACOES ao backend. O Render e responsavel por partidas, regras, IA,
eventos e missoes. Servicos gratuitos podem hibernar; a primeira abertura
depois de um periodo parado pode demorar.

## Eventos

`events.py` mantem os 20 eventos diarios e cinco eventos de calendario. A
selecao diaria e estavel por data em `America/Sao_Paulo`; Ano Novo tem uma
janela curta na virada, e Carnaval/Pascoa sao calculados a partir da Pascoa
gregoriana. O evento e a dificuldade ficam fixos na partida iniciada.

As missoes sao verificadas no servidor com estatisticas registradas a partir
das jogadas legais. Fora de evento, `/configuracoes` oferece sete dificuldades
normais. Durante um evento, a dificuldade especial e bloqueada.

Os 25 fundos de evento estão em `assets/bg/events/`. O fundo padrão é
`assets/bg/base-shogi.jpg`. Os arquivos são servidos pelo Flask em
`/assets/<caminho>` e também são incluídos no repositório; não há hotlinks para
imagens externas.

## Desenvolvimento local

```sh
python -m pip install -r requirements.txt
python app.py
```

Rotas principais: `/`, `/jogar`, `/nova-partida`, `/partida/<id>`, `/eventos`,
`/regras` e `/configuracoes`.

As partidas ficam temporariamente na memoria do processo e expiram apos seis
horas. Reiniciar ou hibernar o servico encerra as partidas ativas.

## Testes

```sh
python -m unittest discover -s tests -v
```
