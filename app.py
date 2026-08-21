from __future__ import annotations

import io

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from rpc_logic import (
    CATEGORY_COLOR,
    CATEGORY_NUM,
    frequency_level,
    load_dictionary,
    observed_months_for_years,
    process_raw,
    read_rpc_excel,
    risk_category,
    risk_register,
)

st.set_page_config(
    page_title="RPC Non-Clinical Local Risk Dashboard",
    page_icon="📊",
    layout="wide",
)

# -----------------------------------------------------------------------------
# Styling
# -----------------------------------------------------------------------------
st.markdown(
    """
<style>
.block-container { padding-top: 1.1rem; padding-bottom: 3rem; }
[data-testid="stMetric"] {
    background: #f8fafc;
    border: 1px solid #e5e7eb;
    padding: 0.8rem 1rem;
    border-radius: 12px;
}
.small-note { color: #667085; font-size: 0.88rem; }
.section-note {
    background:#F8FAFC; border-left:4px solid #2F5597; padding:.75rem 1rem;
    border-radius:6px; margin-bottom:.8rem;
}
.review-note {
    background:#FFF7ED; border-left:4px solid #EA580C; padding:.75rem 1rem;
    border-radius:6px; margin-bottom:.8rem;
}
</style>
""",
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# Helpers
# -----------------------------------------------------------------------------
def dataframe_download(df: pd.DataFrame, name: str, label: str = "⬇️ Download CSV"):
    st.download_button(
        label,
        data=df.to_csv(index=False).encode("utf-8-sig"),
        file_name=name,
        mime="text/csv",
    )


def risk_style(val):
    return f"background-color: {CATEGORY_COLOR.get(val, '#FFFFFF')}; font-weight: 600;"


def build_matrix(rr: pd.DataFrame):
    z, txt, custom = [], [], []
    for impact in [5, 4, 3, 2, 1]:
        zrow, trow, crow = [], [], []
        for freq in [1, 2, 3, 4, 5]:
            _, cat = risk_category(impact, freq)
            zrow.append(CATEGORY_NUM[cat])
            cell = rr[(rr["Max Impact"] == impact) & (rr["Frequency Level"] == freq)] if not rr.empty else pd.DataFrame()
            if cell.empty:
                trow.append("")
                crow.append("")
            else:
                labels = [f"{r['Local Risk Code']} ({int(r['Events'])})" for _, r in cell.head(6).iterrows()]
                if len(cell) > 6:
                    labels.append(f"+{len(cell)-6} more")
                trow.append("<br>".join(labels))
                crow.append(
                    "<br>".join(
                        f"{r['Local Risk Code']}: {r['Local Risk Group']} — {int(r['Events'])} events"
                        for _, r in cell.iterrows()
                    )
                )
        z.append(zrow)
        txt.append(trow)
        custom.append(crow)

    colorscale = [
        [0.00, CATEGORY_COLOR["Undefined"]], [0.00, CATEGORY_COLOR["Undefined"]],
        [0.01, CATEGORY_COLOR["Low"]],       [0.25, CATEGORY_COLOR["Low"]],
        [0.26, CATEGORY_COLOR["Medium"]],    [0.50, CATEGORY_COLOR["Medium"]],
        [0.51, CATEGORY_COLOR["High"]],      [0.75, CATEGORY_COLOR["High"]],
        [0.76, CATEGORY_COLOR["Critical"]],  [1.00, CATEGORY_COLOR["Critical"]],
    ]

    fig = go.Figure(
        go.Heatmap(
            z=z,
            x=[1, 2, 3, 4, 5],
            y=[5, 4, 3, 2, 1],
            text=txt,
            texttemplate="%{text}",
            customdata=custom,
            hovertemplate="Impact %{y}<br>Frequency %{x}<br>%{customdata}<extra></extra>",
            zmin=0,
            zmax=4,
            colorscale=colorscale,
            showscale=False,
            xgap=2,
            ygap=2,
        )
    )
    fig.update_traces(textfont_size=12)
    fig.update_layout(
        height=575,
        margin=dict(l=30, r=20, t=40, b=30),
        xaxis_title="Frequency Level",
        yaxis_title="Impact Level",
        xaxis=dict(
            tickmode="array",
            tickvals=[1, 2, 3, 4, 5],
            ticktext=["1<br><2/mo", "2<br>2–<4/mo", "3<br>4–<7/mo", "4<br>7–28/mo", "5<br>>28/mo"],
            side="top",
        ),
        yaxis=dict(dtick=1),
    )
    return fig


@st.cache_data(show_spinner=False)
def read_uploaded_xlsx(file_bytes: bytes, file_name: str) -> tuple[pd.DataFrame, str, int]:
    """Read an RPC Excel export without persisting it to the repository/server filesystem."""
    raw, sheet_name, header_row = read_rpc_excel(io.BytesIO(file_bytes))
    processed = process_raw(raw)
    processed["Source File"] = file_name
    return processed, sheet_name, header_row


# -----------------------------------------------------------------------------
# Data source — upload-only; no hospital incident dataset is bundled in GitHub
# -----------------------------------------------------------------------------
dictionary = load_dictionary()

st.title("📊 RPC Non-Clinical Local Risk Dashboard")
st.caption("HOIARR: Upload RPC .xlsx → Local Risk → Impact × Frequency → Risk Matrix / Risk Register")

st.markdown(
    '<div class="section-note"><b>Data source:</b> this app contains no hospital incident dataset. '
    'Upload the current RPC Excel export each time you want to analyse data. The upload is processed '
    'in the active Streamlit session and this code does not save it into the GitHub repository.</div>',
    unsafe_allow_html=True,
)

up = st.file_uploader(
    "Upload RPC incident export (.xlsx)",
    type=["xlsx"],
    help="Use the RPC export with columns such as วัน-เวลาเกิดเหตุ, ประเด็นปัญหา, รหัสอุบัติการณ์ความเสี่ยง and ระดับความรุนแรง.",
)

if up is None:
    st.info("กรุณาแนบไฟล์ RPC .xlsx เพื่อเริ่มสร้าง Dashboard / Risk Matrix / Risk Register")
    with st.expander("Expected RPC columns"):
        st.write(
            [
                "เลขที่ IR", "วัน-เวลาเกิดเหตุ", "หน่วยงานผู้รายงาน", "ประเด็นปัญหา",
                "บรรยายเหตุการณ์", "การแก้ปัญหาเบื้องต้น", "หน่วยงานที่ได้รับ IR",
                "หน่วยงานที่เกี่ยวข้อง", "ประเภทความเสี่ยง", "รหัสอุบัติการณ์ความเสี่ยง",
                "อุบัติการณ์ความเสี่ยง", "ระดับความรุนแรง",
            ]
        )
    st.stop()

try:
    df_source, detected_sheet, detected_header_row = read_uploaded_xlsx(up.getvalue(), up.name)
except Exception as e:
    st.error(f"Cannot process this RPC Excel file: {e}")
    st.stop()

with st.sidebar:
    st.header("Uploaded file")
    st.success(f"{up.name}")
    st.caption(f"Worksheet: {detected_sheet} • header row: {detected_header_row + 1}")
    st.caption(f"Processed source records: {len(df_source):,}")

# Dashboard is strictly non-clinical; potential clinical records are retained only for review.
df_all = df_source[df_source["HOIARR Scope"] == "Non-clinical – included"].copy()
df_reclass = df_source[df_source["HOIARR Scope"] != "Non-clinical – included"].copy()

# -----------------------------------------------------------------------------
# Filters
# -----------------------------------------------------------------------------
with st.sidebar:
    st.divider()
    st.header("Filters")

    years_avail = sorted(int(y) for y in df_all["Year BE"].dropna().unique())
    if years_avail:
        default_year = int(df_all["Year BE"].value_counts().idxmax())
        years = st.multiselect("Year (B.E.)", years_avail, default=[default_year])
    else:
        years = []

    owners_avail = sorted(x for x in df_all["Risk Owner"].dropna().unique() if str(x).strip())
    owners = st.multiselect("Risk Owner / Domain", owners_avail, default=owners_avail)

    reporters_avail = sorted(x for x in df_all["Reporter Unit"].dropna().unique() if str(x).strip())
    reporters = st.multiselect("Reporter Unit", reporters_avail)

    locations_avail = sorted(x for x in df_all["Event Location"].dropna().unique() if str(x).strip())
    locations = st.multiselect("Unit receiving IR / Event location", locations_avail)

    local_codes_avail = sorted(x for x in df_all["Local Risk Code"].dropna().unique() if str(x).strip())
    local_codes = st.multiselect("Local Risk Code", local_codes_avail)


df = df_all.copy()
if years:
    df = df[df["Year BE"].isin(years)]
if owners:
    df = df[df["Risk Owner"].isin(owners)]
if reporters:
    df = df[df["Reporter Unit"].isin(reporters)]
if locations:
    df = df[df["Event Location"].isin(locations)]
if local_codes:
    df = df[df["Local Risk Code"].isin(local_codes)]

months_obs = observed_months_for_years(df_all, years or years_avail)
rr = risk_register(df, months_obs)

missing_sev_n = int(df_source["Impact Level"].isna().sum())
review_n = int((df_all["Local Risk Code"] == "NC-99").sum())

# -----------------------------------------------------------------------------
# Tabs
# -----------------------------------------------------------------------------
tab_overview, tab_matrix, tab_register, tab_trend, tab_incidents, tab_quality = st.tabs(
    [
        "🏥 Overview",
        "🟩 Risk Matrix",
        "📋 Risk Register",
        "📈 Occurrence Intelligence",
        "🔎 Incident Explorer",
        "🧭 Mapping Review & Method",
    ]
)

# ============================== OVERVIEW ======================================
with tab_overview:
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Non-clinical incidents", f"{len(df):,}")
    c2.metric("Local risks", f"{df[['Risk Owner','Local Risk Code']].drop_duplicates().shape[0]:,}")
    c3.metric("Impact ≥3", f"{int((df['Impact Level'] >= 3).sum()):,}")
    c4.metric("High/Critical risks", f"{int(rr['Risk Category'].isin(['High','Critical']).sum()) if not rr.empty else 0:,}")
    c5.metric("Observed months", f"{months_obs}")

    st.markdown(
        '<div class="section-note"><b>HOIARR rule:</b> each Local Risk appears once in the matrix using its '
        'maximum Impact and its monthly event rate. Frequency Level 5 means &gt;28 events/month.</div>',
        unsafe_allow_html=True,
    )

    left, right = st.columns(2)
    with left:
        owner_counts = (
            df.groupby("Risk Owner").size().reset_index(name="Incidents").sort_values("Incidents", ascending=False)
        )
        fig = px.bar(owner_counts, x="Risk Owner", y="Incidents", text="Incidents", title="Incidents by Risk Domain")
        fig.update_layout(height=410, showlegend=False, xaxis_title="")
        st.plotly_chart(fig, use_container_width=True)

    with right:
        sev = (
            df["Impact Level"].dropna().astype(int).value_counts().reindex([1, 2, 3, 4, 5], fill_value=0).reset_index()
        )
        sev.columns = ["Impact Level", "Incidents"]
        fig = px.bar(sev, x="Impact Level", y="Incidents", text="Incidents", title="Impact Distribution")
        fig.update_layout(height=410, showlegend=False, xaxis=dict(dtick=1))
        st.plotly_chart(fig, use_container_width=True)

    month_df = df.copy()
    if not month_df.empty:
        month_df["MonthKey"] = month_df["Timestamp"].dt.to_period("M").dt.to_timestamp()
        monthly = month_df.groupby("MonthKey").size().reset_index(name="Incidents")
        fig = px.line(monthly, x="MonthKey", y="Incidents", markers=True, title="Monthly Incident Trend")
        fig.update_layout(height=380)
        st.plotly_chart(fig, use_container_width=True)

    top = (
        df.groupby(["Risk Owner", "Local Risk Code", "Local Risk Group"])
        .size()
        .reset_index(name="Events")
        .sort_values("Events", ascending=False)
        .head(15)
    )
    if not top.empty:
        top["Risk"] = top["Local Risk Code"] + " — " + top["Local Risk Group"]
        fig = px.bar(
            top.sort_values("Events"),
            x="Events",
            y="Risk",
            orientation="h",
            text="Events",
            title="Top 15 Recurrent Local Risks",
        )
        fig.update_layout(height=540, yaxis_title="")
        st.plotly_chart(fig, use_container_width=True)

# ============================== MATRIX ========================================
with tab_matrix:
    st.subheader("5 × 5 HOIARR Risk Matrix — Non-Clinical")
    st.caption(
        "Cell = maximum Impact of the Local Risk × Frequency Level. "
        "The number in parentheses is the number of incidents in the selected period."
    )

    if rr.empty:
        st.info("No risk-register data for the selected filters.")
    else:
        st.plotly_chart(build_matrix(rr), use_container_width=True)

        nonempty_cells = (
            rr.groupby(["Max Impact", "Frequency Level"]).size().reset_index(name="Risks")
            .sort_values(["Max Impact", "Frequency Level"], ascending=[False, True])
        )
        cell_opts = {
            f"Impact {int(r['Max Impact'])} × Frequency {int(r['Frequency Level'])} ({int(r['Risks'])} risks)": (
                int(r["Max Impact"]), int(r["Frequency Level"])
            )
            for _, r in nonempty_cells.iterrows()
        }
        selected_cell = st.selectbox("Drill down into a populated matrix cell", list(cell_opts.keys()))
        imp, freq = cell_opts[selected_cell]
        cell_rr = rr[(rr["Max Impact"] == imp) & (rr["Frequency Level"] == freq)].copy()
        show = cell_rr[
            [
                "Risk Owner", "Local Risk Code", "Local Risk Group", "Events", "Rate/month",
                "Max Impact", "Frequency Level", "Risk Level", "Risk Category",
            ]
        ]
        st.dataframe(show.style.map(risk_style, subset=["Risk Category"]), use_container_width=True, hide_index=True)

        codes = cell_rr["Local Risk Code"].tolist()
        drill = df[df["Local Risk Code"].isin(codes)].copy()
        with st.expander(f"Incident details in this matrix cell ({len(drill):,})"):
            st.dataframe(
                drill[
                    [
                        "Timestamp", "Risk Owner", "Local Risk Code", "Local Risk Group", "Subject",
                        "Impact Level", "Reporter Unit", "Event Location", "Original Code",
                    ]
                ].sort_values("Timestamp", ascending=False),
                use_container_width=True,
                hide_index=True,
            )

# ============================== REGISTER ======================================
with tab_register:
    st.subheader("Risk Register")
    st.caption(
        f"Frequency denominator = {months_obs} observed calendar month(s) in the selected year period. "
        "Frequency is calculated at Local Risk level, not incident-code level."
    )

    if rr.empty:
        st.info("No risk register entries for the selected filters.")
    else:
        rr_display = rr[
            [
                "Risk Owner", "Local Risk Code", "Local Risk Group", "Events", "Months Observed", "Rate/month",
                "Max Impact", "Frequency Level", "Risk Level", "Risk Category",
                "Impact_1", "Impact_2", "Impact_3", "Impact_4", "Impact_5",
            ]
        ].copy()
        st.dataframe(
            rr_display.style.map(risk_style, subset=["Risk Category"]),
            use_container_width=True,
            hide_index=True,
            height=660,
        )
        dataframe_download(rr_display, "rpc_nonclinical_risk_register.csv")

# ============================== OCCURRENCE INTELLIGENCE =======================
with tab_trend:
    st.subheader("Occurrence Intelligence")
    st.caption("Recurrent-risk ranking and year comparison complement the matrix without changing its frequency scale.")

    yc = df_all.groupby(["Year BE", "Risk Owner"]).size().reset_index(name="Incidents")
    if not yc.empty:
        fig = px.bar(yc, x="Year BE", y="Incidents", color="Risk Owner", barmode="group", title="Year-over-Year Incidents by Risk Domain")
        fig.update_layout(height=450, xaxis=dict(dtick=1))
        st.plotly_chart(fig, use_container_width=True)

    risk_year = (
        df_all.groupby(["Year BE", "Risk Owner", "Local Risk Code", "Local Risk Group"])
        .size().reset_index(name="Events")
    )
    years_for_compare = sorted(risk_year["Year BE"].dropna().unique())
    if len(years_for_compare) >= 2:
        y1, y2 = years_for_compare[-2], years_for_compare[-1]
        a = risk_year[risk_year["Year BE"] == y1][["Risk Owner", "Local Risk Code", "Local Risk Group", "Events"]].rename(columns={"Events": f"Events {y1}"})
        b = risk_year[risk_year["Year BE"] == y2][["Risk Owner", "Local Risk Code", "Local Risk Group", "Events"]].rename(columns={"Events": f"Events {y2}"})
        comp = a.merge(b, on=["Risk Owner", "Local Risk Code", "Local Risk Group"], how="outer").fillna(0)
        comp["Change"] = comp[f"Events {y2}"] - comp[f"Events {y1}"]
        comp["Risk"] = comp["Local Risk Code"] + " — " + comp["Local Risk Group"]

        c1, c2 = st.columns(2)
        with c1:
            emerging = comp.sort_values("Change", ascending=False).head(12)
            fig = px.bar(emerging.sort_values("Change"), x="Change", y="Risk", orientation="h", title=f"Largest Changes: {int(y1)} → {int(y2)}")
            fig.update_layout(height=510, yaxis_title="")
            st.plotly_chart(fig, use_container_width=True)
        with c2:
            recurring = risk_year[risk_year["Year BE"] == y2].sort_values("Events", ascending=False).head(12).copy()
            recurring["Risk"] = recurring["Local Risk Code"] + " — " + recurring["Local Risk Group"]
            fig = px.bar(recurring.sort_values("Events"), x="Events", y="Risk", orientation="h", title=f"Most Recurrent Risks in {int(y2)}", text="Events")
            fig.update_layout(height=510, yaxis_title="")
            st.plotly_chart(fig, use_container_width=True)

    if not rr.empty:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### High-severity, low-frequency")
            hs = rr[(rr["Max Impact"] >= 4) & (rr["Frequency Level"] <= 2)].copy()
            if hs.empty:
                st.success("No risks meet Impact ≥4 and Frequency ≤2 under the current filters.")
            else:
                st.dataframe(
                    hs[["Risk Owner", "Local Risk Code", "Local Risk Group", "Events", "Rate/month", "Max Impact", "Frequency Level", "Risk Level", "Risk Category"]]
                    .style.map(risk_style, subset=["Risk Category"]),
                    use_container_width=True,
                    hide_index=True,
                )
        with c2:
            st.markdown("#### High-frequency operational risks")
            hf = rr.sort_values(["Rate/month", "Events"], ascending=False).head(10)
            st.dataframe(
                hf[["Risk Owner", "Local Risk Code", "Local Risk Group", "Events", "Rate/month", "Max Impact", "Risk Level", "Risk Category"]]
                .style.map(risk_style, subset=["Risk Category"]),
                use_container_width=True,
                hide_index=True,
            )

# ============================== INCIDENT EXPLORER =============================
with tab_incidents:
    st.subheader("Incident Explorer — Non-Clinical only")
    query = st.text_input("Search subject/detail", placeholder="เช่น สิทธิ, เอกสาร, ชำระเงิน, ระบบ, เวชภัณฑ์")
    exp = df.copy()
    if query.strip():
        mask = (
            exp["Subject"].str.contains(query, case=False, na=False, regex=False)
            | exp["Incident Detail"].str.contains(query, case=False, na=False, regex=False)
            | exp["Local Risk Group"].str.contains(query, case=False, na=False, regex=False)
        )
        exp = exp[mask]

    st.write(f"**{len(exp):,} incident(s)**")
    cols = [
        "Timestamp", "Year BE", "Risk Owner", "Local Risk Code", "Local Risk Group", "Subject",
        "Incident Detail", "Original Code", "Original Incident", "Original Severity", "Impact Level",
        "Reporter Unit", "Event Location", "Related Unit", "Initial Correction",
    ]
    cols = [c for c in cols if c in exp.columns]
    st.dataframe(exp[cols].sort_values("Timestamp", ascending=False), use_container_width=True, hide_index=True, height=680)
    dataframe_download(exp[cols], "rpc_nonclinical_incident_extract.csv")

# ============================== QUALITY & METHOD ==============================
with tab_quality:
    st.subheader("Mapping Review & Data Quality")
    q1, q2, q3, q4 = st.columns(4)
    q1.metric("Source records", f"{len(df_source):,}")
    q2.metric("Included non-clinical", f"{len(df_all):,}")
    q3.metric("Reclassification review", f"{len(df_reclass):,}")
    q4.metric("Needs Local Risk review", f"{review_n:,}")

    if missing_sev_n:
        st.warning(f"{missing_sev_n:,} record(s) have severity that could not be normalized to Impact 1–5.")

    if not df_reclass.empty:
        st.markdown('<div class="review-note"><b>Reclassification queue:</b> these records are retained for audit but excluded from the non-clinical matrix/register because their source risk type is not Non-Clinical or their code/event description has clear clinical characteristics.</div>', unsafe_allow_html=True)
        reclass_cols = ["Source Row", "Timestamp", "Subject", "Original Code", "Original Incident", "Original Severity", "Review Note"]
        st.dataframe(df_reclass[reclass_cols].sort_values("Timestamp", ascending=False), use_container_width=True, hide_index=True)

    if review_n:
        st.markdown("#### Local Risk mapping queue")
        review_df = df_source[df_source["Local Risk Code"] == "NC-99"]
        st.dataframe(
            review_df[["Source Row", "Timestamp", "Subject", "Original Code", "Original Incident", "Impact Level", "Matched Rule"]],
            use_container_width=True,
            hide_index=True,
        )

    st.markdown("#### Methodology")
    method = pd.DataFrame(
        [
            ["Scope", "Non-clinical incidents only; clear clinical-like records are flagged and excluded from the non-clinical matrix/register."],
            ["Local Risk", f"Rule-based {dictionary.get('version', 'RPC Local Risk Dictionary')} using Subject + original context/code."],
            ["Non-Clinical Impact", "Negligible→1, Minor→2, Moderate→3, Major→4, Extreme→5."],
            ["Frequency 1", "<2 events/month"],
            ["Frequency 2", "2–<4 events/month"],
            ["Frequency 3", "4–<7 events/month"],
            ["Frequency 4", "7–28 events/month"],
            ["Frequency 5", ">28 events/month (approximately daily or more)"],
            ["Risk position", "Maximum Impact of each Local Risk × its Frequency Level."],
            ["Frequency denominator", "Observed calendar months in the selected year period, not only months in which that Local Risk occurred."],
            ["3P / NRLS", "Original incident code is retained for traceability but is not used as the Local Risk itself."],
        ],
        columns=["Component", "Rule"],
    )
    st.dataframe(method, use_container_width=True, hide_index=True)

    with st.expander(f"{dictionary.get('version', 'Local Risk Dictionary')}"):
        ddf = pd.DataFrame(dictionary.get("dictionary", []))
        if not ddf.empty:
            show_cols = ["Risk Owner", "Local Risk Code", "Local Risk Group", "pattern", "original_codes"]
            show_cols = [c for c in show_cols if c in ddf.columns]
            st.dataframe(ddf[show_cols], use_container_width=True, hide_index=True, height=650)

st.divider()
st.caption(
    "RPC Non-Clinical Local Risk Dashboard • HOIARR • Rule-based and auditable Local Risk taxonomy • "
    "Upload-only processing • No hospital incident dataset is bundled in the repository."
)
