"""Local checks that need the prepared extract only. Run python -m unittest test_dashboard."""

import json
import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from metrics import ask, breakdown, summarize
from scenarios import network_interval, scenario


class DashboardChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = pd.read_parquet("output/dashboard.parquet")

    def test_repeat_within_selection(self):
        night = self.data[self.data.band == "Night"]
        m = summarize(night)
        self.assertEqual(m["buyers"], 8968)
        self.assertAlmostEqual(m["repeat"], 100 * 7687 / 8968)
        self.assertAlmostEqual(m["total"], -631513.4296, places=3)
        self.assertAlmostEqual(m["net"], 13561155.98, places=2)
        for dim in ["band", "arm", "city", "week", "hour", "store"]:
            g = breakdown(night, dim)
            self.assertEqual(g.orders.sum(), 29343)
            self.assertAlmostEqual(g.total.sum(), m["total"], places=4)

    def test_quick_view(self):
        views = json.loads(Path("output/quick.json").read_text())
        self.assertEqual(len(views), 3 * 9 * 3)
        for key, places in views.items():
            cities = [k for k in places if k != "All" and "/" not in k]
            self.assertEqual(sum(places[c]["orders"] for c in cities), places["All"]["orders"], key)
            for city in cities:
                stores = [m for k, m in places.items() if k.startswith(city + "/")]
                self.assertEqual(sum(m["orders"] for m in stores), places[city]["orders"], key)
        d = self.data
        subset = d[(d.city == "Bengaluru") & (d.band == "Day") & (d.week == 3) & (d.arm == "control")]
        expected = summarize(subset)
        for metric, value in views["Day/3/control"]["Bengaluru"].items():
            self.assertAlmostEqual(value, expected[metric], places=5)

    def test_ask(self):
        answer, table, ctx = ask(self.data, "Which city has the worst night margin?")
        self.assertIn("21.52", answer)
        self.assertEqual(table.iloc[0]["City"], "Hyderabad")
        answer, table, ctx = ask(self.data, "What about day?", ctx)
        self.assertIn("97.17", answer)
        answer, table, _ = ask(self.data, "Weekly AOV in Mumbai")
        self.assertEqual(len(table), 8)
        self.assertIn("Mumbai", answer)
        self.assertIn("14.85", ask(self.data, "Free delivery lift")[0])
        self.assertIn("14,152", ask(self.data, "Forecast demand")[0])
        self.assertIn("16.8904%", ask(self.data, "What share of orders are night orders?")[0])
        self.assertIn("3,702", ask(self.data, "How many duplicate orders?")[0])
        self.assertIn("Choose a launch week", ask(self.data, "orders week 11")[0])
        for question, term in [
            ("Which city has the highest net GMV?", "Bengaluru"),
            ("Which city has the worst night margin?", "Hyderabad"),
            ("Free delivery conversion", "0.35 pp"),
            ("Did free delivery build a habit?", "1.34 percentage points"),
            ("Do night users order more during the day?", "3.439"),
            ("Break-even orders", "47.2"),
            ("Q6", "sum(cm)"),
            ("How many orders at 1 am?", f"{self.data.hour.eq(1).sum():,}"),
        ]:
            with self.subTest(question=question):
                self.assertIn(term, ask(self.data, question)[0])

    def test_policy(self):
        inputs = pd.read_csv("output/pricing.csv")
        current = scenario(inputs, "observed")
        for city, df in self.data[self.data.band == "Night"].groupby("city"):
            self.assertAlmostEqual(current.loc[city, "cm"], df.cm.sum(), places=3)
        self.assertAlmostEqual(scenario(inputs).cm.sum(), -368028.916, places=2)
        trial = scenario(inputs, "control", 2, 90)
        self.assertAlmostEqual(trial.cm.sum(), 87868.421, places=2)
        high = scenario(inputs, "control", 2, 90, 5)
        self.assertEqual([round(x) for x in network_interval(trial)], [33572, 142165])
        self.assertEqual([round(x) for x in network_interval(high)], [-8266, 98178])
        for city in ["Gurugram", "Hyderabad"]:
            self.assertGreater(trial.loc[city, "cm"], 0)
            self.assertLess(trial.loc[city, "cm"] - trial.loc[city, "half_width"], 0)
            self.assertLess(high.loc[city, "cm"], 0)
            self.assertAlmostEqual(
                trial.loc[city, "cm"] - high.loc[city, "cm"], 5 * trial.loc[city, "orders"]
            )
        self.assertAlmostEqual(high.loc["Mumbai", "cm"], trial.loc["Mumbai", "cm"])
        self.assertAlmostEqual(scenario(inputs, "observed", 4, 0, 20).cm.sum(), current.cm.sum())
        for policy in ["observed", "free_delivery", "control"]:
            for count in range(1, 5):
                c = scenario(inputs, policy, count, 0, 20)
                self.assertEqual(c.fixed.sum(), (8 + count * 2) * 56 * 2300)
                self.assertFalse(c.isna().any().any())

    def test_app(self):
        a = AppTest.from_file("app.py", default_timeout=40).run()
        self.assertFalse(a.exception)
        a.selectbox(key="city").select("Mumbai")
        a.selectbox(key="band").select("Day")
        a.selectbox(key="week").select(3)
        a.selectbox(key="group").select("control")
        a.run()
        self.assertFalse(a.exception)
        self.assertEqual(a.dataframe[0].value.Orders.str.replace(",", "").astype(int).sum(), 2784)
        a.selectbox(key="dstore").select("SMUM00")
        a.selectbox(key="drill").select("hour").run()
        self.assertFalse(a.exception)
        self.assertEqual(a.dataframe[0].value.columns[0], "Hour (IST)")
        a.pills[0].set_value("Break-even").run()
        self.assertFalse(a.exception)
        self.assertIn("87,868", a.metric[1].value)
        a.slider(key="rider").set_value(5).run()
        self.assertIn("44,956", a.metric[1].value)
        a.selectbox(key="footprint").select(4).run()
        self.assertIn("368,029", a.metric[1].value)
        for page in ["Experiment", "Outlook", "Answers & SQL", "Ask the data", "Explorer"]:
            a.pills[0].set_value(page).run()
            self.assertFalse(a.exception)


if __name__ == "__main__":
    unittest.main()
