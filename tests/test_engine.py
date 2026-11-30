"""Dialogue tests. Run offline with:  APKI_FORCE_FALLBACK=1 python -m unittest discover tests
With the real E5 model installed, run without the env var."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from embedder import load_embedder
from matcher import Matcher
from engine import Engine, Session

E = Engine(Matcher(load_embedder()[0]))

def say(s, *utts):
    r = None
    for u in utts:
        r = E.handle(s, u, "en")
    return r

class T(unittest.TestCase):
    def test_ambiguous_station_is_not_auto_selected(self):
        s = Session(); r = say(s, "Mujhe Lucknow jana hai.")
        self.assertIsNone(s.slots["destination"]); self.assertEqual(r["reply_key"], "many")

    def test_clarify_then_complete_and_confirm(self):
        s = Session(); r = say(s, "Mujhe Lucknow jana hai.", "charbagh", "Kanpur se", "2 ticket")
        self.assertEqual(r["status"], "confirming"); self.assertEqual(s.slots["destination"], "LKO")
        r = say(s, "Haan, confirm karo.")
        self.assertEqual(r["status"], "confirmed"); self.assertTrue(r["ticket"]["simulated"])

    def test_no_ticket_without_confirmation(self):
        s = Session(); say(s, "Mujhe Lucknow jana hai.", "charbagh", "Kanpur se", "2 ticket")
        self.assertIsNone(s.ticket)

    def test_route_validated_by_rules(self):
        s = Session(); r = say(s, "Mujhe Jaipur jana hai.", "Patna se")  # no JP-PNBE line in sample data
        self.assertEqual(r["reply_key"], "noroute"); self.assertIsNone(s.slots["destination"])

    def test_same_source_destination_rejected(self):
        s = Session(); r = say(s, "Mujhe Kanpur jana hai.", "Kanpur se")
        self.assertIn(r["reply_key"], ("same", "ask_which"))

    def test_cancel_resets(self):
        s = Session(); say(s, "Mujhe Kanpur jana hai."); r = say(s, "Booking cancel karo.")
        self.assertIsNone(s.slots["destination"]); self.assertEqual(r["reply_key"], "cancel")

    def test_original_transcript_preserved(self):
        r = say(Session(), "  Lucknow, ka TICKET chahiye!! ")
        self.assertEqual(r["transcript"], "  Lucknow, ka TICKET chahiye!! ")



class Regression(unittest.TestCase):
    def test_pending_dropped_when_user_names_another_station(self):
        s = Session(); say(s, "Mujhe Lucknow jana hai."); say(s, "no, kanpur")
        self.assertIsNone(s.pending); self.assertEqual(s.slots["destination"], "CNB")

    def test_x_to_y_gets_source_and_destination(self):
        s = Session(); say(s, "i want lucknow to kanpur ticket")
        self.assertEqual(s.slots["destination"], "CNB"); self.assertEqual(s.pending["slot"], "source")

    def test_never_loops_on_same_question(self):
        s = Session(); say(s, "Mujhe Lucknow jana hai.")
        for _ in range(3): r = say(s, "blah blah")
        self.assertIsNone(s.pending); self.assertEqual(r["reply_key"], "ask_dest")



class Kiosk(unittest.TestCase):
    def test_platform_ticket_via_tap_uses_kiosk_station(self):
        s = Session(kiosk="CNB"); E.act(s, "mode", "platform"); r = E.act(s, "pax", 2)
        self.assertEqual(r["status"], "confirming"); self.assertEqual(r["slots"]["source"], "CNB")
        self.assertEqual(E.act(s, "confirm", None)["ticket"]["fare"], 20)

    def test_confirm_tap_requires_summary_first(self):
        s = Session(); E.act(s, "mode", "unreserved")
        self.assertIsNone(E.act(s, "confirm", None)["ticket"])

    def test_routes_come_from_timetable(self):
        P = E.prov
        self.assertTrue(P.route_exists("NDLS", "LKO")); self.assertFalse(P.route_exists("JP", "PNBE"))
        self.assertTrue(P.status("12004")["simulated"])

if __name__ == "__main__":
    unittest.main()
