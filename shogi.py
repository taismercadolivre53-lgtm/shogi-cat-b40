"""Small server-side Shogi rules engine used by the no-JavaScript game UI."""

from copy import deepcopy
import random
import time


SIDES = ("b", "w")
PROMOTABLE = frozenset(("P", "L", "N", "S", "B", "R"))
HAND_PIECES = ("R", "B", "G", "S", "N", "L", "P")
VALUES = {"P": 100, "L": 300, "N": 320, "S": 450, "G": 550, "B": 750, "R": 850, "K": 0}


def new_position():
    board = [None] * 81
    top = ("wL", "wN", "wS", "wG", "wK", "wG", "wS", "wN", "wL")
    bottom = ("bL", "bN", "bS", "bG", "bK", "bG", "bS", "bN", "bL")
    for x in range(9):
        board[x] = top[x]
        board[18 + x] = "wP"
        board[54 + x] = "bP"
        board[72 + x] = bottom[x]
    board[10] = "wR"
    board[16] = "wB"
    board[64] = "bB"
    board[70] = "bR"
    return {
        "board": board,
        "hands": {side: {piece: 0 for piece in HAND_PIECES} for side in SIDES},
        "turn": "b",
    }


def _side(piece):
    return piece[0]


def _base(piece):
    return piece[-1]


def _promoted(piece):
    return "+" in piece


def _forward(side):
    return -1 if side == "b" else 1


def _zone(side, y):
    return y <= 2 if side == "b" else y >= 6


def _inside(x, y):
    return 0 <= x < 9 and 0 <= y < 9


