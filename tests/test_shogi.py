import unittest
from urllib.parse import urlparse
from unittest.mock import patch

from app import GAMES, app
from events import RANDOM_EVENTS
from shogi import apply_move, legal_moves, new_position


def empty_position():
    return {
        "board": [None] * 81,
        "hands": {
            side: {piece: 0 for piece in ("R", "B", "G", "S", "N", "L", "P")}
            for side in ("b", "w")
        },
        "turn": "b",
    }


class ShogiRulesTests(unittest.TestCase):
    def test_initial_setup_has_thirty_legal_moves(self):
        position = new_position()
        self.assertEqual(len(legal_moves(position, "b")), 30)
        self.assertEqual(position["board"][10], "wR")
        self.assertEqual(position["board"][16], "wB")
        self.assertEqual(position["board"][64], "bB")
        self.assertEqual(position["board"][70], "bR")
        self.assertEqual(sum(piece is not None for piece in position["board"]), 40)
        self.assertEqual(sum(piece is not None and piece.startswith("b")
                             for piece in position["board"]), 20)
        self.assertEqual(sum(piece is not None and piece.startswith("w")
                             for piece in position["board"]), 20)
        for side in ("b", "w"):
            pieces = [piece[1:] for piece in position["board"]
                      if piece is not None and piece[0] == side]
            self.assertEqual(pieces.count("K"), 1)
            self.assertEqual(pieces.count("R"), 1)
            self.assertEqual(pieces.count("B"), 1)
            self.assertEqual(pieces.count("G"), 2)
            self.assertEqual(pieces.count("S"), 2)
            self.assertEqual(pieces.count("N"), 2)
            self.assertEqual(pieces.count("L"), 2)
            self.assertEqual(pieces.count("P"), 9)

    def test_capture_of_promoted_piece_adds_demoted_piece_to_hand(self):
        position = empty_position()
        position["board"][80] = "bK"
        position["board"][0] = "wK"
        position["board"][40] = "bS"
        position["board"][31] = "w+P"
        result = apply_move(position, (40, 31, False, None), "b")
        self.assertEqual(result["hands"]["b"]["P"], 1)
        self.assertEqual(result["board"][31], "bS")

    def test_pawn_drop_disallows_nifu_and_dead_rank(self):
        position = empty_position()
        position["board"][80] = "bK"
        position["board"][0] = "wK"
        position["board"][49] = "bP"
        position["hands"]["b"]["P"] = 1
        drops = [move for move in legal_moves(position, "b") if move[3] == "P"]
        self.assertTrue(drops)
        self.assertFalse(any(move[1] % 9 == 4 for move in drops))
        self.assertFalse(any(move[1] // 9 == 0 for move in drops))

    def test_promotion_is_optional_in_zone_and_mandatory_on_last_rank(self):
        position = empty_position()
        position["board"][80] = "bK"
        position["board"][0] = "wK"
        position["board"][31] = "bP"
        moves = [move for move in legal_moves(position, "b") if move[0] == 31]
        self.assertEqual(
            {(move[1], move[2]) for move in moves if move[1] == 22},
            {(22, False), (22, True)},
        )

        position["board"][31] = None
        position["board"][13] = "bP"
        moves = [move for move in legal_moves(position, "b") if move[0] == 13]
        self.assertEqual([(move[1], move[2]) for move in moves], [(4, True)])

    def test_pinned_piece_cannot_expose_king(self):
        position = empty_position()
        position["board"][76] = "bK"
        position["board"][4] = "wR"
        position["board"][0] = "wK"
        position["board"][49] = "bG"
        moves = legal_moves(position, "b")
        self.assertFalse(any(move[0] == 49 and move[1] in (48, 50) for move in moves))


class GameRouteTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_no_javascript_game_page_and_ai_reply(self):
        response = self.client.get("/nova-partida")
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("Set-Cookie", response.headers)
        game_id = urlparse(response.headers["Location"]).path.split("/")[-1]

        response = self.client.get("/partida/{}".format(game_id))
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Tabuleiro de Shogi", response.data)
        self.assertNotIn(b"<script", response.data.lower())
        self.assertNotIn(b"<form", response.data.lower())
        self.assertNotIn("Set-Cookie", response.headers)

        response = self.client.get("/partida/{}/casa/58".format(game_id))
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"selecionada", response.data)
        response = self.client.get("/partida/{}/casa/49".format(game_id))
        self.assertEqual(response.status_code, 200)
        self.assertIn("A IA jogou".encode("utf-8"), response.data)
        self.assertNotIn("Set-Cookie", response.headers)
        self.assertEqual(GAMES[game_id]["last_move"]["side"], "w")
        for side, color in (("b", "jogador"), ("w", "ia")):
            last_move = GAMES[game_id]["last_moves"][side]
            self.assertIn(("ultima-origem-{}".format(color)).encode(), response.data)
            self.assertIn(("ultima-destino-{}".format(color)).encode(), response.data)
            self.assertIn(("casa/{}".format(last_move["source"])).encode(), response.data)
            self.assertIn(("casa/{}".format(last_move["target"])).encode(), response.data)

    def test_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"status": "ok"})

    def test_backend_pages_render_without_scripts_or_forms(self):
        for path in ("/", "/jogar", "/eventos", "/regras", "/configuracoes"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(b"<script", response.data.lower())
                self.assertNotIn(b"<form", response.data.lower())

    def test_events_page_shows_only_current_event(self):
        event = RANDOM_EVENTS[0]
        with patch("app.active_event", return_value=event):
            response = self.client.get("/eventos")
        self.assertEqual(response.status_code, 200)
        self.assertIn(event["name"].encode(), response.data)
        self.assertIn(event["mission"].encode(), response.data)
        self.assertNotIn(RANDOM_EVENTS[1]["name"].encode(), response.data)
        self.assertNotIn(b"proximo evento", response.data.lower())

    def test_event_is_fixed_when_game_starts_and_difficulty_is_locked(self):
        event = RANDOM_EVENTS[0]
        with patch("app.active_event", return_value=event):
            config = self.client.get("/configuracoes")
            self.assertIn(event["difficulty"].encode(), config.data)
            self.assertNotIn(b"Muito facil", config.data)
            response = self.client.get("/nova-partida?dificuldade=master")
        game_id = urlparse(response.headers["Location"]).path.split("/")[-1]
        self.assertEqual(GAMES[game_id]["event"]["id"], event["id"])
        self.assertEqual(GAMES[game_id]["difficulty"], event["ai_level"])
        with patch("app.active_event", return_value=RANDOM_EVENTS[1]):
            board = self.client.get("/partida/{}".format(game_id))
        self.assertIn(event["name"].encode(), board.data)
        self.assertIn(event["mission"].encode(), board.data)
        self.assertIn(event["background"].encode(), board.data)
        self.assertIn(b"Progresso:", board.data)

    def test_normal_difficulty_can_be_selected_when_there_is_no_event(self):
        with patch("app.active_event", return_value=None):
            settings = self.client.get("/configuracoes?dificuldade=master")
            response = self.client.get("/nova-partida?dificuldade=master")
        self.assertIn(b"SELECIONADA: ", settings.data)
        game_id = urlparse(response.headers["Location"]).path.split("/")[-1]
        self.assertIsNone(GAMES[game_id]["event"])
        self.assertEqual(GAMES[game_id]["difficulty"], "master")

    def test_expired_game_has_clear_message(self):
        response = self.client.get("/nova-partida")
        game_id = urlparse(response.headers["Location"]).path.split("/")[-1]
        GAMES[game_id]["expires_at"] = 0
        response = self.client.get("/partida/{}".format(game_id))
        self.assertEqual(response.status_code, 404)
        self.assertIn(b"expirou ou nao existe", response.data)
        self.assertNotIn("Set-Cookie", response.headers)


if __name__ == "__main__":
    unittest.main()
