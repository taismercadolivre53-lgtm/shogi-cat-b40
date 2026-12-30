import os
import secrets
import time

from flask import Flask, abort, redirect, render_template, request, send_from_directory, url_for

from events import (
    DIFFICULTIES,
    active_event,
    mission_complete,
    mission_progress,
    strategy_profile,
)
from shogi import (
    HAND_PIECES,
    VALUES,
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


def _new_mission_stats():
    return {
        "player_moves": 0,
        "ai_moves": 0,
        "player_captures": 0,
        "captured_types": [],
        "captured_high_value": False,
        "promotions": 0,
        "promoted_pawns": 0,
        "checks_given": 0,
        "ai_ever_checked_player": False,
        "moves_without_ai_check": 0,
        "escaped_check": False,
        "player_drops": 0,
        "protected_majors": True,
        "last_ai_captured_player": False,
        "recapture_after_ai_capture": False,
        "quiet_captures": 0,
        "material_deficit": False,
        "checkmated": False,
        "strategy_changes": 0,
        "second_change_player_moves": None,
        "check_after_second_change": False,
    }


def _material_advantage(position):
    scores = {"b": 0, "w": 0}
    for piece in position["board"]:
        if piece:
            scores[_side(piece)] += VALUES[_base(piece)]
    for side in ("b", "w"):
        scores[side] += sum(
            VALUES[piece] * count
            for piece, count in position["hands"][side].items()
        )
    return scores["b"] - scores["w"]


def _refresh_mission(game):
    event = game.get("event")
    if not event:
        return
    game["mission_complete"] = game["mission_complete"] or mission_complete(
        event,
        game["mission_stats"],
        game["winner"],
        game["result"],
    )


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
        page_event=game.get("event"),
        mission_progress=mission_progress(
            game.get("event"),
            game.get("mission_stats", {}),
            game.get("winner"),
            game.get("result"),
        ),
    )


def _finish_if_no_moves(game):
    position = game["position"]
    turn = position["turn"]
    if legal_moves(position, turn):
        return False
    game["ended"] = True
    game["winner"] = "b" if turn == "w" else "w"
    game["result"] = "xeque-mate" if in_check(position, turn) else "sem movimentos legais"
    if game["winner"] == "w" and game["result"] == "xeque-mate":
        game["mission_stats"]["checkmated"] = True
    _refresh_mission(game)
    return True


def _record_move(game, move, side):
    previous = game["position"]
    source, target, promote, drop = move
    captured = previous["board"][target] if source is not None else None
    moving_piece = side + drop if drop else previous["board"][source]
    escaped_check = side == "b" and in_check(previous, "b")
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
    stats = game["mission_stats"]
    if side == "b":
        stats["player_moves"] += 1
        stats["escaped_check"] = stats["escaped_check"] or escaped_check
        if captured:
            captured_base = _base(captured)
            stats["player_captures"] += 1
            stats["captured_types"].append(captured_base)
            stats["captured_high_value"] = (
                stats["captured_high_value"] or captured_base in ("R", "B")
            )
            if stats["last_ai_captured_player"]:
                stats["recapture_after_ai_capture"] = True
            if not gave_check and stats["checks_given"] == 0:
                stats["quiet_captures"] += 1
        stats["last_ai_captured_player"] = False
        if promote:
            stats["promotions"] += 1
            if _base(moving_piece) == "P":
                stats["promoted_pawns"] += 1
        if drop:
            stats["player_drops"] += 1
        if gave_check:
            stats["checks_given"] += 1
            second_change_at = stats["second_change_player_moves"]
            if second_change_at is not None and stats["player_moves"] > second_change_at:
                stats["check_after_second_change"] = True
        stats["material_deficit"] = (
            stats["material_deficit"] or _material_advantage(next_position) < 0
        )
        game["last_player_piece"] = _base(moving_piece)
    else:
        stats["ai_moves"] += 1
        if captured:
            stats["last_ai_captured_player"] = True
            if stats["player_moves"] <= 12 and _base(captured) in ("R", "B"):
                stats["protected_majors"] = False
        else:
            stats["last_ai_captured_player"] = False
        if gave_check:
            stats["ai_ever_checked_player"] = True
        elif not stats["ai_ever_checked_player"]:
            stats["moves_without_ai_check"] = max(
                stats["moves_without_ai_check"], stats["player_moves"]
            )
        changes = stats["ai_moves"] // 7
        if changes > stats["strategy_changes"]:
            stats["strategy_changes"] = changes
            if changes == 2:
                stats["second_change_player_moves"] = stats["player_moves"]
    game["history"].append({
        "key": _position_key(next_position),
        "side": side,
        "gave_check": gave_check,
    })
    _refresh_mission(game)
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
        _refresh_mission(game)
        return
    _finish_if_no_moves(game)


def _play_ai_reply(game):
    if game["ended"]:
        return
    event = game.get("event")
    advantage = _material_advantage(game["position"])
    profile = strategy_profile(
        event,
        game["mission_stats"]["ai_moves"],
        advantage,
        game.get("last_player_piece"),
    )
    difficulty = event["ai_level"] if event else game["difficulty"]
    move = choose_ai_move(
        game["position"],
        difficulty=difficulty,
        profile=profile,
        strategy_index=game["mission_stats"]["ai_moves"] // 7,
    )
    if move is None:
        _finish_if_no_moves(game)
        return
    _record_move(game, move, "w")


@app.route("/assets/<path:filename>")
def asset_file(filename):
    return send_from_directory(os.path.join(app.root_path, "assets"), filename)


@app.context_processor
def inject_globals():
    event = active_event()
    return {
        "backend_url": app.config["BACKEND_URL"],
        "current_event": event or {"theme": "base", "background": "base-shogi.jpg"},
    }


@app.route("/")
def menu():
    return render_template("menu.html")


@app.route("/health")
def health():
    return {"status": "ok"}


@app.route("/jogar")
def jogar():
    return render_template(
        "jogar.html", game=None, message=None, page_event=active_event()
    )


@app.route("/eventos")
def eventos():
    event = active_event()
    return render_template("eventos.html", page_event=event, active_event=event)


@app.route("/regras")
def regras():
    return render_template("regras.html")


@app.route("/configuracoes")
def configuracoes():
    event = active_event()
    requested = request.args.get("dificuldade", "normal")
    difficulty_ids = {item["id"] for item in DIFFICULTIES}
    selected = event["ai_level"] if event else (
        requested if requested in difficulty_ids else "normal"
    )
    return render_template(
        "configuracoes.html",
        page_event=event,
        active_event=event,
        difficulties=DIFFICULTIES,
        selected_difficulty=selected,
        difficulty_locked=event is not None,
    )


@app.route("/nova-partida")
@app.route("/novapartida")
def nova_partida():
    for game_id in [key for key, game in GAMES.items()
                    if game["expires_at"] <= time.time()]:
        del GAMES[game_id]
    game_id = secrets.token_urlsafe(12)
    position = new_position()
    event = active_event()
    requested_difficulty = request.args.get("dificuldade", "normal")
    valid_difficulties = {item["id"] for item in DIFFICULTIES}
    difficulty = event["ai_level"] if event else (
        requested_difficulty if requested_difficulty in valid_difficulties else "normal"
    )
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
        "event": event,
        "difficulty": difficulty,
        "mission_stats": _new_mission_stats(),
        "mission_complete": False,
        "last_player_piece": None,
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
