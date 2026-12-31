import builder
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from dash import Dash, Input, Output, State, dash_table, dcc, html

BASE = Path(__file__).resolve().parent
MANAGER, CATEGORY, MONTH = "Procurement Manager", "category", "Order Closure Month"
TAG, SLA, TOTAL = "Overall Tag", "SLA % Used", "Total Ageing"
UNKNOWN = "Missing closure date"
COLORS = {"Green": "#13845c", "Yellow": "#eab308", "Red": "#d73943"}
PAGE = 10
df = pd.read_excel(BASE / "procurementtracker_tagged_full_indents_data.xlsx")
dates = pd.to_datetime(df["Order Closure Actual Date"], errors="coerce")
df[MONTH] = dates.dt.strftime("%Y-%m").fillna(UNKNOWN)
AGE = [c for c in df if c.endswith(" Ageing")]
DELAY = ["Indent No"] + [c for c in df if any(k in c for k in ("Delay", "Raise", "Closure"))]
FILTERS = {"pm_filter": MANAGER, "category_filter": CATEGORY, "month_filter": MONTH}
IDS = [*FILTERS, "red_only_filter"]
inputs = [Input(i, "value") for i in IDS]


def select(managers, categories, months, red):
    mask = pd.Series(True, index=df.index)
    for col, values in zip(FILTERS.values(), (managers, categories, months)):
        if values:
            mask &= df[col].isin(values)
    if red:
        mask &= df[TAG].eq("Red")
    return df.index[mask]


def monthly(rows):
    data = df.loc[rows, [MONTH, *AGE, "Indent Approved Date"]]
    # The source uses zero for unavailable totals as well as same-day closures.
    missing = data[TOTAL].eq(0) & data["Indent Approved Date"].isna()
    data.loc[missing, TOTAL] = float("nan")
    return data[data[MONTH] != UNKNOWN].groupby(MONTH)[AGE].mean()


def table(name, columns):
    return dash_table.DataTable(
        id=name, columns=[{"id": c, "name": c} for c in columns],
        page_action="custom", page_current=0, page_size=PAGE,
        style_table={"overflowX": "auto"},
        style_cell={"fontFamily": "Segoe UI", "padding": "9px", "textAlign": "left",
                    "maxWidth": "320px", "whiteSpace": "normal", "overflowWrap": "anywhere"},
        style_header={"backgroundColor": "#edf3f8", "fontWeight": "bold"},
    )


def chart(title, name, note=None):
    return html.Section([html.H2(title), html.P(note) if note else None,
                         dcc.Graph(id=name, responsive=True, style={"height": "390px"})])


def overview():
    counts = df[TAG].value_counts()
    green, yellow, red = (int(counts.get(tag, 0)) for tag in COLORS)
    total = len(df)
    within = (green + yellow) / total if total else 0
    cases = [
        ("Review SLA breaches", "Select Red only and narrow the list by manager. Export the affected indents for your next follow-up."),
        ("Find slow stages", "Compare average days spent on quotes, technical reviews and approvals. Look for stages where delays repeat across months."),
        ("Prepare a category review", "Choose a category and closure month. Check the SLA distribution, then inspect individual orders in the delay table."),
    ]
    return html.Main([
        html.Div([
            html.Div([
                html.Small("Procurement analytics"),
                html.H1(["See where orders ", html.Em("slow down.")]),
                html.P("Track procurement against service level agreements (SLAs), from the first request for a quote to order closure."),
                dcc.Link("Open dashboard  \u2197", href="/dashboard", className="action"),
                dcc.Link("Upload your data", href="/upload", className="upload-link"),
            ], className="intro"),
            html.Div([
                html.Div([html.B("SLA overview"), html.Span("All indents")], className="summaryHead"),
                html.Div([
                    html.Div(html.Div([html.Strong(f"{within:.1%}" if total else "N/A"), "Within SLA"]),
                             className="ring", style={"--green": f"{green/max(total,1):.5%}", "--within": f"{within:.5%}"}),
                    html.Div([html.Div([html.I(), label, html.B(f"{value:,}")], className="key")
                              for label, value in zip(("Green", "Yellow", "Red"), (green, yellow, red))]),
                ], className="summaryBody"),
                html.Div([f"{total:,} indents", html.Span(f"{df[MANAGER].nunique()} managers")], className="summaryFoot"),
            ], className="summary"),
        ], className="hero"),
        html.Div([html.Small("Use cases"), html.H2("From monthly reviews to daily follow-ups"),
                  html.Div([html.Article([html.B(f"0{i}"), html.H3(title), html.P(copy)])
                            for i, (title, copy) in enumerate(cases, 1)], className="cases")], id="uses"),
        html.Section([
            html.Small("About the project"), html.H2("How to read the dashboard"),
            html.P("This dashboard turns the procurement team's Excel tracker into a shared view of order progress. Each row represents one indent, an internal request to purchase goods or services."),
            html.Details([html.Summary("What counts as within SLA?"),
                          html.P("Green and Yellow indents count as within SLA. Red indicates a breach. The usage chart groups records into ten percentage point intervals.")]),
            html.Details([html.Summary("How are monthly averages calculated?"),
                          html.P("Each stage shows average days by actual closure month. Undated records remain in the totals and exports. Zero total ageing without an approval date is treated as missing.")]),
            html.Details([html.Summary("When does the data refresh?"),
                          html.P("The app reads the Excel tracker at startup. Restart it after updating the workbook. This overview always shows the full dataset.")]),
        ], id="about"),
    ], id="overview")


