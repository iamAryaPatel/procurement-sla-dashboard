import unittest
from io import BytesIO

import pandas as pd
import builder


class BuilderTests(unittest.TestCase):
    def test_csv(self):
        _, frame = builder.read_file(b"Region,Amount,Date\nEast,10,2024-01-01\nWest,20,2024-02-03\nEast,30,2024-02-08", "sample.csv")
        self.assertEqual(builder.fields(frame), ("Region", ["Amount"], ["Date"]))
        for method, expected in [("sum", 40), ("mean", 20)]:
            result = builder.summarize(frame, "Region", "Amount", method, "Date", ["East"])
            bar, trend = result[1].children
            self.assertEqual(list(bar.children[1].figure.data[0].x), [expected])
            self.assertEqual(list(trend.children[1].figure.data[0].y), [10, 30])

    def test_excel(self):
        stream = BytesIO()
        with pd.ExcelWriter(stream, engine="openpyxl") as book:
            pd.DataFrame().to_excel(book, sheet_name="Empty", index=False)
            pd.DataFrame({"Team": ["A", "A", "B"]}).to_excel(book, sheet_name="Teams", index=False)
        names, frame = builder.read_file(stream.getvalue(), "teams.xlsx", "Teams")
        self.assertEqual(names, ["Empty", "Teams"])
        result = builder.summarize(frame, "Team", None, "sum", None, [])
        self.assertEqual(list(result[1].children[0].children[1].figure.data[0].x), [1, 2])

    def test_unsupported(self):
        with self.assertRaises(ValueError):
            builder.read_file(b"test", "sample.txt")
