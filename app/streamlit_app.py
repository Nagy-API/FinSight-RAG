from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from finsight.config import Settings  # noqa: E402
from finsight.corpus import load_corpus  # noqa: E402
from finsight.embeddings import sentence_transformers_available  # noqa: E402
from finsight.formatting import escape_dollars  # noqa: E402
from finsight.ingestion import ingest_pdf  # noqa: E402
from finsight.pipeline import FinSightRAG  # noqa: E402


st.set_page_config(
    page_title="FinSight · Financial Intelligence",
    page_icon="◒",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def load_css() -> None:
    css_path = Path(__file__).with_name("styles.css")
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def load_rag() -> FinSightRAG:
    return FinSightRAG(Settings.from_env())


@st.cache_data(show_spinner=False)
def load_corpus_stats() -> tuple[int, int, int]:
    current_settings = Settings.from_env()
    chunks = load_corpus(current_settings.processed_dir)
    return (
        len({chunk.ticker for chunk in chunks}),
        len({chunk.parent_id for chunk in chunks}),
        len(chunks),
    )


load_css()
settings = Settings.from_env()

brand_col, actions_col = st.columns([7, 3], vertical_alignment="center")
with brand_col:
    st.markdown(
        """
        <div class="top-brand">
          <div class="brand-symbol">◒</div>
          <div>
            <div class="brand-name">FinSight</div>
            <div class="brand-subtitle">Evidence-first financial intelligence</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with actions_col:
    clear_col, settings_col = st.columns(2)
    if clear_col.button("New analysis", use_container_width=True):
        st.session_state.messages = []

    with settings_col.popover("Settings", use_container_width=True):
        st.markdown("##### Retrieval")
        retrieval_mode = st.selectbox(
            "Search strategy",
            options=["hybrid", "dense", "sparse"],
            format_func={
                "hybrid": "Hybrid — recommended",
                "dense": "Semantic only",
                "sparse": "Keywords only",
            }.get,
        )
        top_k = st.slider("Evidence count", 3, 8, 5)
        rerank = st.toggle(
            "Advanced re-ranking",
            value=False,
            disabled=retrieval_mode != "hybrid" or not sentence_transformers_available(),
            help="Potentially more accurate, but slower on the first request.",
        )

        if not settings.read_only:
            st.markdown("---")
            st.markdown("##### Add a quarterly report")
            uploaded = st.file_uploader("PDF report", type=["pdf"])
            company = st.text_input("Company", placeholder="Apple Inc.")
            ticker = st.text_input("Ticker", placeholder="AAPL", max_chars=10)
            input_col_1, input_col_2 = st.columns(2)
            fiscal_year = input_col_1.number_input("Fiscal year", 2000, 2100, 2025)
            fiscal_quarter = input_col_2.selectbox("Quarter", ["Q1", "Q2", "Q3", "Q4"])
            period_end = st.text_input("Period end", placeholder="2024-12-28")
            if st.button("Process report", type="primary", use_container_width=True):
                if uploaded is None or not company.strip() or not ticker.strip():
                    st.error("Choose a PDF and enter the company and ticker.")
                else:
                    settings.raw_reports_dir.mkdir(parents=True, exist_ok=True)
                    destination = settings.raw_reports_dir / Path(uploaded.name).name
                    destination.write_bytes(uploaded.getbuffer())
                    with st.spinner("Extracting the report…"):
                        ingest_pdf(
                            destination,
                            settings.processed_dir,
                            company=company,
                            ticker=ticker,
                            fiscal_year=int(fiscal_year),
                            fiscal_quarter=fiscal_quarter,
                            period_end_date=period_end,
                        )
                    load_rag.clear()
                    load_corpus_stats.clear()
                    st.success("Report added to the corpus.")

key_ready = bool(settings.groq_api_key)
status_class = "online" if key_ready else "offline"
status_text = "Ready to analyze" if key_ready else "Groq key required"

st.markdown(
    f"""
    <section class="hero-card">
      <div class="hero-glow" aria-hidden="true"></div>
      <div class="hero-copy">
        <div class="status-pill {status_class}"><span></span>{status_text}</div>
        <div class="eyebrow">QUARTERLY REPORT ANALYST</div>
        <h1>Read the filing.<br><em>Understand the business.</em></h1>
        <p>Ask a financial question and get a concise answer grounded in the report, with the exact source page attached.</p>
      </div>
      <div class="signal-card" aria-hidden="true">
        <div class="signal-top"><span>AAPL</span><span>Q1 FY2025</span></div>
        <div class="signal-label">Net sales</div>
        <div class="signal-number">$124.3B</div>
        <div class="signal-change">↗ 3.95% year over year</div>
        <div class="signal-chart"><i></i><i></i><i></i><i></i><i></i><i></i></div>
      </div>
    </section>
    """,
    unsafe_allow_html=True,
)

try:
    stat_values = load_corpus_stats()
    startup_error = None
except Exception as exc:
    stat_values = (0, 0, 0)
    startup_error = str(exc)

stat_cols = st.columns(3)
for index, (column, value, label) in enumerate(
    zip(stat_cols, stat_values, ("Indexed companies", "Source pages", "Search chunks")),
    start=1,
):
    column.markdown(
        f'<div class="metric-card metric-{index}"><div class="metric-value">{value}</div>'
        f'<div class="metric-label">{label}</div></div>',
        unsafe_allow_html=True,
    )

if startup_error:
    st.error(startup_error)

st.markdown(
    """
    <div class="section-heading">
      <div><h2>Start with a clear question</h2><p>Choose a prompt or type your own below.</p></div>
      <div class="section-rule"></div>
    </div>
    """,
    unsafe_allow_html=True,
)

examples = [
    "What were Apple's total net sales in Q1 FY2025?",
    "How did Meta's net income change year over year?",
    "ما هو التدفق النقدي التشغيلي لأمازون في آخر 12 شهر؟",
]
example_cols = st.columns(3)
for index, (column, example) in enumerate(zip(example_cols, examples)):
    if column.button(example, key=f"example_{index}", use_container_width=True):
        st.session_state.pending_question = example

if "messages" not in st.session_state:
    st.session_state.messages = []

chat_panel = st.container(height=470, border=False)
empty_placeholder = None
with chat_panel:
    if not st.session_state.messages:
        empty_placeholder = st.empty()
        empty_placeholder.markdown(
            """
            <div class="empty-state">
              <div class="empty-icon">↗</div>
              <h3>Your analysis will appear here</h3>
              <p>FinSight will search the filing, answer from the evidence, and attach its source pages.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(escape_dollars(message["content"]))
            if message.get("sources"):
                with st.expander(f"Sources and evidence · {len(message['sources'])}"):
                    for source in message["sources"]:
                        st.markdown(escape_dollars(source))

typed_question = st.chat_input("Ask a question about the financial report…")
question = typed_question or st.session_state.pop("pending_question", None)

if question:
    if empty_placeholder is not None:
        empty_placeholder.empty()
    st.session_state.messages.append({"role": "user", "content": question})
    with chat_panel:
        with st.chat_message("user"):
            st.markdown(escape_dollars(question))
        with st.chat_message("assistant"):
            if not settings.groq_api_key:
                st.error("Set GROQ_API_KEY in .env or in the hosting settings, then restart the app.")
            else:
                with st.spinner("Searching the filing and checking the evidence…"):
                    try:
                        rag = load_rag()
                        result = rag.ask(
                            question,
                            mode=retrieval_mode,
                            top_k=top_k,
                            rerank=rerank and retrieval_mode == "hybrid",
                        )
                    except Exception as exc:
                        st.error(f"The request could not be completed: {exc}")
                    else:
                        st.markdown("#### Answer")
                        st.markdown(escape_dollars(result.answer))
                        source_lines = []
                        with st.expander(
                            f"Sources and evidence · {len(result.sources)}", expanded=False
                        ):
                            for source_index, source in enumerate(result.sources, 1):
                                chunk = source.hit.chunk
                                title = (
                                    f"**[S{source_index}] {chunk.company} · "
                                    f"{chunk.fiscal_quarter} FY{chunk.fiscal_year} · "
                                    f"page {chunk.page_number}**"
                                )
                                excerpt = chunk.text[:650].strip()
                                st.markdown(title)
                                ellipsis = "…" if len(chunk.text) > 650 else ""
                                st.caption(escape_dollars(excerpt + ellipsis))
                                source_lines.append(f"{title}\n\n> {excerpt}")
                        st.caption(
                            f"{result.diagnostics['retrieval_mode'].title()} retrieval · "
                            f"{result.diagnostics['latency_seconds']:.2f}s · {result.model}"
                        )
                        st.session_state.messages.append(
                            {"role": "assistant", "content": result.answer, "sources": source_lines}
                        )

st.markdown(
    '<div class="disclaimer">FinSight summarizes supplied reports and is not investment advice.</div>',
    unsafe_allow_html=True,
)
