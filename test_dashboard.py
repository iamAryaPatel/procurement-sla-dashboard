import io
import unittest

import pandas as pd

import sla_dashboard as s


class DashboardTests(unittest.TestCase):
    def test_reference(self):
        expected = pd.read_excel(s.BASE / "procurementtracker_tagged_monthly_dashboard.xlsx",
                                 index_col="Month")
        actual = s.monthly(s.df.index)
        pd.testing.assert_frame_equal(actual, expected, check_names=False, check_dtype=False)

    def test_filters_and_export(self):
        red = s.df[s.df[s.TAG] == "Red"].dropna(subset=[s.MANAGER, s.CATEGORY])
        sample = red[red[s.MONTH] != s.UNKNOWN].iloc[0]
        args = ([sample[s.MANAGER]], [sample[s.CATEGORY]], [sample[s.MONTH]], ["RedOnly"])
        expected = red[(red[s.MANAGER] == sample[s.MANAGER]) &
                       (red[s.CATEGORY] == sample[s.CATEGORY]) & (red[s.MONTH] == sample[s.MONTH])]
        exported = pd.read_csv(io.StringIO(s.download(1, *args)["content"]))
        self.assertEqual(list(exported["Indent No"]), list(expected["Indent No"]))
        cards, managers, usage, trend, *pages = s.dashboard(*args)
        self.assertEqual(pages, [0, 0])
        self.assertEqual(list(trend.data[0].x), args[2])
        self.assertEqual(managers.data[0].marker.color, s.COLORS["Red"])
        self.assertEqual(sum(usage.data[0].y), len(expected))

    def test_missing_and_empty(self):
        self.assertFalse(s.df[s.MONTH].eq("NaT").any())
        args = (None, None, [s.UNKNOWN], [])
        self.assertTrue(len(s.select(*args)))
        self.assertFalse(s.dashboard(*args)[3].data)
        self.assertFalse(s.dashboard(None, None, ["1900-01"], [])[1].data)

    def test_pagination(self):
        for page in (s.indent_page, s.delay_page):
            records, count = page(1, None, None, None, [])
            self.assertEqual(len(records), s.PAGE)
            self.assertEqual(records[0]["Indent No"], s.df.iloc[s.PAGE]["Indent No"])
            self.assertEqual(count, (len(s.df)+s.PAGE-1)//s.PAGE)

    def test_layout(self):
        client = s.app.server.test_client()
        for path in ("/", "/_dash-layout", "/_dash-dependencies", "/assets/dashboard.css"):
            with client.get(path) as result:
                self.assertEqual(result.status_code, 200)