app = Dash(__name__, suppress_callback_exceptions=True, title="Procurement SLA Dashboard", update_title=None)
workspace = html.Main([
    html.Small("Analytics workspace"),
    html.H1("Procurement SLA Compliance Dashboard"),
    html.Section([
        *[html.Div([html.Label(col.capitalize() if col == CATEGORY else col, htmlFor=i),
                    dcc.Dropdown(sorted(df[col].dropna().unique().tolist()), id=i,
                                 multi=True, placeholder="All")]) for i, col in FILTERS.items()],
        dcc.Checklist(id="red_only_filter", options=[{"label": " Red only", "value": "RedOnly"}], value=[]),
        html.Button("Download CSV", id="download_btn"),
    ], className="filters"),
    dcc.Download(id="download_component"),
    html.Div(id="metrics"),
    html.Div([chart("Indents by procurement manager", "sla_tag_distribution"),
              chart("SLA usage distribution", "sla_percent_used_hist")], className="charts"),
    chart("Average ageing by closure month", "monthly_trend_chart",
          "Records without a closure date are excluded from this chart."),
    html.Section([html.H2("Filtered indents"), table("indent_table", df.columns)]),
    html.Section([html.H2("Delay breakdown"), table("delay_table", DELAY)]),
], id="workspace")

builder.register(app)
app.layout = html.Div([
    dcc.Location(id="route", refresh=False),
    html.Header([dcc.Link([html.I(), "Procurement SLA"], href="/", className="brand"),
                 html.Nav([dcc.Link("Overview", href="/"), dcc.Link("Dashboard", href="/dashboard"),
                           dcc.Link("Upload file", href="/upload")])]),
    overview(), workspace, builder.page(),
], id="shell")

app.clientside_callback(
    """function(path) {
        window.scrollTo(0, 0);
        requestAnimationFrame(() => window.dispatchEvent(new Event('resize')));
        return path === '/upload' ? 'uploading' : path === '/dashboard' ? 'analytics' : 'home';
    }""", Output("shell", "className"), Input("route", "pathname")
)


@app.callback(Output("metrics", "children"), Output("sla_tag_distribution", "figure"),
              Output("sla_percent_used_hist", "figure"), Output("monthly_trend_chart", "figure"),
              Output("indent_table", "page_current"), Output("delay_table", "page_current"), *inputs)
def dashboard(*filters):
    rows = select(*filters)
    data = df.loc[rows, [TAG, MANAGER, SLA, MONTH]]
    total = len(data)
    red = int(data[TAG].eq("Red").sum())
    metrics = {"Indents": f"{total:,}", "Within SLA": f"{1-red/total:.1%}" if total else "N/A",
               "Red breaches": f"{red:,}", UNKNOWN: f"{data[MONTH].eq(UNKNOWN).sum():,}"}
    cards = [html.Article([label, html.Strong(value)]) for label, value in metrics.items()]
    managers, usage, trend = go.Figure(), go.Figure(), go.Figure()
    for tag, color in COLORS.items():
        group = data[data[TAG] == tag]
        if group.empty:
            continue
        counts = group[MANAGER].fillna("Unassigned").value_counts()
        managers.add_bar(x=counts.index.tolist(), y=counts.tolist(), name=tag, marker_color=color)
        bins = (group[SLA].dropna() * 10).round(8).apply(int).value_counts().sort_index()
        usage.add_bar(x=(bins.index * 10).tolist(), y=bins.tolist(), width=9, name=tag,
                      marker_color=color, hovertemplate="%{x}% bin: %{y} indents")
    managers.update_xaxes(tickangle=-50, categoryorder="total descending")
    usage.update_xaxes(ticksuffix="%", title="SLA used (10-point bins, lower bound)")
    averages = monthly(rows)
    if not averages.empty:
        for col in AGE:
            trend.add_scatter(x=averages.index.tolist(), y=averages[col].tolist(),
                              name=col.removesuffix(" Ageing"), mode="lines+markers")
    for fig in (managers, usage, trend):
        fig.update_layout(template="plotly_white", font=dict(family="Segoe UI", color="#47516b"),
                          barmode="stack", margin=dict(l=45,r=15,t=10,b=50),
                          legend=dict(orientation="h", y=1.02, yanchor="bottom"),
                          yaxis_title="Days" if fig is trend else "Indents")
        if not fig.data:
            fig.add_annotation(text="No dated records" if fig is trend else "No matching records",
                               x=.5, y=.5, xref="paper", yref="paper", showarrow=False)
    return cards, managers, usage, trend, 0, 0


def register_table(name, columns):
    @app.callback(Output(name, "data"), Output(name, "page_count"),
                  Input(name, "page_current"), *inputs)
    def page(number, *filters):
        rows = select(*filters)
        start = (number or 0) * PAGE
        return df.loc[rows[start:start + PAGE], columns].to_dict("records"), (len(rows)+PAGE-1)//PAGE
    return page


indent_page = register_table("indent_table", df.columns)
delay_page = register_table("delay_table", DELAY)


@app.callback(Output("download_component", "data"), Input("download_btn", "n_clicks"),
              *[State(i, "value") for i in IDS], prevent_initial_call=True)
def download(clicks, *filters):
    return dcc.send_data_frame(df.loc[select(*filters)].to_csv, "filtered_indents.csv", index=False)


if __name__ == "__main__":
    app.run(debug=False, port=8050)
