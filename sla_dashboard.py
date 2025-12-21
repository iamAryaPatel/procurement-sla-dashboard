import pandas as pd
import plotly.express as px
from dash import Dash, dcc, html, dash_table, Input, Output, ctx
import plotly.graph_objs as go
import io
import os

# ==============================
# FILE LOADING (SAFE)
# ==============================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MAIN_FILE = os.path.join(BASE_DIR, "procurementtracker_tagged_full_indents_data.xlsx")
MONTHLY_FILE = os.path.join(BASE_DIR, "procurementtracker_tagged_monthly_dashboard.xlsx")

df = pd.read_excel(MAIN_FILE)

# Load monthly file (auto-detect sheet)
xls = pd.ExcelFile(MONTHLY_FILE)
df_monthly = pd.read_excel(MONTHLY_FILE, sheet_name=xls.sheet_names[0])

# ==============================
# DATA PREPARATION
# ==============================

if "Order Closure Actual Date" in df.columns:
    df["Order Closure Month"] = pd.to_datetime(
        df["Order Closure Actual Date"], errors="coerce"
    ).dt.to_period("M").astype(str)

delay_cols = [c for c in df.columns if any(k in c for k in ["Delay", "Raise", "Closure"])]
if "Indent No" in df.columns:
    delay_cols = ["Indent No"] + delay_cols

# ==============================
# APP INIT
# ==============================

app = Dash(
    __name__,
    title="Procurement SLA Dashboard",
    external_stylesheets=[
        "https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css"
    ]
)

# ==============================
# LAYOUT
# ==============================

app.layout = html.Div([

    html.H1(
        "Procurement SLA Compliance Dashboard",
        style={"textAlign": "center", "marginBottom": "20px"}
    ),

    # MAIN CONTAINER
    html.Div([

        # ================= LEFT FILTER PANEL =================
        html.Div([

            html.H4("Filters"),

            html.Label("Procurement Manager"),
            dcc.Dropdown(
                options=[{"label": i, "value": i}
                         for i in sorted(df.get("Procurement Manager", []).dropna().unique())],
                id="pm_filter",
                multi=True
            ),

            html.Br(),

            html.Label("Category"),
            dcc.Dropdown(
                options=[{"label": i, "value": i}
                         for i in sorted(df.get("category", []).dropna().unique())],
                id="category_filter",
                multi=True
            ),

            html.Br(),

            html.Label("Order Closure Month"),
            dcc.Dropdown(
                options=[{"label": i, "value": i}
                         for i in sorted(df.get("Order Closure Month", []).dropna().unique())],
                id="month_filter",
                multi=True
            ),

            html.Br(),

            dcc.Checklist(
                options=[{"label": " Show Only Red", "value": "RedOnly"}],
                id="red_only_filter",
                value=[]
            ),

            html.Br(),

            html.Button(
                "Download Filtered Data",
                id="download_btn",
                style={"width": "100%"}
            ),

            dcc.Download(id="download_component")

        ], style={
            "width": "20%",
            "padding": "15px",
            "border": "1px solid #ddd",
            "borderRadius": "8px",
            "backgroundColor": "#f8f9fa",
            "height": "fit-content"
        }),

        # ================= RIGHT DASHBOARD =================
        html.Div([

            dcc.Graph(id="sla_tag_distribution"),
            dcc.Graph(id="sla_percent_used_hist"),
            dcc.Graph(id="monthly_trend_chart"),

            html.H3("Filtered Indent Table"),
            dash_table.DataTable(
                id="indent_table",
                page_size=10,
                style_table={"overflowX": "auto"}
            ),

            html.H3("Delay Breakdown Table"),
            dash_table.DataTable(
                id="delay_table",
                page_size=10,
                style_table={"overflowX": "auto"}
            )

        ], style={
            "width": "78%",
            "paddingLeft": "20px"
        })

    ], style={
        "display": "flex",
        "alignItems": "flex-start"
    })

])


# ==============================
# CALLBACK
# ==============================

@app.callback(
    [
        Output("sla_tag_distribution", "figure"),
        Output("sla_percent_used_hist", "figure"),
        Output("monthly_trend_chart", "figure"),
        Output("indent_table", "data"),
        Output("indent_table", "columns"),
        Output("delay_table", "data"),
        Output("delay_table", "columns"),
        Output("download_component", "data"),
    ],
    [
        Input("pm_filter", "value"),
        Input("category_filter", "value"),
        Input("month_filter", "value"),
        Input("red_only_filter", "value"),
        Input("download_btn", "n_clicks"),
    ]
)
def update_dashboard(pm_vals, cat_vals, month_vals, red_only, n_clicks):

    filtered = df.copy()

    if pm_vals and "Procurement Manager" in filtered.columns:
        filtered = filtered[filtered["Procurement Manager"].isin(pm_vals)]

    if cat_vals and "category" in filtered.columns:
        filtered = filtered[filtered["category"].isin(cat_vals)]

    if month_vals and "Order Closure Month" in filtered.columns:
        filtered = filtered[filtered["Order Closure Month"].isin(month_vals)]

    if red_only and "RedOnly" in red_only and "Overall Tag" in filtered.columns:
        filtered = filtered[filtered["Overall Tag"] == "Red"]

    fig1 = px.histogram(
        filtered,
        x="Procurement Manager",
        color="Overall Tag"
    ) if "Procurement Manager" in filtered.columns else go.Figure()

    fig2 = px.histogram(
        filtered,
        x="SLA % Used",
        color="Overall Tag"
    ) if "SLA % Used" in filtered.columns else go.Figure()

    fig3 = go.Figure()
    if "Month" in df_monthly.columns:
        for c in df_monthly.columns:
            if "Ageing" in c:
                fig3.add_trace(go.Scatter(
                    x=df_monthly["Month"],
                    y=df_monthly[c],
                    mode="lines+markers",
                    name=c
                ))

    indent_data = filtered.to_dict("records")
    indent_cols = [{"name": c, "id": c} for c in filtered.columns]

    delay_data = filtered[delay_cols].to_dict("records") if delay_cols else []
    delay_cols_def = [{"name": c, "id": c} for c in delay_cols]

    download_data = None
    if ctx.triggered_id == "download_btn":
        buffer = io.StringIO()
        filtered.to_csv(buffer, index=False)
        download_data = dict(
            content=buffer.getvalue(),
            filename="filtered_indents.csv"
        )

    return (
        fig1,
        fig2,
        fig3,
        indent_data,
        indent_cols,
        delay_data,
        delay_cols_def,
        download_data
    )

# ==============================
# RUN APP
# ==============================

if __name__ == "__main__":
    app.run(debug=True, port=8050)
