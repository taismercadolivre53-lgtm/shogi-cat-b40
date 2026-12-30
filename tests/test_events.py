import unittest
from datetime import datetime
from unittest.mock import patch

from events import (
    CALENDAR_EVENTS,
    DIFFICULTIES,
    RANDOM_EVENTS,
    TIME_ZONE,
    active_event,
    easter_sunday,
    mission_complete,
    mission_progress,
    strategy_profile,
)
from app import _new_mission_stats, _position_key, _record_move, app
from shogi import choose_ai_move, legal_moves, new_position


class EventCalendarTests(unittest.TestCase):
    def test_catalog_has_twenty_random_and_five_calendar_events(self):
        self.assertEqual(len(RANDOM_EVENTS), 20)
        self.assertEqual(len(CALENDAR_EVENTS), 5)
        self.assertEqual(len({event["id"] for event in RANDOM_EVENTS}), 20)
        self.assertEqual(len({event["mission"] for event in RANDOM_EVENTS}), 20)

    def test_daily_event_is_stable_in_sao_paulo_and_changes_by_day(self):
        morning = datetime(2026, 1, 3, 8, 0, tzinfo=TIME_ZONE)
        evening = datetime(2026, 1, 3, 23, 59, tzinfo=TIME_ZONE)
        next_day = datetime(2026, 1, 4, 0, 0, tzinfo=TIME_ZONE)
        self.assertEqual(active_event(morning)["id"], active_event(evening)["id"])
        self.assertNotEqual(active_event(morning)["id"], active_event(next_day)["id"])

    def test_new_year_uses_the_short_configured_window(self):
        before = datetime(2025, 12, 31, 23, 44, 59, tzinfo=TIME_ZONE)
        start = datetime(2025, 12, 31, 23, 45, tzinfo=TIME_ZONE)
        before_end = datetime(2026, 1, 1, 0, 29, 59, tzinfo=TIME_ZONE)
        end = datetime(2026, 1, 1, 0, 30, tzinfo=TIME_ZONE)
        self.assertNotEqual(active_event(before)["id"], "ano-novo")
        self.assertEqual(active_event(start)["id"], "ano-novo")
        self.assertEqual(active_event(before_end)["id"], "ano-novo")
        self.assertNotEqual(active_event(end)["id"], "ano-novo")

    def test_movable_calendar_events_use_gregorian_easter(self):
        self.assertEqual(easter_sunday(2024).isoformat(), "2024-03-31")
        self.assertEqual(easter_sunday(2025).isoformat(), "2025-04-20")
        self.assertEqual(
            active_event(datetime(2025, 3, 4, 12, tzinfo=TIME_ZONE))["id"],
            "carnaval",
        )
        self.assertEqual(
            active_event(datetime(2025, 4, 20, 12, tzinfo=TIME_ZONE))["id"],
            "pascoa",
        )

    def test_other_calendar_events_take_precedence(self):
        self.assertEqual(
            active_event(datetime(2026, 10, 31, 12, tzinfo=TIME_ZONE))["id"],
            "halloween",
        )
        self.assertEqual(
            active_event(datetime(2026, 12, 25, 12, tzinfo=TIME_ZONE))["id"],
            "natal",
        )

    def test_all_event_background_paths_serve_real_small_jpegs(self):
        client = app.test_client()
        image_contents = set()
        for event in list(RANDOM_EVENTS) + list(CALENDAR_EVENTS.values()):
            with self.subTest(event=event["id"]):
                response = client.get("/assets/bg/" + event["background"])
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.mimetype, "image/jpeg")
                self.assertTrue(response.data.startswith(b"\xff\xd8"))
                self.assertLess(len(response.data), 150000)
                image_contents.add(response.data)
                response.close()
        self.assertEqual(len(image_contents), 25)


