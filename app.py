import os
import secrets

from flask import Flask, abort, redirect, render_template, request, send_from_directory, session, url_for

from shogi import (
    HAND_PIECES,
    _base,
    _promoted,
    _side,
    apply_move,
    choose_ai_move,
    in_check,
    legal_moves,
    new_position,
)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["BACKEND_URL"] = os.environ.get("BACKEND_URL", "").rstrip("/")
PIECE_NAMES = {
    "P": "Peao",
    "L": "Lanca",
    "N": "Cavalo",
    "S": "Prata",
    "G": "Ouro",
    "B": "Bispo",
    "R": "Torre",
    "K": "Rei",
}
PIECE_SYMBOLS = {
    "P": "歩", "L": "香", "N": "桂", "S": "銀", "G": "金",
    "B": "角", "R": "飛", "K": "玉",
}
PROMOTED_SYMBOLS = {
    "P": "と", "L": "杏", "N": "圭", "S": "全", "B": "馬", "R": "龍",
}


def _game_view(game, selected=None, selected_drop=None, message=None):
    position = game["position"]
    board = position["board"]
    moves = legal_moves(position, "b") if not game["ended"] else []
    legal_targets = {
        move[1] for move in moves
        if (selected_drop and move[3] == selected_drop)
        or (selected is not None and move[0] == selected)
    }
    rows = []
    for y in range(9):
        row = []
        for x in range(9):
            square = y * 9 + x
            code = board[square]
            symbol = None
            side = None
            if code:
                side = _side(code)
                base = _base(code)
                symbol = PROMOTED_SYMBOLS.get(base) if _promoted(code) else PIECE_SYMBOLS[base]
            row.append({
                "square": square,
                "piece": code,
                "side": side,
                "symbol": symbol,
                "selected": selected == square,
                "legal": square in legal_targets,
            })
        rows.append(row)
    hand = position["hands"]["b"]
    ai_hand = position["hands"]["w"]
    checked = in_check(position, position["turn"]) if not game["ended"] else False
    return render_template(
        "jogar.html",
        game=game,
        board_rows=rows,
        hand=hand,
        ai_hand=ai_hand,
        hand_pieces=HAND_PIECES,
        piece_names=PIECE_NAMES,
        csrf_token=session["csrf_token"],
        selected=selected,
        selected_drop=selected_drop,
        pending_promotion=session.get("pending_promotion"),
        message=message,
        checked=checked,
    )


def _ensure_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(24)


def _finish_if_no_moves(game):
    position = game["position"]
    turn = position["turn"]
    if legal_moves(position, turn):
        return False
    game["ended"] = True
    game["winner"] = "b" if turn == "w" else "w"
    game["result"] = "xeque-mate" if in_check(position, turn) else "sem movimentos legais"
    return True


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


@app.route("/health")
def health():
    return {"status": "ok"}


@app.route("/jogar")
def jogar():
    game = session.get("game")
    if not game:
        _ensure_csrf_token()
        return render_template(
            "jogar.html",
            game=None,
            csrf_token=session["csrf_token"],
            message=None,
        )
    return redirect(url_for("partida", partida_id=game["id"]))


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
    _ensure_csrf_token()
    session["game"] = {
        "id": secrets.token_urlsafe(8),
        "position": new_position(),
        "ended": False,
        "winner": None,
        "result": None,
    }
    session.pop("selected_square", None)
    session.pop("selected_drop", None)
    session.pop("pending_promotion", None)
    return redirect(url_for("partida", partida_id=session["game"]["id"]))


@app.route("/partida/<partida_id>")
def partida(partida_id):
    game = session.get("game")
    if not game or game["id"] != partida_id:
        return redirect(url_for("jogar"))
    return _game_view(
        game,
        selected=session.get("selected_square"),
        selected_drop=session.get("selected_drop"),
    )


