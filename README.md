# Procurement SLA Compliance Dashboard

Run locally with Python 3.13 from the project directory.

```sh
python -m pip install -r requirements.txt
python sla_dashboard.py
```

Open http://127.0.0.1:8050. The local Dash server runs with debugging off.
Restart after replacing the data workbook.

## Data and filters

The app reads procurementtracker_tagged_full_indents_data.xlsx at startup.
Each row counts as one indent. Manager, category, closure month and Red only
filters apply together. The tables show ten rows per page. Download CSV
exports every matching row, including the derived closure month.

- Within SLA counts Green and Yellow as compliant and Red as breached for the supplied three-tag dataset.
- SLA usage is stored as a fraction. The chart groups it into ten percentage point intervals labelled by their lower bounds.
- Missing or invalid actual closure dates appear under Missing closure date.
  These rows remain available in the tables, metrics, distributions and CSV.
  Only dated rows contribute to the monthly trend.
- Each monthly point is the mean of available ageing values in days for that
  closure month. To match the supplied summary, zero total ageing without an
  indent approval date counts as unavailable. Other zero values are retained.

## Tests

```sh
python -m unittest -v
```

Tests use the provided workbooks, including procurementtracker_tagged_monthly_dashboard.xlsx
as a reference for the nine unfiltered monthly series. Keep the reference
in sync with the source workbook when refreshing the test data.

## Build a dashboard from another file

Open http://127.0.0.1:8050/upload and select an Excel workbook (.xlsx or .xlsm)
or comma-separated UTF-8 CSV with headers in row one. Choose a worksheet,
grouping column and optional numeric measure. Leave the measure blank for row
counts or select sum or average. Choose a detected date field for a monthly
trend. Use ISO dates (YYYY-MM-DD) for unambiguous CSV imports.

The charts use matching rows across the sheet. The ranking shows the top
12 groups and the preview shows the first 100 matches. Monthly trends
exclude missing dates. The original procurement dashboard is unchanged.

Limits are 25 MB per upload, 200 MB expanded Excel size, 100,000 rows and
3 million cells. This local single-process app keeps up to eight recent
file or sheet entries in memory. Entries expire after 30 minutes without
access and are removed on cache activity or server shutdown. Reloading
clears the page selection. Use only trusted local files.
