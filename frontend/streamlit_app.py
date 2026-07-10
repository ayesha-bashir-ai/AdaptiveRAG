import os
import math
import time
import requests
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

st.set_page_config(
    page_title="Case File · Self-Correcting RAG",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ──────────────────────────────────────────────────────────────────────────
# STYLE SYSTEM
# Palette:
#   ink       #12141C  (background)
#   panel     #1B1F30  (card surface)
#   paper     #E9E7DD  (body text, "case file paper")
#   amber     #F2B705  (PDF confidence / primary accent)
#   teal      #2DD4BF  (web fallback accent)
#   rose      #E4572E  (low confidence / warning)
# Type:
#   Space Grotesk  -> display / headings (technical, structural)
#   IBM Plex Sans  -> body text
#   IBM Plex Mono  -> citations, scores, source tags ("evidence" register)
# ──────────────────────────────────────────────────────────────────────────
_RAW_CSS = """
:root {
    --ink: #12141C;
    --panel: #1B1F30;
    --panel-hi: #232842;
    --paper: #E9E7DD;
    --muted: #B7BBD1;
    --amber: #F2B705;
    --teal: #2DD4BF;
    --rose: #E4572E;
}
html, body, [class*="css"] { font-family: 'IBM Plex Sans', sans-serif; }
/* App background: subtle radial vignette, not a flat fill */
.stApp {
    background:
        radial-gradient(circle at 15% 0%, rgba(242,183,5,0.06), transparent 40%),
        radial-gradient(circle at 85% 100%, rgba(45,212,191,0.05), transparent 45%),
        var(--ink);
}
/* Hero header */
.case-hero {
    padding: 1.6rem 1.8rem 1.4rem 1.8rem;
    border: 1px solid rgba(242,183,5,0.25);
    border-left: 4px solid var(--amber);
    border-radius: 6px;
    background: linear-gradient(135deg, rgba(242,183,5,0.07), rgba(27,31,48,0.4));
    margin-bottom: 1.4rem;
}
.case-hero .eyebrow {
    font-family: 'IBM Plex Mono', monospace;
    letter-spacing: 0.18em;
    font-size: 0.72rem;
    color: var(--amber);
    text-transform: uppercase;
    margin-bottom: 0.35rem;
}
.case-hero h1 {
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 700;
    font-size: 2rem;
    color: var(--paper);
    margin: 0 0 0.3rem 0;
    letter-spacing: -0.01em;
}
.case-hero p {
    color: var(--muted);
    font-size: 0.95rem;
    margin: 0;
    max-width: 640px;
}
/* Sidebar = "Case File" panel */
section[data-testid="stSidebar"] {
    background: var(--panel);
    border-right: 1px solid rgba(255,255,255,0.06);
}
section[data-testid="stSidebar"] .block-container { padding-top: 1.6rem; }
.sidebar-label {
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 600;
    font-size: 1.05rem;
    color: var(--paper);
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin-bottom: 0.2rem;
}
.sidebar-tag {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.68rem;
    color: var(--muted);
    letter-spacing: 0.1em;
    text-transform: uppercase;
    margin-bottom: 0.8rem;
}
/* Buttons */
.stButton > button {
    background: var(--amber) !important;
    color: #1A1200 !important;
    border: none !important;
    font-weight: 600 !important;
    border-radius: 5px !important;
    transition: transform 0.12s ease, box-shadow 0.12s ease;
}
.stButton > button:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 14px rgba(242,183,5,0.35);
}
/* Chat bubbles */
div[data-testid="stChatMessage"] {
    background: var(--panel) !important;
    border: 1px solid rgba(255,255,255,0.06);
    border-radius: 8px;
    padding: 0.4rem 0.2rem;
    animation: fadeIn 0.35s ease-out;
}
/* The question text and answer text inside chat bubbles inherit Streamlit's
   default dim gray body color, which barely reads on this dark panel.
   Force it to the theme's light "paper" tone so it's fully legible. */
div[data-testid="stChatMessage"] p,
div[data-testid="stChatMessage"] span,
div[data-testid="stChatMessage"] li,
div[data-testid="stChatMessage"] .stMarkdown {
    color: var(--paper) !important;
}
/* Markdown headings inside an answer (##, ###, etc.) also inherit Streamlit's
   dim default heading color — bring them in line with the theme too. */
div[data-testid="stChatMessage"] h1,
div[data-testid="stChatMessage"] h2,
div[data-testid="stChatMessage"] h3,
div[data-testid="stChatMessage"] h4,
div[data-testid="stChatMessage"] h5,
div[data-testid="stChatMessage"] h6 {
    color: var(--amber) !important;
    font-family: 'Space Grotesk', sans-serif;
}
div[data-testid="stChatMessage"] strong {
    color: var(--paper) !important;
}
div[data-testid="stChatMessage"] a {
    color: var(--teal) !important;
}
div[data-testid="stChatMessage"] code {
    color: var(--teal) !important;
    background: rgba(255,255,255,0.06) !important;
}
@keyframes fadeIn {
    from { opacity: 0; transform: translateY(4px); }
    to   { opacity: 1; transform: translateY(0); }
}
/* Verdict card wrapping each answer's metadata */
.verdict-card {
    margin-top: 0.6rem;
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 8px;
    padding: 1rem 1.1rem;
    background: var(--panel-hi);
}
.verdict-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 0.8rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--muted);
    margin-bottom: 0.6rem;
}
.badge {
    display: inline-block;
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.75rem;
    padding: 0.2rem 0.55rem;
    border-radius: 999px;
    font-weight: 500;
}
.badge-pdf { background: rgba(242,183,5,0.15); color: var(--amber); border: 1px solid rgba(242,183,5,0.4); }
.badge-web { background: rgba(45,212,191,0.15); color: var(--teal); border: 1px solid rgba(45,212,191,0.4); }
.reasoning-line {
    font-size: 0.85rem;
    color: var(--muted);
    font-style: italic;
    margin: 0.5rem 0 0.2rem 0;
    border-left: 2px solid rgba(255,255,255,0.15);
    padding-left: 0.6rem;
}
/* Source evidence tags */
.source-card {
    display: flex;
    gap: 0.6rem;
    align-items: flex-start;
    padding: 0.55rem 0.7rem;
    margin-top: 0.45rem;
    border-radius: 6px;
    background: rgba(255,255,255,0.03);
    border: 1px solid rgba(255,255,255,0.06);
}
.source-icon { font-size: 1.05rem; line-height: 1.4; }
.source-label {
    font-family: 'IBM Plex Mono', monospace;
    font-size: 0.78rem;
    font-weight: 500;
    color: var(--paper);
}
.source-snippet {
    font-size: 0.78rem;
    color: var(--muted);
    margin-top: 0.1rem;
}
/* Empty state */
.empty-state {
    text-align: center;
    padding: 3rem 1rem;
    color: var(--muted);
}
.empty-state .icon { font-size: 2.4rem; margin-bottom: 0.6rem; }
hr.divider {
    border: none;
    border-top: 1px solid rgba(255,255,255,0.08);
    margin: 1.1rem 0;
}
/* File uploader dropzone, restyled to read like a closed book */
[data-testid="stFileUploaderDropzone"] {
    background: linear-gradient(135deg, rgba(242,183,5,0.10), rgba(45,212,191,0.05)), var(--panel-hi) !important;
    border: 2px dashed rgba(242,183,5,0.4) !important;
    border-left: 8px solid var(--amber) !important;
    border-radius: 4px 12px 12px 4px !important;
    position: relative;
    padding-top: 1.4rem !important;
    transition: border-color 0.2s ease, transform 0.15s ease;
}
[data-testid="stFileUploaderDropzone"]:hover {
    border-color: var(--teal) !important;
    transform: translateY(-1px);
}
[data-testid="stFileUploaderDropzone"] section { background: transparent !important; }
[data-testid="stFileUploaderDropzoneInstructions"] { position: relative; }
[data-testid="stFileUploaderDropzoneInstructions"]::before {
    content: "📖";
    font-size: 1.9rem;
    display: block;
    margin-bottom: 0.4rem;
}
[data-testid="stFileUploaderDropzone"] svg { display: none !important; }
[data-testid="stFileUploaderDropzoneInstructions"] span {
    color: var(--paper) !important;
}
[data-testid="stFileUploaderDropzoneInstructions"] small {
    color: var(--muted) !important;
}
[data-testid="stFileUploaderDropzone"] button {
    background: var(--panel) !important;
    color: var(--paper) !important;
    border: 1px solid rgba(242,183,5,0.35) !important;
}
[data-testid="stFileUploaderFile"] {
    background: rgba(255,255,255,0.03) !important;
    color: var(--paper) !important;
}
[data-testid="stFileUploaderFileName"] { color: var(--paper) !important; }
[data-testid="stFileUploaderFileErrorMessage"] { color: var(--muted) !important; }
/* Streamlit's own built-in text (widget labels, captions, help text) defaults to a
   dim gray that doesn't match this palette. Force it to the theme's paper/muted tones. */
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span,
section[data-testid="stSidebar"] .stMarkdown {
    color: var(--paper) !important;
}
section[data-testid="stSidebar"] small,
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"],
section[data-testid="stSidebar"] [data-testid="stSliderTickBarMin"],
section[data-testid="stSidebar"] [data-testid="stSliderTickBarMax"],
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] small,
section[data-testid="stSidebar"] [data-baseweb="tooltip"] {
    color: var(--muted) !important;
}
section[data-testid="stSidebar"] [data-testid="stTooltipIcon"] svg {
    fill: var(--muted) !important;
}
section[data-testid="stSidebar"] [data-testid="stFileUploaderDropzoneInstructions"] span {
    color: var(--paper) !important;
}
"""

# Python-Markdown (used internally by st.markdown) only treats a block of raw
# HTML as "raw" while it contains NO blank lines. A blank line partway through
# our <style> block was causing the parser to bail out mid-block and render
# the remaining CSS as literal escaped text on the page. Stripping blank
# lines keeps the whole block recognized as one continuous raw-HTML chunk.
_CSS_NO_BLANK_LINES = "\n".join(line for line in _RAW_CSS.split("\n") if line.strip())

st.markdown(
    '<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">'
    f"<style>{_CSS_NO_BLANK_LINES}</style>",
    unsafe_allow_html=True,
)


# ──────────────────────────────────────────────────────────────────────────
# SIGNATURE ELEMENT: the confidence gauge
# A semicircular dial that sweeps to the grading score, color-coded by zone.
# This is the actual mechanic of the app (self-grading) made visible.
# ──────────────────────────────────────────────────────────────────────────
def render_confidence_gauge(score: float, used_web_fallback: bool) -> str:
    score = max(0.0, min(1.0, score))
    angle_deg = 180 * score  # 0 = far left (low), 180 = far right (high)
    angle_rad = math.radians(180 - angle_deg)

    cx, cy, r = 100, 95, 78
    needle_x = cx + r * 0.86 * math.cos(angle_rad)
    needle_y = cy - r * 0.86 * math.sin(angle_rad)

    if score < 0.4:
        zone_color = "#E4572E"
        verdict = "LOW CONFIDENCE"
    elif score < 0.6:
        zone_color = "#F2B705"
        verdict = "BORDERLINE"
    else:
        zone_color = "#2DD4BF" if used_web_fallback else "#F2B705"
        verdict = "HIGH CONFIDENCE"

    pct = round(score * 100)

    return f"""
    <div style="display:flex; flex-direction:column; align-items:center; padding:0.4rem 0 0.2rem 0;">
      <svg width="200" height="130" viewBox="0 0 200 130">
        <path d="M 22 95 A 78 78 0 0 1 178 95" fill="none" stroke="#2a2f45" stroke-width="14" stroke-linecap="round"/>
        <path d="M 22 95 A 78 78 0 0 1 71 27.5" fill="none" stroke="#E4572E" stroke-width="14" stroke-linecap="round" opacity="0.55"/>
        <path d="M 71 27.5 A 78 78 0 0 1 129 27.5" fill="none" stroke="#F2B705" stroke-width="14" stroke-linecap="round" opacity="0.55"/>
        <path d="M 129 27.5 A 78 78 0 0 1 178 95" fill="none" stroke="#2DD4BF" stroke-width="14" stroke-linecap="round" opacity="0.55"/>
        <line x1="{cx}" y1="{cy}" x2="{needle_x:.1f}" y2="{needle_y:.1f}"
              stroke="{zone_color}" stroke-width="4" stroke-linecap="round"
              style="transition: all 0.6s cubic-bezier(.34,1.56,.64,1);"/>
        <circle cx="{cx}" cy="{cy}" r="6" fill="{zone_color}"/>
      </svg>
      <div style="font-family:'Space Grotesk',sans-serif; font-weight:700; font-size:1.7rem; color:{zone_color}; margin-top:-0.6rem;">
        {pct}%
      </div>
      <div style="font-family:'IBM Plex Mono',monospace; font-size:0.7rem; letter-spacing:0.12em; color:var(--muted); margin-top:0.1rem;">
        {verdict}
      </div>
    </div>
    """


# ──────────────────────────────────────────────────────────────────────────
# STATE
# ──────────────────────────────────────────────────────────────────────────
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "indexed_files" not in st.session_state:
    st.session_state.indexed_files = []

LOADING_LINES = [
    "🔍 Pulling the relevant pages from the file...",
    "🧠 Grading whether that's actually enough...",
    "🌐 Considering whether the web needs to weigh in...",
    "✍️ Drafting the cited answer...",
]

# ──────────────────────────────────────────────────────────────────────────
# HERO
# ──────────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="case-hero">
    <div class="eyebrow">Self-Correcting RAG · Case File</div>
    <h1>📚 AdaptiveRAG: Intelligent Document Question-Answering System</h1>
</div>
""", unsafe_allow_html=True)

# ──────────────────────────────────────────────────────────────────────────
# SIDEBAR — "Case File" controls
# ──────────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown('<div class="sidebar-label">📁 Case File</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-tag">evidence intake</div>', unsafe_allow_html=True)

    uploaded_file = st.file_uploader("Upload a PDF", type=["pdf"], label_visibility="collapsed")

    if uploaded_file is not None and st.button("📌 Index this PDF", use_container_width=True):
        progress = st.progress(0, text="Reading file...")
        files = {"file": (uploaded_file.name, uploaded_file.getvalue(), "application/pdf")}
        try:
            progress.progress(30, text="Chunking + embedding...")
            resp = requests.post(f"{BACKEND_URL}/upload", files=files, timeout=120)
            resp.raise_for_status()
            data = resp.json()
            progress.progress(100, text="Indexed.")
            time.sleep(0.4)
            progress.empty()
            st.session_state.indexed_files.append(
                {"name": data["filename"], "chunks": data["chunks_indexed"]}
            )
            st.success(f"✅ {data['message']}")
        except Exception as e:
            progress.empty()
            st.error(f"Upload failed: {e}")

    if st.session_state.indexed_files:
        st.markdown("<hr class='divider'>", unsafe_allow_html=True)
        st.markdown('<div class="sidebar-label" style="font-size:0.9rem;">📎 Indexed evidence</div>', unsafe_allow_html=True)
        for f in st.session_state.indexed_files:
            st.markdown(
                f'<div class="source-card"><span class="source-icon">📄</span>'
                f'<div><div class="source-label">{f["name"]}</div>'
                f'<div class="source-snippet">{f["chunks"]} chunks indexed</div></div></div>',
                unsafe_allow_html=True,
            )

    st.markdown("<hr class='divider'>", unsafe_allow_html=True)
    st.markdown('<div class="sidebar-label" style="font-size:0.9rem;">⚙️ Investigation settings</div>', unsafe_allow_html=True)

    retrieval_k = st.slider(
        "Chunks retrieved per question", min_value=1, max_value=10, value=4,
        help="How many PDF passages the agent pulls before grading them.",
    )
    relevance_threshold = st.slider(
        "Web fallback trigger", min_value=0.0, max_value=1.0, value=0.6, step=0.05,
        help="If the grader's confidence score falls below this, the agent goes to the web.",
    )

    st.markdown("<hr class='divider'>", unsafe_allow_html=True)
    clear_col1, clear_col2, clear_col3 = st.columns([1, 2, 1])
    with clear_col2:
        if st.button("🗑️ Clear log", use_container_width=True):
            st.session_state.chat_history = []
            st.rerun()

    st.markdown(
        '<div style="font-size:0.72rem; color:var(--muted); margin-top:0.8rem; line-height:1.5; text-align:center;">'
        'Tip: ask something the PDF clearly covers, then ask something totally unrelated — '
        'watch the gauge swing and the agent switch to a web source.'
        '</div>',
        unsafe_allow_html=True,
    )

# ──────────────────────────────────────────────────────────────────────────
# MAIN — Investigation Log
# ──────────────────────────────────────────────────────────────────────────
# st.chat_input is always pinned to the bottom of the page regardless of where
# it's called in the script, so we can read its value here — before deciding
# whether to show the "no questions yet" placeholder. Without this, a brand
# new question would render below a stale "No questions logged yet" message,
# since chat_history hasn't been updated with the new turn yet at this point.
question = st.chat_input("Ask a question about your file...")

if not st.session_state.chat_history and not question:
    st.markdown("""
    <div class="empty-state">
        <div class="icon">🕵️</div>
        <div style="font-family:'Space Grotesk',sans-serif; font-size:1.1rem; color:var(--paper);">No questions logged yet</div>
        <div style="font-size:0.85rem; margin-top:0.3rem;">Upload a PDF on the left, then ask your first question below.</div>
    </div>
    """, unsafe_allow_html=True)

for turn in st.session_state.chat_history:
    avatar = "🧑‍💻" if turn["role"] == "user" else "🤖"
    with st.chat_message(turn["role"], avatar=avatar):
        st.markdown(turn["content"])
        if turn.get("gauge_html"):
            col1, col2 = st.columns([1, 2])
            with col1:
                st.markdown(turn["gauge_html"], unsafe_allow_html=True)
            with col2:
                st.markdown(turn["meta_html"], unsafe_allow_html=True)

if question:
    st.session_state.chat_history.append({"role": "user", "content": question})
    with st.chat_message("user", avatar="🧑‍💻"):
        st.markdown(question)

    with st.chat_message("assistant", avatar="🤖"):
        placeholder = st.empty()
        for i, line in enumerate(LOADING_LINES):
            placeholder.markdown(f"*{line}*")
            time.sleep(0.35)

        try:
            resp = requests.post(
                f"{BACKEND_URL}/ask",
                json={
                    "question": question,
                    "retrieval_k": retrieval_k,
                    "relevance_threshold": relevance_threshold,
                },
                timeout=120,
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            placeholder.empty()
            st.error(f"Request failed: {e}")
            data = None

        if data:
            placeholder.empty()
            st.markdown(data["answer"])

            badge_class = "badge-web" if data["used_web_fallback"] else "badge-pdf"
            badge_text = "🌐 WEB FALLBACK USED" if data["used_web_fallback"] else "📄 PDF ONLY"

            sources_html = ""
            for s in data["sources"]:
                icon = "📄" if s["type"] == "pdf" else "🌐"
                sources_html += (
                    f'<div class="source-card"><span class="source-icon">{icon}</span>'
                    f'<div><div class="source-label">{s["label"]}</div>'
                    f'<div class="source-snippet">{s["snippet"]}</div></div></div>'
                )

            meta_html = f"""
            <div class="verdict-card">
                <div class="verdict-title">Verdict</div>
                <span class="badge {badge_class}">{badge_text}</span>
                <div class="reasoning-line">{data['grading_reasoning']}</div>
                <hr class="divider" style="margin:0.7rem 0;">
                <div class="verdict-title">Evidence cited</div>
                {sources_html}
            </div>
            """
            gauge_html = render_confidence_gauge(data["relevance_score"], data["used_web_fallback"])

            col1, col2 = st.columns([1, 2])
            with col1:
                st.markdown(gauge_html, unsafe_allow_html=True)
            with col2:
                st.markdown(meta_html, unsafe_allow_html=True)

            st.session_state.chat_history.append({
                "role": "assistant",
                "content": data["answer"],
                "gauge_html": gauge_html,
                "meta_html": meta_html,
            })