@app.route("/jogar/<partida_id>", methods=["POST"])
@app.route("/partida/<partida_id>/jogada", methods=["POST"])
def jogada(partida_id):
    game = session.get("game")
    if not game or game["id"] != partida_id:
        abort(404)
    if request.form.get("csrf_token") != session.get("csrf_token"):
        abort(400)

    position = game["position"]
    selected = session.get("selected_square")
    selected_drop = session.get("selected_drop")
    message = None
    action = request.form.get("action")

    if action == "desistir":
        game["ended"] = True
        game["winner"] = "w"
        game["result"] = "desistencia"
        session.pop("selected_square", None)
        session.pop("selected_drop", None)
        session.pop("pending_promotion", None)
        return _game_view(game, message="Voce desistiu da partida.")

    if game["ended"]:
        return _game_view(game, selected, selected_drop, "Esta partida ja terminou.")

    if action == "drop":
        piece = request.form.get("piece", "")
        if piece not in HAND_PIECES or not position["hands"]["b"].get(piece, 0):
            message = "Essa peca nao esta na sua mao."
        elif selected_drop == piece:
            session.pop("selected_drop", None)
            session.pop("pending_promotion", None)
            selected_drop = None
        else:
            session["selected_drop"] = piece
            session.pop("selected_square", None)
            session.pop("pending_promotion", None)
            selected_drop = piece
            selected = None
    elif action == "promote":
        pending = session.get("pending_promotion")
        if not pending:
            abort(400)
        promote = request.form.get("promote") == "1"
        move = next(
            (move for move in legal_moves(position, "b")
             if move[0] == pending["source"] and move[1] == pending["target"]
             and move[2] == promote),
            None,
        )
        if move is None:
            abort(400)
        position = apply_move(position, move, "b")
        game["position"] = position
        session.pop("pending_promotion", None)
        session.pop("selected_square", None)
        session.pop("selected_drop", None)
        selected = None
        selected_drop = None
    elif action == "square":
        try:
            square = int(request.form.get("square", ""))
            if not 0 <= square < 81:
                raise ValueError
        except ValueError:
            abort(400)
        piece = position["board"][square]
        if selected_drop:
            move = next((move for move in legal_moves(position, "b")
                         if move[3] == selected_drop and move[1] == square), None)
            if move:
                position = apply_move(position, move, "b")
                game["position"] = position
                session.pop("selected_drop", None)
                selected_drop = None
            else:
                message = "Voce nao pode colocar essa peca nessa casa."
        elif selected is not None:
            matching_moves = [move for move in legal_moves(position, "b")
                              if move[0] == selected and move[1] == square]
            if len(matching_moves) > 1:
                session["pending_promotion"] = {
                    "source": selected,
                    "target": square,
                }
                session.pop("selected_square", None)
                selected = None
                message = "Deseja promover a peca?"
            elif matching_moves:
                move = matching_moves[0]
                position = apply_move(position, move, "b")
                game["position"] = position
                session.pop("selected_square", None)
                selected = None
            elif piece and _side(piece) == "b":
                session["selected_square"] = square
                selected = square
                message = "Peca selecionada."
            else:
                message = "Movimento ilegal. Escolha uma casa destacada."
        elif piece and _side(piece) == "b":
            session["selected_square"] = square
            selected = square
        else:
            message = "Selecione uma das suas pecas."
    else:
        abort(400)

    if game["position"]["turn"] == "w" and not _finish_if_no_moves(game):
        ai_move = choose_ai_move(game["position"])
        if ai_move is None:
            _finish_if_no_moves(game)
        else:
            game["position"] = apply_move(game["position"], ai_move, "w")
            _finish_if_no_moves(game)
            message = "A IA jogou."

    if game["ended"]:
        session.pop("selected_square", None)
        session.pop("selected_drop", None)
        session.pop("pending_promotion", None)
        selected = None
        selected_drop = None
    return _game_view(game, selected, selected_drop, message)


@app.route("/desistir/<partida_id>", methods=["POST"])
def desistir(partida_id):
    game = session.get("game")
    if not game or game["id"] != partida_id:
        return redirect(url_for("jogar"))
    if request.form.get("csrf_token") != session.get("csrf_token"):
        abort(400)
    game["ended"] = True
    game["winner"] = "w"
    game["result"] = "desistencia"
    session.pop("pending_promotion", None)
    session.pop("selected_square", None)
    session.pop("selected_drop", None)
    return redirect(url_for("partida", partida_id=partida_id))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
