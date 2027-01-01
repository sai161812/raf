"""Small known answers for the experiment, including a real date when available."""
import unittest

from study import HERE, evaluate, interval, load, rank_stocks, study


def day(k=0):
    return {str(i): (100, 100 + i*k) for i in range(10)}


class TestStudy(unittest.TestCase):
    def test_direction_and_ties(self):
        ranked = rank_stocks([day()] * 5 + [day(1)])
        self.assertEqual([x[2] for x in ranked], [1,1,2,2,3,3,4,4,5,5])
        for direction in (1, -1):
            result, _ = evaluate(ranked, day(), day(direction))
            self.assertAlmostEqual(result["ic"], direction)
        tied = [(s, int(s)//2, q) for s, _, q in ranked]
        result, _ = evaluate(tied, day(), {str(i):(100, 100 + i//2) for i in range(10)})
        self.assertAlmostEqual(result["ic"], 1)

    def test_next_open_to_fifth_close_and_year_cut(self):
        dates = [f"2024-03-{i:02}" for i in range(1,12)]
        prices = {d: day() for d in dates}
        prices[dates[5]] = day(1)
        prices[dates[6]] = {s:(200, 500) for s in day()}
        prices[dates[-1]] = {str(i):(120, 200+2*i) for i in range(10)}
        rows, gaps = study(dates, prices)
        self.assertFalse(gaps)
        self.assertEqual(len(rows), 1)
        self.assertAlmostEqual(rows[0]["q5"], .085)
        self.assertEqual(rows[0]["entry"], dates[6])
        self.assertEqual(rows[0]["exit"], dates[10])
        self.assertEqual(study(dates[:-1]+["2025-01-01"], prices), ([], []))

    def test_missing_prices_preserve_original_groups(self):
        history = [day() for _ in range(5)] + [day(1)]
        ranked = rank_stocks(history)
        last = day(1)
        del last["9"]
        result, gaps = evaluate(ranked, day(), last)
        self.assertEqual(gaps, [("9", 5, False, True)])
        self.assertEqual(result["n_ranked"], 10)
        self.assertEqual(result["n_scored"], 9)
        self.assertAlmostEqual(result["q5"], .08)
        del history[2]["5"]
        self.assertNotIn("5", [s for s, _, _ in rank_stocks(history)])

    def test_no_signal(self):
        with self.assertRaises(ValueError):
            evaluate(rank_stocks([day()]*6), day(), day(1))

    def test_constant_interval(self):
        self.assertEqual(interval([1.0]*43), (1, 1))

    @unittest.skipUnless((HERE / "data/panel.csv.gz").exists(), "local sample unavailable")
    def test_infosys_from_source_quotes(self):
        dates, prices = load()
        t = dates.index("2025-01-01")
        ranked = rank_stocks([prices[d] for d in dates[t-5:t+1]])
        self.assertEqual(dates[t-5], "2024-12-24")
        self.assertEqual(dates[t+1], "2025-01-02")
        self.assertEqual(dates[t+5], "2025-01-08")
        self.assertAlmostEqual(dict((s,r) for s,r,_ in ranked)["INFY"], 1882.50/1909.05-1)
        self.assertAlmostEqual(prices[dates[t+5]]["INFY"][1] / prices[dates[t+1]]["INFY"][0]-1,
                               1933.15/1887-1)


if __name__ == "__main__":
    unittest.main()
