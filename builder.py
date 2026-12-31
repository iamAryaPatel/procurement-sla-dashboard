"""Local, temporary dashboards for tabular uploads."""
import base64
from io import BytesIO
from pathlib import Path
from secrets import token_urlsafe
from threading import Lock
from time import monotonic
from zipfile import ZipFile

import pandas as pd
import plotly.graph_objects as go
from dash import Input, Output, State, dcc, html, dash_table

_cache = {}
_lock = Lock()
LIMIT = 25 * 1024**2


def store(value):
    with _lock:
        now = monotonic()
        for key, (created, _) in list(_cache.items()):
            if now - created > 1800:
                del _cache[key]
        while len(_cache) >= 8:
            del _cache[next(iter(_cache))]
        key = token_urlsafe(32)
        _cache[key] = (now, value)
        return key


def fetch(key):
    with _lock:
        created, value = _cache.get(key, (0, None))
        if monotonic() - created > 1800:
            _cache.pop(key, None)
            return None
        if value is not None:
            _cache[key] = (monotonic(), _cache.pop(key)[1])
        return value


def read_file(raw, filename, sheet=0):
    ext = Path(filename).suffix.lower()
    if len(raw) > LIMIT:
        raise ValueError("Choose a file under 25 MB.")
    if ext == ".csv":
        names = ["CSV"]
        data = pd.read_csv(BytesIO(raw), encoding="utf-8-sig", nrows=100001)
    elif ext in (".xlsx", ".xlsm"):
        with ZipFile(BytesIO(raw)) as archive:
            if sum(i.file_size for i in archive.infolist()) > 200 * 1024**2:
                raise ValueError("This workbook expands beyond 200 MB. Export a smaller sheet.")
        with pd.ExcelFile(BytesIO(raw), engine="openpyxl") as book:
            names = book.sheet_names
            data = book.parse(sheet, nrows=100001)
    else:
        raise ValueError("Choose an .xlsx, .xlsm or UTF-8 .csv file.")
    data = data.dropna(how="all").dropna(axis=1, how="all")
    if len(data) > 100000 or data.size > 3000000:
        raise ValueError("Choose a sheet with at most 100,000 rows and 3 million cells.")
    data.columns = data.columns.map(str)
    if not data.columns.is_unique:
        raise ValueError("Use distinct column names in the first row.")
    return names, data


def fields(data):
    numbers, dates, groups = [], [], []
    for col, values in data.items():
        if pd.api.types.is_numeric_dtype(values) and not pd.api.types.is_bool_dtype(values):
            numbers.append(col)
        elif pd.api.types.is_datetime64_any_dtype(values):
            dates.append(col)
        else:
            sample = values.dropna().head(40).astype(str)
            if sample.str.match(r"^\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}").mean() > .8:
                parsed = pd.to_datetime(values, errors="coerce", format="mixed", utc=True)
                if parsed.notna().sum() >= .8 * values.count():
                    data[col] = parsed.dt.tz_localize(None)
                    dates.append(col)
                    continue
            groups.append(col)
    preferred = ["Overall Tag", "Category", "category", "Region", "Status"]
    group = next((c for c in preferred if c in groups), None)
    if group is None:
        group = next((c for c in groups if 1 < data[c].nunique() <= 100),
                     (groups or dates or numbers)[0])
    return group, numbers, dates


def control(label, name, options, value=None, **kwargs):
    return html.Div([html.Label(label, htmlFor=name),
                     dcc.Dropdown(options, value, id=name, **kwargs)])


def page():
    return html.Main([
        html.Small("Dashboard builder"), html.H1("Explore your own data"),
        dcc.Upload(html.Div([html.B("Choose a file or drop it here"),
                             html.P("Excel (.xlsx, .xlsm) or UTF-8 CSV · 25 MB max · First row contains headers")]),
                   id="upload", className="drop"),
        html.P("Files are processed in temporary server memory. Reload the page to start over."),
        dcc.Loading(html.Div(id="file-panel"), color="#6344cd"),
    ], id="builder")


def controls(data, key):
    group, numbers, dates = fields(data)
    date = next((c for c in ("Order Closure Actual Date", "Date") if c in dates),
                dates[0] if dates else None)
    return [
        dcc.Store(id="data-key", data=key),
        html.Section([
            control("Group by", "group", list(data.columns), group, clearable=False),
            control("Measure", "measure", numbers, placeholder="Count rows"),
            control("Calculation", "calc", [{"label": "Sum", "value": "sum"},
                    {"label": "Average", "value": "mean"}], "sum", clearable=False),
            control("Monthly trend", "date", dates, date, placeholder="No date selected"),
        ], className="builder-controls"),
        control("Include groups", "include", [], multi=True, placeholder="All groups"),
        dcc.Loading(html.Div(id="analysis"), color="#6344cd"),
    ]


