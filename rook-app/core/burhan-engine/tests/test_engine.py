"""The engine another app calls: same rules, no window, no files, nothing invented.

These tests are about the contract rather than the mathematics: the mathematics already
has its own tests. What matters here is that the engine answers with the same states the
standalone tool does, that every number it prints carries its arithmetic, that two
platforms are never pooled, and that it refuses bad input with a sentence instead of a
traceback.
"""
import unittest

import burhan_calc as C
import burhan_engine as E
import burhan_judge as J
import burhan_store as ST


def records_for(days=12, platform="tiktok", start=1800, step=90):
    return [{"date": "2026-12-%02d" % (i + 1), "platform": platform,
             "values": {"reach": start + i * step, "likes": 40 + i, "saves": 9 + i}}
            for i in range(days)]


class Contract(unittest.TestCase):
    def test_it_answers_with_the_same_states_the_standalone_tool_does(self):
        records = records_for()
        result = E.judge(records, {"alpha": 0.05, "power": 0.8})
        # the same records through the tool's own path
        store = ST.Store(path="<test>")
        for record in records:
            store.add_row(record["date"], record["platform"], record["values"])
        book = C.Book(mode="text")
        expected = J.judge_metric(store, "reach", book, 0.05, 0.8, "tiktok")
        got = [g for m in result["metrics"] if m["key"] == "reach"
               for g in m["groups"] if g["platform"] == "tiktok"][0]
        self.assertEqual([(j["title"], j["state"]) for j in got["judgments"]],
                         [(title, judgment["state"]) for title, judgment in expected["judgments"]])
        self.assertEqual(got["records"], expected["n"])

    def test_every_number_in_a_sentence_is_a_calc_in_the_answer(self):
        result = E.judge(records_for())
        known = {calc["id"] for calc in result["calcs"]}
        seen = 0
        for metric in result["metrics"]:
            for group in metric["groups"]:
                for judgment in group["judgments"]:
                    for part in judgment["detail_parts"]:
                        if "calc" in part:
                            seen += 1
                            self.assertIn(part["calc"], known,
                                          "a sentence names %s and the answer has no such calc"
                                          % part["calc"])
        self.assertGreater(seen, 20, "no numbers were found in any sentence")
        # and a calc carries what a caller needs to show the arithmetic
        first = result["calcs"][0]
        for field in ("id", "label", "value", "text", "formula", "digits"):
            self.assertIn(field, first)

    def test_two_platforms_are_never_pooled_into_one_series(self):
        records = records_for(12, "tiktok") + records_for(3, "facebook", start=400, step=5)
        result = E.judge(records, metrics=["reach"])
        groups = result["metrics"][0]["groups"]
        self.assertEqual([g["platform"] for g in groups], ["tiktok", "facebook"])
        self.assertEqual([g["records"] for g in groups], [12, 3])
        # the small one says it cannot decide, rather than borrowing the big one's records
        small = [g for g in groups if g["platform"] == "facebook"][0]
        trend = [j for j in small["judgments"] if j["title"] == "Trend"][0]
        self.assertEqual(trend["state"], "impossible")
        self.assertIn("records", trend["headline"])
        self.assertTrue(result["metrics"][0]["comparisons"], "the platforms are not compared")

    def test_thin_data_is_a_judgment_not_an_exception(self):
        result = E.judge(records_for(2), metrics=["reach"])
        states = [j["state"] for g in result["metrics"][0]["groups"] for j in g["judgments"]]
        self.assertIn("impossible", states)
        self.assertIn("measured", states)

    def test_an_empty_list_is_answered_not_raised(self):
        result = E.judge([])
        self.assertTrue(result["empty"])
        self.assertEqual(result["metrics"], [])
        self.assertTrue(result["refusals"])

    def test_it_refuses_a_setting_that_is_not_a_convention(self):
        with self.assertRaises(E.RecordError) as caught:
            E.judge(records_for(3), {"alpha": 0.05, "threshold": 0.9})
        self.assertIn("no other threshold", str(caught.exception))

    def test_it_refuses_a_setting_outside_zero_and_one(self):
        with self.assertRaises(E.RecordError):
            E.judge(records_for(3), {"alpha": 1.5})

    def test_it_refuses_a_record_it_cannot_read(self):
        cases = [
            ([{"platform": "tiktok", "values": {"reach": 1}}], "no date"),
            ([{"date": "2026-12-01", "values": {}}], "no numbers"),
            ([{"date": "2026-12-01", "values": {"reach": "a lot"}}], "not a number"),
            ([{"date": "2026-12-01", "values": {"reach": True}}], "not a number"),
            ([{"date": "2026-12-01"}], "no values"),
            ("not a list", "must be a list"),
        ]
        for records, message in cases:
            with self.assertRaises(E.RecordError) as caught:
                E.judge(records)
            self.assertIn(message, str(caught.exception))

    def test_the_same_input_gives_the_same_answer(self):
        records = records_for()
        first = E.judge(records)
        second = E.judge(records)
        self.assertEqual(first, second)

    def test_the_rates_come_with_their_own_refusals(self):
        result = E.judge(records_for())
        labels = [ratio["label"] for ratio in result["ratios"]]
        self.assertIn("Save rate", labels)
        refused = " ".join(result["refusals"])
        self.assertIn("Revenue per booking is not computed", refused)
        self.assertIn("no record carries bookings", refused)

    def test_the_engine_version_is_the_tools_version(self):
        """The engine carries the version so it does not import the command line.

        This is the guard: if the tool moves and the engine's constant is not moved with
        it, this test fails, so Rook cannot be told a version the rules are not.
        """
        try:
            import burhan
        except ImportError:  # the engine ships on its own, without the command line
            self.skipTest("the tool's own module is not in this package")
        self.assertEqual(E.VERSION, burhan.VERSION)

    def test_the_helpers_agree_with_the_answer(self):
        records = records_for(3, "tiktok") + records_for(2, "facebook", start=400, step=5)
        self.assertEqual(E.metrics_in(records), ["reach", "likes", "saves"])
        self.assertEqual(sorted(E.platforms_in(records)), ["facebook", "tiktok"])

    def test_nothing_is_written_and_no_path_is_needed(self):
        result = E.judge(records_for(3))
        self.assertTrue(result["calcs"])
        # the store the engine builds lives in memory: it has no path on disk
        store = E._store_from(records_for(3))
        self.assertEqual(store.path, "<memory>")
        self.assertFalse(__import__("os").path.exists(store.path))


if __name__ == "__main__":
    unittest.main()
