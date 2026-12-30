# Shogi para Cat B40

Versao inicial do projeto de Shogi para navegador antigo, com frontend HTML/CSS
simples e backend Python Flask.

## Publicacao

1. O site estatico e publicado automaticamente pelo workflow do GitHub Pages.
2. Crie um Web Service no Render apontando para a raiz deste repositorio.
3. Defina a variavel `BACKEND_URL` no Render com a URL final do backend.
4. Conecte os links de jogo e eventos ao backend depois que ele estiver publicado.

Endereco do site estatico: https://taismercadolivre53-lgtm.github.io/shogi-cat-b40/
O site estatico nao inicia partidas nem consulta eventos em tempo real; isso
depende do backend Flask, que ainda precisa ser publicado.

O comando Render recomendado para iniciar o backend e:

```sh
gunicorn app:app
```

## Desenvolvimento local

```sh
python -m pip install -r requirements.txt
python app.py
```

Rotas principais:

- `/`
- `/jogar`
- `/eventos`
- `/regras`
- `/configuracoes`

Esta etapa cria apenas a estrutura inicial. O motor de regras e a IA ainda
nao fazem parte desta implementacao.

A imagem tradicional em `assets/bg/base-shogi.jpg` foi extraida da imagem-base
conceitual fornecida no PDF de planejamento e otimizada para a tela pequena.
O CSS aplica-a como fundo padrao; o backend serve os arquivos locais pela rota
`/assets/<caminho>`.
