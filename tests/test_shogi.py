import unittest

from app import app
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
        self.assertEqual(position["board"][1], "wB")
        self.assertEqual(position["board"][7], "wR")
        self.assertEqual(position["board"][64], "bR")
        self.assertEqual(position["board"][70], "bB")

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
        response = self.client.get("/nova-partida", follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Tabuleiro de Shogi", response.data)
        self.assertNotIn(b"<script", response.data.lower())
        with self.client.session_transaction() as game_session:
            game_id = game_session["game"]["id"]
            csrf_token = game_session["csrf_token"]

        response = self.client.post(
            "/partida/{}/jogada".format(game_id),
            data={"csrf_token": csrf_token, "action": "square", "square": "58"},
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.post(
            "/partida/{}/jogada".format(game_id),
            data={"csrf_token": csrf_token, "action": "square", "square": "49"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("A IA jogou".encode("utf-8"), response.data)

    def test_move_requires_csrf_token(self):
        self.client.get("/nova-partida")
        with self.client.session_transaction() as game_session:
            game_id = game_session["game"]["id"]
        response = self.client.post(
            "/partida/{}/jogada".format(game_id),
            data={"action": "square", "square": "58"},
        )
        self.assertEqual(response.status_code, 400)

    def test_health_endpoint(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"status": "ok"})


if __name__ == "__main__":
    unittest.main()
