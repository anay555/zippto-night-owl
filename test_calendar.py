"""Exercise the no-order branch even though all 896 actual store-nights are busy."""

import unittest
from pathlib import Path

import duckdb


class FixedCostTests(unittest.TestCase):
    def test_empty_night(self):
        with duckdb.connect() as db:
            db.execute(Path("sql/clean.sql").read_text())
            sql = "SELECT sum(orders), sum(cm),sum(store_cost) FROM ledger WHERE band='Night'"
            before = db.execute(sql).fetchone()
            db.execute("INSERT INTO nights VALUES ('TEST','Example',DATE '2026-11-22',2300,0)")
            after = db.execute(sql).fetchone()
            self.assertEqual(after[0], before[0])
            self.assertAlmostEqual(after[1] - before[1], -2300, places=3)
            self.assertAlmostEqual(after[2] - before[2], 2300, places=3)
            self.assertEqual(
                db.execute(
                    "SELECT count(*) FROM ledger WHERE city='Example' AND orders=0"
                ).fetchone()[0],
                1,
            )


if __name__ == "__main__":
    unittest.main()