class EventMissionTests(unittest.TestCase):
    def setUp(self):
        self.stats = {
            "player_moves": 0,
            "player_captures": 0,
            "captured_types": [],
            "promotions": 0,
            "promoted_pawns": 0,
            "checks_given": 0,
            "moves_without_ai_check": 0,
            "escaped_check": False,
            "player_drops": 0,
            "protected_majors": True,
            "recapture_after_ai_capture": False,
            "quiet_captures": 0,
            "material_deficit": False,
            "checkmated": False,
            "strategy_changes": 0,
            "check_after_second_change": False,
            "captured_high_value": False,
        }

    def test_missions_require_server_recorded_conditions(self):
        promotion = next(event for event in RANDOM_EVENTS if event["id"] == "espelho-de-jade")
        self.assertFalse(mission_complete(promotion, self.stats))
        self.stats["promotions"] = 1
        self.assertTrue(mission_complete(promotion, self.stats))

        protected = next(event for event in RANDOM_EVENTS if event["id"] == "guardiao-das-pecas")
        self.stats["player_moves"] = 12
        self.assertTrue(mission_complete(protected, self.stats))
        self.stats["protected_majors"] = False
        self.assertFalse(mission_complete(protected, self.stats))

    def test_legal_capture_updates_mission_progress_on_the_server(self):
        event = next(event for event in RANDOM_EVENTS if event["id"] == "danca-dos-cavalos")
        position = {
            "board": [None] * 81,
            "hands": {
                side: {piece: 0 for piece in ("R", "B", "G", "S", "N", "L", "P")}
                for side in ("b", "w")
            },
            "turn": "b",
        }
        position["board"][80] = "bK"
        position["board"][0] = "wK"
        position["board"][40] = "bR"
        position["board"][31] = "wN"
        game = {
            "position": position,
            "event": event,
            "winner": None,
            "result": None,
            "ended": False,
            "last_moves": {"b": None, "w": None},
            "mission_stats": _new_mission_stats(),
            "mission_complete": False,
            "history": [{
                "key": _position_key(position),
                "side": None,
                "gave_check": False,
            }],
        }
        move = (40, 31, False, None)
        self.assertIn(move, legal_moves(position, "b"))
        _record_move(game, move, "b")
        self.assertEqual(game["mission_stats"]["captured_types"], ["N"])
        self.assertTrue(game["mission_complete"])
        self.assertIn("1", mission_progress(event, game["mission_stats"]))

    def test_all_event_mission_conditions_have_success_paths(self):
        stats = dict(self.stats)
        stats.update({
            "player_moves": 25,
            "player_captures": 3,
            "captured_types": ["G", "S", "N", "R"],
            "captured_high_value": True,
            "promotions": 2,
            "promoted_pawns": 1,
            "checks_given": 2,
            "moves_without_ai_check": 10,
            "escaped_check": True,
            "player_drops": 1,
            "protected_majors": True,
            "recapture_after_ai_capture": True,
            "quiet_captures": 2,
            "material_deficit": True,
            "strategy_changes": 2,
            "check_after_second_change": True,
        })
        for event in list(RANDOM_EVENTS) + list(CALENDAR_EVENTS.values()):
            with self.subTest(event=event["id"]):
                mission_stats = dict(stats)
                if event["condition"] == "captures_before_move":
                    mission_stats["player_moves"] = 20
                self.assertTrue(
                    mission_complete(event, mission_stats, winner="b", result="xeque-mate")
                )

    def test_win_missions_require_the_official_match_result(self):
        event = next(event for event in RANDOM_EVENTS if event["id"] == "ultima-chama")
        self.stats["material_deficit"] = True
        self.assertFalse(mission_complete(event, self.stats, winner=None))
        self.assertTrue(mission_complete(event, self.stats, winner="b"))

    def test_every_difficulty_selects_a_legal_ai_move(self):
        position = new_position()
        for difficulty in DIFFICULTIES:
            with self.subTest(difficulty=difficulty["id"]):
                move = choose_ai_move(position, difficulty=difficulty["id"])
                self.assertIn(move, legal_moves(position, "b"))

    def test_event_profiles_change_ai_preferences(self):
        self.assertEqual(strategy_profile(
            next(event for event in RANDOM_EVENTS if event["id"] == "furia-carmesim")
        )["check_bias"], 150)
        self.assertEqual(strategy_profile(
            next(event for event in RANDOM_EVENTS if event["id"] == "senhor-das-gotas")
        )["drop_bias"], 120)
        last_flame = next(event for event in RANDOM_EVENTS if event["id"] == "ultima-chama")
        self.assertEqual(strategy_profile(last_flame, material_advantage=100)["check_bias"], 120)
        self.assertEqual(strategy_profile(last_flame, material_advantage=-100)["king_safety"], 1.7)


if __name__ == "__main__":
    unittest.main()
