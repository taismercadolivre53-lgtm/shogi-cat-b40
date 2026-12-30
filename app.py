import os

from flask import Flask, render_template, send_from_directory


app = Flask(__name__)
app.config["BACKEND_URL"] = os.environ.get("BACKEND_URL", "").rstrip("/")


@app.route("/assets/<path:filename>")
def asset_file(filename):
    return send_from_directory(os.path.join(app.root_path, "assets"), filename)


@app.context_processor
def inject_globals():
    return {
        "backend_url": app.config["BACKEND_URL"],
    }


@app.route("/")
def menu():
    return render_template("menu.html")


@app.route("/jogar")
def jogar():
    return render_template(
        "mensagem.html",
        titulo="Jogar",
        mensagem="O motor de regras ainda sera implementado nesta etapa.",
    )


@app.route("/eventos")
def eventos():
    return render_template("eventos.html")


@app.route("/regras")
def regras():
    return render_template("regras.html")


@app.route("/configuracoes")
def configuracoes():
    return render_template("configuracoes.html")


@app.route("/nova-partida")
@app.route("/novapartida")
def nova_partida():
    return render_template(
        "mensagem.html",
        titulo="Nova partida",
        mensagem="A criacao da partida sera adicionada com o motor de regras.",
    )


@app.route("/partida/<partida_id>")
def partida(partida_id):
    return render_template(
        "mensagem.html",
        titulo="Partida",
        mensagem="A partida temporaria {0} sera criada apos a implementacao do motor de regras.".format(partida_id),
    )


@app.route("/desistir/<partida_id>")
def desistir(partida_id):
    return render_template(
        "mensagem.html",
        titulo="Partida encerrada",
        mensagem="A desistencia da partida {0} sera implementada nas etapas seguintes.".format(partida_id),
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