def summarize(data, group, measure, calc, date, include):
    labels = data[group].astype("string").fillna("(Missing)")
    if include:
        data = data[labels.isin(include)]
        labels = labels.loc[data.index]
    if data.empty:
        return html.P("No rows match this selection.")
    title = "Row count" if not measure else f"{'Average' if calc == 'mean' else 'Sum'} of {measure}"

    def aggregate(keys):
        grouped = data.groupby(keys)
        if not measure:
            return grouped.size()
        return grouped[measure].mean() if calc == "mean" else grouped[measure].sum(min_count=1)

    value = len(data) if not measure else (data[measure].mean() if calc == "mean"
                                           else data[measure].sum(min_count=1))
    stats = [("Rows", f"{len(data):,}"), ("Groups", f"{labels.nunique():,}"),
             (title if measure else "Columns", ("No values" if pd.isna(value) else f"{value:,.2f}")
              if measure else str(len(data.columns)))]
    top = aggregate(labels).nlargest(12).sort_values()
    bar = go.Figure(go.Bar(x=top.tolist(), y=top.index.tolist(), orientation="h", marker_color="#7253d3"))
    bar.update_yaxes(type="category", automargin=True)
    plots = [(f"{title} by {group} · Top 12", bar)]
    if date:
        trend = aggregate(data[date].dt.strftime("%Y-%m"))
        if len(trend):
            plots.append((f"{title} by month · {date}", go.Figure(go.Scatter(
                x=trend.index.tolist(), y=trend.tolist(), mode="lines+markers", line_color="#168364"))))
    elif measure:
        plots.append((f"Distribution of {measure}", go.Figure(go.Histogram(
            x=data[measure].dropna().tolist(), marker_color="#168364"))))
    for _, fig in plots:
        if fig.data[0].type == "scatter":
            fig.update_xaxes(type="category")
        fig.update_layout(template="plotly_white", margin=dict(l=35, r=20, t=10, b=45), height=400)
    return [
        html.Div([html.Article([label, html.Strong(val)]) for label, val in stats], className="cases"),
        html.Div([html.Section([html.H2(name), dcc.Graph(figure=fig, responsive=True,
                   style={"height": "400px"})]) for name, fig in plots],
                 className="charts" if len(plots) > 1 else ""),
        html.Section([html.H2("Preview · First 100 matching rows"),
            dash_table.DataTable(data=data.head(100).to_dict("records"),
                columns=[{"name": c, "id": c} for c in data], page_size=10,
                style_table={"overflowX": "auto"}, style_cell={"padding": "10px", "fontFamily": "Segoe UI"})])
    ]


def register(app):
    app.server.config["MAX_CONTENT_LENGTH"] = 36 * 1024**2

    @app.callback(Output("file-panel", "children"), Input("upload", "contents"),
                  State("upload", "filename"), prevent_initial_call=True)
    def upload(contents, filename):
        if not contents:
            return []
        try:
            raw = base64.b64decode(contents.split(",", 1)[1], validate=True)
            names, data = read_file(raw, filename)
        except Exception as exc:
            message = str(exc) if type(exc) is ValueError and len(str(exc)) < 120 else "Check the file format, encoding and workbook password."
            return html.P("Could not open this file. " + message, role="alert")
        key = store((raw, filename, names, data))
        return [dcc.Store(id="file-key", data=key), html.H3(filename),
                control("Worksheet", "sheet", names, names[0], clearable=False),
                dcc.Loading(html.Div(id="sheet-panel"), color="#6344cd")]

    @app.callback(Output("sheet-panel", "children"), Input("sheet", "value"), Input("file-key", "data"))
    def switch(sheet, key):
        source = fetch(key)
        if not source:
            return "Upload expired. Choose your file again."
        raw, filename, names, first = source
        try:
            data = first.copy(deep=False) if sheet == names[0] else read_file(raw, filename, sheet)[1]
            if data.empty:
                return "No data rows found. Choose another sheet or file."
            return controls(data, store(data))
        except Exception:
            return "Could not read this sheet. Check its headers and size."

    @app.callback(Output("include", "options"), Output("include", "value"),
                  Input("group", "value"), Input("data-key", "data"))
    def options(group, key):
        data = fetch(key)
        if data is None or group not in data:
            return [], []
        return sorted(data[group].astype("string").fillna("(Missing)").unique().tolist()), []

    @app.callback(Output("analysis", "children"), Input("data-key", "data"), Input("group", "value"),
                  Input("measure", "value"), Input("calc", "value"), Input("date", "value"),
                  Input("include", "value"))
    def analyze(key, *args):
        data = fetch(key)
        if data is None:
            return "Upload expired. Choose your file again."
        return summarize(data, *args)
