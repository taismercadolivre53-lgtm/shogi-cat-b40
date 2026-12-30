"""Small server-side Shogi rules engine used by the no-JavaScript game UI."""

from copy import deepcopy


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
    board[1] = "wB"
    board[7] = "wR"
    board[64] = "bR"
    board[70] = "bB"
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


def _evaluate(position, perspective):
    score = 0
    for index, piece in enumerate(position["board"]):
        if piece is None:
            continue
        value = VALUES[_base(piece)]
        if _promoted(piece):
            value += 90 if _base(piece) in ("B", "R") else 70
        y = index // 9
        if _base(piece) == "K":
            home_row = 8 if _side(piece) == "b" else 0
            value -= abs(y - home_row) * 15
        else:
            advancement = 8 - y if _side(piece) == "b" else y
            value += advancement * 2
        score += value if _side(piece) == perspective else -value
    for side in SIDES:
        multiplier = 1 if side == perspective else -1
        score += multiplier * sum(
            VALUES[piece] * count
            for piece, count in position["hands"][side].items()
        )
    return score


def choose_ai_move(position):
    """Choose a two-ply material-aware move; ties are stable for repeatability."""
    ai = position["turn"]
    opponent = "w" if ai == "b" else "b"
    candidates = legal_moves(position, ai)
    if not candidates:
        return None

    best_move = candidates[0]
    best_score = -10**9
    for move in candidates:
        after_ai = apply_move(position, move, ai)
        replies = legal_moves(after_ai, opponent)
        if not replies:
            score = 10**6 if in_check(after_ai, opponent) else _evaluate(after_ai, ai)
        else:
            score = min(_evaluate(apply_move(after_ai, reply, opponent), ai)
                        for reply in replies)
        if score > best_score:
            best_score = score
            best_move = move
    return best_move