def _attacks_from(board, source, piece):
    """Yield attacked squares, including the first occupied square on a ray."""
    side = _side(piece)
    base = _base(piece)
    promoted = _promoted(piece)
    x, y = source % 9, source // 9
    forward = _forward(side)

    if promoted and base in ("P", "L", "N", "S"):
        steps = ((0, forward), (-1, forward), (1, forward), (-1, 0),
                 (1, 0), (0, -forward))
        rays = ()
    elif base == "K":
        steps = tuple((dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                      if dx or dy)
        rays = ()
    elif base == "G":
        steps = ((0, forward), (-1, forward), (1, forward), (-1, 0),
                 (1, 0), (0, -forward))
        rays = ()
    elif base == "P":
        steps = ((0, forward),)
        rays = ()
    elif base == "N":
        steps = ((-1, 2 * forward), (1, 2 * forward))
        rays = ()
    elif base == "S":
        steps = ((0, forward), (-1, forward), (1, forward),
                 (-1, -forward), (1, -forward))
        rays = ()
    elif base == "L":
        steps = ()
        rays = ((0, forward),)
    elif base == "B":
        steps = ((-1, 0), (1, 0), (0, -1), (0, 1)) if promoted else ()
        rays = ((-1, -1), (1, -1), (-1, 1), (1, 1))
    elif base == "R":
        steps = ((-1, -1), (1, -1), (-1, 1), (1, 1)) if promoted else ()
        rays = ((-1, 0), (1, 0), (0, -1), (0, 1))
    else:
        return

    for dx, dy in steps:
        nx, ny = x + dx, y + dy
        if _inside(nx, ny):
            yield ny * 9 + nx

    for dx, dy in rays:
        nx, ny = x + dx, y + dy
        while _inside(nx, ny):
            target = ny * 9 + nx
            yield target
            if board[target] is not None:
                break
            nx += dx
            ny += dy


def in_check(position, side):
    board = position["board"]
    king = next((i for i, piece in enumerate(board)
                 if piece == side + "K"), None)
    if king is None:
        return True
    enemy = "w" if side == "b" else "b"
    return any(king in _attacks_from(board, i, piece)
               for i, piece in enumerate(board)
               if piece is not None and _side(piece) == enemy)


def _promotion_options(piece, source_y, target_y):
    base = _base(piece)
    side = _side(piece)
    if _promoted(piece) or base not in PROMOTABLE:
        return (False,)
    mandatory = (base in ("P", "L") and target_y == (0 if side == "b" else 8)
                 or base == "N" and target_y in ((0, 1) if side == "b" else (7, 8)))
    if mandatory:
        return (True,)
    if _zone(side, source_y) or _zone(side, target_y):
        return (False, True)
    return (False,)


def _pseudo_moves(position, side):
    board = position["board"]
    for source, piece in enumerate(board):
        if piece is None or _side(piece) != side:
            continue
        source_y = source // 9
        for target in _attacks_from(board, source, piece):
            occupant = board[target]
            if occupant is not None and (
                _side(occupant) == side or _base(occupant) == "K"
            ):
                continue
            target_y = target // 9
            for promote in _promotion_options(piece, source_y, target_y):
                yield (source, target, promote, None)

    hands = position["hands"][side]
    for piece in HAND_PIECES:
        if not hands.get(piece, 0):
            continue
        for target, occupant in enumerate(board):
            if occupant is not None:
                continue
            x, y = target % 9, target // 9
            forward_distance = y if side == "b" else 8 - y
            if piece in ("P", "L") and forward_distance == 0:
                continue
            if piece == "N" and forward_distance <= 1:
                continue
            if piece == "P" and any(
                current == side + "P" and index % 9 == x
                for index, current in enumerate(board)
            ):
                continue
            yield (None, target, False, piece)


def apply_move(position, move, side=None):
    source, target, promote, drop = move
    side = side or position["turn"]
    result = {
        "board": position["board"][:],
        "hands": deepcopy(position["hands"]),
        "turn": "w" if side == "b" else "b",
    }
    board = result["board"]
    if drop:
        result["hands"][side][drop] -= 1
        board[target] = side + drop
    else:
        piece = board[source]
        captured = board[target]
        if captured is not None:
            result["hands"][side][_base(captured)] += 1
        board[source] = None
        board[target] = side + ("+" if promote or _promoted(piece) else "") + _base(piece)
    return result


def legal_moves(position, side, enforce_pawn_drop_mate=True):
    result = []
    for move in _pseudo_moves(position, side):
        next_position = apply_move(position, move, side)
        if in_check(next_position, side):
            continue
        if enforce_pawn_drop_mate and move[3] == "P":
            enemy = "w" if side == "b" else "b"
            if in_check(next_position, enemy) and not legal_moves(next_position, enemy):
                continue
        result.append(move)
    return result


def _evaluate(position, perspective, profile=None):
    profile = profile or {}
    score = 0
    for index, piece in enumerate(position["board"]):
        if piece is None:
            continue
        value = VALUES[_base(piece)]
        if _promoted(piece):
            value += int((90 if _base(piece) in ("B", "R") else 70)
                         * profile.get("promotion_value", 1.0))
        y = index // 9
        if _base(piece) == "K":
            home_row = 8 if _side(piece) == "b" else 0
            value -= int(abs(y - home_row) * 15 * profile.get("king_safety", 1.0))
        else:
            advancement = 8 - y if _side(piece) == "b" else y
            value += int(advancement * 2 * profile.get("advancement", 1.0))
        score += value if _side(piece) == perspective else -value
    for side in SIDES:
        multiplier = 1 if side == perspective else -1
        score += multiplier * sum(
            VALUES[piece] * count
            for piece, count in position["hands"][side].items()
        )
    return score


def _move_priority(position, move, side, profile):
    source, target, promote, drop = move
    board = position["board"]
    moving = side + drop if drop else board[source]
    captured = board[target]
    score = 0
    if captured:
        score += int(VALUES[_base(captured)] * profile.get("capture_bias", 1.0))
    if promote:
        score += int(100 * profile.get("promotion_bias", 1.0))
    if drop:
        score += int(profile.get("drop_bias", 0))
    if moving:
        base = _base(moving)
        if base == profile.get("preferred_piece"):
            score += int(profile.get("preferred_piece_bonus", 0))
        if base == "P" and source is not None and profile.get("pawn_advance"):
            score += profile["pawn_advance"] * abs(target // 9 - source // 9)
        if base == "K" and profile.get("king_activity"):
            score += profile["king_activity"]
    after = apply_move(position, move, side)
    enemy = "w" if side == "b" else "b"
    if in_check(after, enemy):
        score += int(profile.get("check_bias", 0))
    if profile.get("wander"):
        score += random.randint(0, profile["wander"])
    return score


class _SearchExpired(Exception):
    pass


def choose_ai_move(position, difficulty="normal", profile=None, strategy_index=0):
    """Choose a legal move using bounded alpha-beta search and event preferences."""
    profile = dict(profile or {})
    ai = position["turn"]
    candidates = legal_moves(position, ai)
    if not candidates:
        return None

    if profile.get("mode") == "ritual":
        phase = ("aggressive", "defensive", "promotion")[strategy_index % 3]
        profile.update({
            "aggressive": {"check_bias": 120, "capture_bias": 1.3},
            "defensive": {"king_safety": 1.8, "capture_bias": 0.9},
            "promotion": {"promotion_bias": 180, "promotion_value": 1.8},
        }[phase])

    settings = {
        "very_easy": (1, 0.02, 1, True),
        "easy": (1, 0.06, 4, False),
        "normal": (2, 0.12, 12, False),
        "hard": (3, 0.25, 12, False),
        "very_hard": (3, 0.40, 16, False),
        "expert": (4, 0.65, 18, False),
        "master": (4, 0.85, 22, False),
    }
    max_depth, time_limit, width, random_choice = settings.get(
        difficulty, settings["normal"]
    )
    if profile.get("mode") == "sleepy":
        random_choice = True
    if random_choice:
        return random.choice(candidates)

    deadline = time.monotonic() + time_limit
    root_moves = sorted(
        candidates,
        key=lambda move: _move_priority(position, move, ai, profile),
        reverse=True,
    )[:max(width, min(6, len(candidates)))]
    best_move = root_moves[0]

    def search(current, depth, alpha, beta, ply):
        if time.monotonic() >= deadline:
            raise _SearchExpired()
        side = current["turn"]
        if depth == 0:
            return _evaluate(current, ai, profile)
        moves = legal_moves(current, side)
        if not moves:
            if in_check(current, side):
                return -100000 + ply if side == ai else 100000 - ply
            return 0
        moves.sort(
            key=lambda move: _move_priority(current, move, side, profile),
            reverse=True,
        )
        moves = moves[:width]
        maximizing = side == ai
        value = -10**9 if maximizing else 10**9
        for move in moves:
            child = apply_move(current, move, side)
            child_score = search(child, depth - 1, alpha, beta, ply + 1)
            if maximizing:
                value = max(value, child_score)
                alpha = max(alpha, value)
            else:
                value = min(value, child_score)
                beta = min(beta, value)
            if beta <= alpha:
                break
        return value

    for depth in range(1, max_depth + 1):
        depth_best = best_move
        depth_score = -10**9
        completed = True
        try:
            for move in root_moves:
                child = apply_move(position, move, ai)
                score = search(child, depth - 1, -10**9, 10**9, 1)
                score += _move_priority(position, move, ai, profile)
                if score > depth_score:
                    depth_score = score
                    depth_best = move
        except _SearchExpired:
            completed = False
        if completed:
            best_move = depth_best
        else:
            break

    if profile.get("mode") == "wanderer":
        ranked = []
        for move in root_moves:
            child = apply_move(position, move, ai)
            ranked.append((_evaluate(child, ai, profile), move))
        ranked.sort(key=lambda item: item[0], reverse=True)
        if ranked:
            best_score = ranked[0][0]
            near_best = [move for score, move in ranked if score >= best_score - 120]
            return random.choice(near_best)
    return best_move
