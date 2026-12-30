# Shogi para Cat B40

Versao inicial do projeto de Shogi para navegador antigo, com frontend HTML/CSS
simples e backend Python Flask.

## Publicacao

1. Publique este repositorio no GitHub Pages.
2. Crie um Web Service no Render apontando para a raiz deste repositorio.
3. Defina a variavel `BACKEND_URL` no Render com a URL final do backend.
4. Atualize o endereco do backend em `index.html` uma unica vez.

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

Esta etapa cria apenas a estrutura inicial. O motor de regras, a IA e as
imagens ainda nao fazem parte desta implementacao.
