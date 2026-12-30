# Shogi para Cat B40

Jogo de Shogi feito para navegador antigo, com interface HTML/CSS sem JavaScript
e backend Python Flask. A primeira versao jogavel inclui uma partida contra uma
IA basica, regras de movimento, promocoes, capturas e pecas na mao.

## Publicacao

O site estatico e publicado pelo GitHub Pages, mas o Pages nao executa Flask.
Para jogar publicamente, crie o Web Service do Render a partir deste repositorio:

https://render.com/deploy?repo=https://github.com/taismercadolivre53-lgtm/shogi-cat-b40

O blueprint `render.yaml` configura o servico no plano gratuito. O estado
temporario das partidas fica na memoria do servidor e expira apos seis horas;
nao exige cookies, conta ou armazenamento do navegador. Uma reinicializacao do
servico encerra as partidas em andamento. Depois que o Render criar o servico,
sera necessario atualizar os links de jogo nas paginas estaticas com a URL
real do backend e publicar o Pages novamente.

Pagina estatica: https://taismercadolivre53-lgtm.github.io/shogi-cat-b40/

## Desenvolvimento local

```sh
python -m pip install -r requirements.txt
python app.py
```

Rotas principais:

- `/`
- `/jogar`
- `/nova-partida`
- `/partida/<id>`
- `/eventos`
- `/regras`
- `/configuracoes`

O estado temporario da partida fica na memoria do processo Flask, associado a
um identificador na URL. A IA usa uma busca curta e heuristica material; nao e
um motor de torneio. Os eventos ainda nao foram implementados.

A imagem tradicional em `assets/bg/base-shogi.jpg` foi extraida da imagem-base
conceitual fornecida no PDF de planejamento e otimizada para a tela pequena.
O CSS aplica-a como fundo padrao; o backend serve os arquivos locais pela rota
`/assets/<caminho>`.
