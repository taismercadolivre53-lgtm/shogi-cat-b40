import os
import secrets
import time

from flask import Flask, abort, redirect, render_template, send_from_directory, url_for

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
app.config["BACKEND_URL"] = os.environ.get("BACKEND_URL", "").rstrip("/")
GAME_TTL_SECONDS = 6 * 60 * 60
GAMES = {}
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


def _position_key(position):
    return (
        tuple(position["board"]),
        tuple(
            (side, tuple(position["hands"][side][piece] for piece in HAND_PIECES))
            for side in ("b", "w")
        ),
        position["turn"],
    )


def _get_game(game_id):
    game = GAMES.get(game_id)
    if game and game["expires_at"] <= time.time():
        del GAMES[game_id]
        return None
    return game


def _game_view(game, message=None):
    position = game["position"]
    board = position["board"]
    moves = legal_moves(position, "b") if not game["ended"] else []
    selected = game["selected_square"]
    selected_drop = game["selected_drop"]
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
                "player_from": game["last_moves"]["b"] is not None
                and game["last_moves"]["b"]["source"] == square,
                "player_to": game["last_moves"]["b"] is not None
                and game["last_moves"]["b"]["target"] == square,
                "ai_from": game["last_moves"]["w"] is not None
                and game["last_moves"]["w"]["source"] == square,
                "ai_to": game["last_moves"]["w"] is not None
                and game["last_moves"]["w"]["target"] == square,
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
        selected=selected,
        selected_drop=selected_drop,
        pending_promotion=game["pending_promotion"],
        message=message,
        checked=checked,
    )


def _finish_if_no_moves(game):
    position = game["position"]
    turn = position["turn"]
    if legal_moves(position, turn):
        return False
    game["ended"] = True
    game["winner"] = "b" if turn == "w" else "w"
    game["result"] = "xeque-mate" if in_check(position, turn) else "sem movimentos legais"
    return True


def _record_move(game, move, side):
    previous = game["position"]
    next_position = apply_move(previous, move, side)
    game["position"] = next_position
    game["last_move"] = {
        "source": move[0],
        "target": move[1],
        "side": side,
    }
    game["last_moves"][side] = {
        "source": move[0],
        "target": move[1],
    }
    gave_check = in_check(next_position, next_position["turn"])
    game["history"].append({
        "key": _position_key(next_position),
        "side": side,
        "gave_check": gave_check,
    })
    repeated = [index for index, entry in enumerate(game["history"])
                if entry["key"] == _position_key(next_position)]
    if len(repeated) >= 4:
        span = game["history"][repeated[-4] + 1:]
        perpetual_checker = next(
            (candidate for candidate in ("b", "w")
             if any(entry["side"] == candidate for entry in span)
             and all(entry["gave_check"] for entry in span
                     if entry["side"] == candidate)),
            None,
        )
        game["ended"] = True
        game["winner"] = ("w" if perpetual_checker == "b" else "b") \
            if perpetual_checker else None
        game["result"] = "xeque perpetuo" if perpetual_checker else "repeticao"
        return
    _finish_if_no_moves(game)


def _play_ai_reply(game):
    if game["ended"]:
        return
    move = choose_ai_move(game["position"])
    if move is None:
        _finish_if_no_moves(game)
        return
    _record_move(game, move, "w")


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
    return render_template("jogar.html", game=None, message=None)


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
    for game_id in [key for key, game in GAMES.items()
                    if game["expires_at"] <= time.time()]:
        del GAMES[game_id]
    game_id = secrets.token_urlsafe(12)
    position = new_position()
    GAMES[game_id] = {
        "id": game_id,
        "position": position,
        "ended": False,
        "winner": None,
        "result": None,
        "selected_square": None,
        "selected_drop": None,
        "pending_promotion": None,
        "last_move": None,
        "last_moves": {"b": None, "w": None},
        "history": [{"key": _position_key(position), "side": None, "gave_check": False}],
        "expires_at": time.time() + GAME_TTL_SECONDS,
    }
    return redirect(url_for("partida", partida_id=game_id))


