# Shogi para Cat B40

Jogo de Shogi feito para navegador antigo, com interface HTML/CSS sem JavaScript
e backend Python Flask. A primeira versao jogavel inclui uma partida contra uma
IA basica, regras de movimento, promocoes, capturas e pecas na mao.

## Publicacao

O site estatico e publicado pelo GitHub Pages, mas o Pages nao executa Flask.
Para jogar publicamente, crie o Web Service do Render a partir deste repositorio:

https://render.com/deploy?repo=https://github.com/taismercadolivre53-lgtm/shogi-cat-b40

O blueprint `render.yaml` configura o comando e gera `SECRET_KEY` para assinar
o estado da partida. Depois que o Render criar o servico, sera necessario
atualizar os links de jogo nas paginas estaticas com a URL real do backend e
publicar o Pages novamente. A variavel `BACKEND_URL` so fica disponivel nos
templates Flask; o GitHub Pages nao processa variaveis de ambiente.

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

O estado de cada partida fica no cookie de sessao assinado e requer cookies
habilitados no navegador. A IA usa uma busca curta e heuristica material; nao
e um motor de torneio. Os eventos ainda nao foram implementados.

A imagem tradicional em `assets/bg/base-shogi.jpg` foi extraida da imagem-base
conceitual fornecida no PDF de planejamento e otimizada para a tela pequena.
O CSS aplica-a como fundo padrao; o backend serve os arquivos locais pela rota
`/assets/<caminho>`.