@app.route("/partida/<partida_id>")
def partida(partida_id):
    game = _get_game(partida_id)
    if not game:
        return render_template(
            "jogar.html",
            game=None,
            message="Esta partida expirou ou nao existe. Inicie uma nova partida.",
        ), 404
    game["expires_at"] = time.time() + GAME_TTL_SECONDS
    return _game_view(game)

@app.route("/partida/<partida_id>/casa/<int:square>")
def selecionar_casa(partida_id, square):
    game = _get_game(partida_id)
    if not game or not 0 <= square < 81:
        abort(404)
    game["expires_at"] = time.time() + GAME_TTL_SECONDS
    if game["ended"] or game["pending_promotion"]:
        return _game_view(game)

    position = game["position"]
    selected_drop = game["selected_drop"]
    selected = game["selected_square"]
    piece = position["board"][square]

    if selected_drop:
        move = next((candidate for candidate in legal_moves(position, "b")
                     if candidate[3] == selected_drop and candidate[1] == square), None)
        if move:
            game["selected_drop"] = None
            _record_move(game, move, "b")
            _play_ai_reply(game)
            return _game_view(game, "A IA jogou." if game["last_move"]["side"] == "w" else None)
        return _game_view(game, "Nao e possivel colocar essa peca nessa casa.")

    if selected is None or (piece and _side(piece) == "b"):
        if piece and _side(piece) == "b":
            game["selected_square"] = square
            game["selected_drop"] = None
            return _game_view(game)
        if selected is None:
            return _game_view(game, "Selecione uma das suas pecas.")

    candidates = [move for move in legal_moves(position, "b")
                  if move[0] == selected and move[1] == square]
    if len(candidates) > 1:
        game["pending_promotion"] = {"source": selected, "target": square}
        game["selected_square"] = None
        return _game_view(game, "Escolha se deseja promover.")
    if candidates:
        game["selected_square"] = None
        _record_move(game, candidates[0], "b")
        _play_ai_reply(game)
        return _game_view(game, "A IA jogou." if game["last_move"]["side"] == "w" else None)
    return _game_view(game, "Movimento ilegal. Escolha uma casa destacada.")


@app.route("/partida/<partida_id>/mao/<piece>")
def selecionar_peca_da_mao(partida_id, piece):
    game = _get_game(partida_id)
    if not game or piece not in HAND_PIECES:
        abort(404)
    if game["ended"] or game["pending_promotion"]:
        return _game_view(game)
    if not game["position"]["hands"]["b"].get(piece, 0):
        return _game_view(game, "Essa peca nao esta na sua mao.")
    game["selected_drop"] = None if game["selected_drop"] == piece else piece
    game["selected_square"] = None
    return _game_view(game)


@app.route("/partida/<partida_id>/promocao/<int:promote>")
def escolher_promocao(partida_id, promote):
    game = _get_game(partida_id)
    if not game or promote not in (0, 1) or not game["pending_promotion"]:
        abort(404)
    pending = game["pending_promotion"]
    move = next(
        (candidate for candidate in legal_moves(game["position"], "b")
         if candidate[0] == pending["source"] and candidate[1] == pending["target"]
         and candidate[2] == bool(promote)),
        None,
    )
    if move is None:
        abort(400)
    game["pending_promotion"] = None
    _record_move(game, move, "b")
    _play_ai_reply(game)
    return _game_view(game, "A IA jogou." if game["last_move"]["side"] == "w" else None)


@app.route("/partida/<partida_id>/desistir")
def desistir(partida_id):
    game = _get_game(partida_id)
    if not game:
        return redirect(url_for("jogar"))
    game["ended"] = True
    game["winner"] = "w"
    game["result"] = "desistencia"
    game["pending_promotion"] = None
    game["selected_square"] = None
    game["selected_drop"] = None
    return redirect(url_for("partida", partida_id=partida_id))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
