import streamlit as st
import sqlite3
import hashlib
import datetime
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use("Agg")
import io
import re

from analyzer import analyze_code, get_score, get_suggestions
from report import generate_pdf_report
from db import init_db, register_user, login_user, save_history, get_history
from executor import execute

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AI Code Reviewer",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;700&family=Space+Grotesk:wght@400;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Space Grotesk', sans-serif;
}
code, pre, .stTextArea textarea {
    font-family: 'JetBrains Mono', monospace !important;
}
.main { background: #0d1117; color: #c9d1d9; }
.stButton > button {
    background: linear-gradient(135deg, #238636, #2ea043);
    color: white; border: none; border-radius: 8px;
    padding: 0.5rem 1.5rem; font-weight: 600;
    transition: all 0.2s;
}
.stButton > button:hover { transform: translateY(-1px); box-shadow: 0 4px 12px rgba(35,134,54,0.4); }
.metric-card {
    background: #161b22; border: 1px solid #30363d;
    border-radius: 12px; padding: 1.2rem;
    text-align: center; margin: 0.3rem;
}
.metric-card h2 { color: #58a6ff; font-size: 2.5rem; margin: 0; }
.metric-card p { color: #8b949e; margin: 0; font-size: 0.85rem; }
.review-box {
    background: #ffffff; border: 1px solid #d0d7de;
    border-radius: 10px; padding: 1rem 1.5rem; margin-top: 1rem;
    color: #1f2328; font-size: 0.95rem; line-height: 1.8;
}
.review-box b { color: #0969da; }
.suggestion-item {
    background: #fff8f0; border-left: 4px solid #f0883e;
    padding: 0.6rem 1rem; margin: 0.4rem 0; border-radius: 4px;
    color: #1f2328; font-size: 0.92rem;
}
.score-bar-container {
    background: #21262d; border-radius: 8px;
    height: 12px; margin: 0.4rem 0;
}
.score-bar {
    height: 12px; border-radius: 8px;
    background: linear-gradient(90deg, #238636, #2ea043);
}
h1, h2, h3 { color: #e6edf3; }
</style>
""", unsafe_allow_html=True)

# ── DB Init ───────────────────────────────────────────────────────────────────
init_db()

# ── Session State ─────────────────────────────────────────────────────────────
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
if "username" not in st.session_state:
    st.session_state.username = ""

# ── Auth Pages ────────────────────────────────────────────────────────────────
def auth_page():
    st.title("🤖 AI-Based Code Reviewer")
    st.markdown("*Automating Code Quality & Best Practices*")
    st.divider()

    tab_login, tab_register = st.tabs(["🔑 Login", "📝 Register"])

    with tab_login:
        with st.form("login_form"):
            uname = st.text_input("Username")
            pwd   = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login")
            if submitted:
                if login_user(uname, pwd):
                    st.session_state.logged_in = True
                    st.session_state.username  = uname
                    st.success("Logged in!")
                    st.rerun()
                else:
                    st.error("Invalid credentials.")

    with tab_register:
        with st.form("reg_form"):
            new_u = st.text_input("Choose a Username")
            new_p = st.text_input("Choose a Password", type="password")
            new_p2 = st.text_input("Confirm Password", type="password")
            submitted2 = st.form_submit_button("Register")
            if submitted2:
                if new_p != new_p2:
                    st.error("Passwords do not match.")
                elif not new_u.strip():
                    st.error("Username cannot be empty.")
                elif register_user(new_u, new_p):
                    st.success("Registered! Please log in.")
                else:
                    st.error("Username already exists.")

# ── Score Chart ───────────────────────────────────────────────────────────────
def score_chart(breakdown: dict):
    labels = list(breakdown.keys())
    values = list(breakdown.values())

    fig, ax = plt.subplots(figsize=(6, 3))
    fig.patch.set_facecolor("#161b22")
    ax.set_facecolor("#161b22")

    colors = ["#238636", "#2ea043", "#58a6ff", "#f0883e", "#bc8cff"]
    bars = ax.barh(labels, values, color=colors[:len(labels)], height=0.5)
    ax.set_xlim(0, 10)
    ax.set_xlabel("Score", color="#8b949e")
    ax.tick_params(colors="#c9d1d9")
    for spine in ax.spines.values():
        spine.set_color("#30363d")
    ax.xaxis.label.set_color("#8b949e")
    plt.tight_layout()
    return fig

# ── Main App ──────────────────────────────────────────────────────────────────
def main_app():
    # Sidebar
    with st.sidebar:
        st.markdown(f"### 👋 Hello, **{st.session_state.username}**")
        st.divider()
        page = st.radio("Navigate", ["🔍 Code Review", "📜 History", "ℹ️ About"])
        st.divider()
        if st.button("🚪 Logout"):
            st.session_state.logged_in = False
            st.session_state.username  = ""
            st.rerun()

    # ── Review Page ───────────────────────────────────────────────────────────
    if page == "🔍 Code Review":
        st.title("🔍 AI Code Reviewer")
        st.markdown("Paste your code below and get instant AI-powered feedback.")
        st.divider()

        col_lang, col_name = st.columns([2, 3])
        with col_lang:
            language = st.selectbox(
                "Programming Language",
                ["Python", "JavaScript", "Java", "C", "C++", "HTML", "CSS"]
            )
        with col_name:
            snippet_name = st.text_input("Snippet / File name (optional)", placeholder="e.g. main.py")

        code = st.text_area("✏️ Paste your code here", height=320, placeholder="# Your code here...")

        if st.button("🚀 Analyse Code", use_container_width=True):
            if not code.strip():
                st.warning("Please enter some code to review.")
            else:
                with st.spinner("Analysing..."):
                    review    = analyze_code(code, language)
                    score, breakdown = get_score(code, language)
                    suggestions = get_suggestions(code, language)

                # ── Code Display + Execution Output ───────────────────────
                st.divider()
                st.subheader("🖥️ Your Code")
                st.markdown(f"**Language:** `{language}` &nbsp;|&nbsp; **Lines:** `{len(code.splitlines())}` &nbsp;|&nbsp; **Snippet:** `{snippet_name or 'untitled'}`")
                st.code(code, language=language.lower())

                st.subheader("▶️ Execution Output")
                if language == "HTML":
                    st.success("✅ Live HTML Preview")
                    st.components.v1.html(code, height=400, scrolling=True)
                elif language == "CSS":
                    preview_html = f"""
                    <html><head><style>{code}</style></head>
                    <body>
                        <h1>Heading 1</h1>
                        <h2>Heading 2</h2>
                        <p>This is a paragraph to preview your CSS styles.</p>
                        <a href="#">A sample link</a>
                        <ul><li>List item 1</li><li>List item 2</li></ul>
                        <button>Sample Button</button>
                        <div class="box">A div with class "box"</div>
                    </body></html>
                    """
                    st.success("✅ Live CSS Preview")
                    st.components.v1.html(preview_html, height=400, scrolling=True)
                else:
                    result = execute(code, language)
                    if result["not_supported"]:
                        st.info(f"ℹ️ Execution not supported for {language}.")
                    elif result["runtime_missing"]:
                        st.warning(f"⚠️ **{result['missing_name']}** is not installed on this machine.\n\n"
                                   f"Please install it to run {language} code.")
                    elif result["timed_out"]:
                        st.error("⏱️ Execution timed out (10 second limit). Check for infinite loops.")
                    else:
                        if result["stdout"]:
                            st.success("✅ Program ran successfully")
                            st.code(result["stdout"], language="")
                        if result["stderr"]:
                            st.error("❌ Error / Warnings")
                            st.code(result["stderr"], language="")
                        if not result["stdout"] and not result["stderr"]:
                            has_print = any(kw in code for kw in ["print(", "console.log(", "System.out", "printf", "cout"])
                            if not has_print:
                                st.warning("⚠️ **No output — your code has no print statement.**\n\n"
                                           "The code ran successfully, but nothing was printed. "
                                           "Try adding a print statement. For example:\n\n"
                                           "```python\nprint(variable_name)\n```")
                            else:
                                st.info("ℹ️ Program ran successfully but produced no output.")

                st.divider()
                st.subheader("📊 Results")

                # Metrics row
                c1, c2, c3, c4 = st.columns(4)
                with c1:
                    st.markdown(f"""<div class="metric-card"><h2>{score}/10</h2><p>Overall Score</p></div>""", unsafe_allow_html=True)
                with c2:
                    st.markdown(f"""<div class="metric-card"><h2>{len(code.splitlines())}</h2><p>Lines of Code</p></div>""", unsafe_allow_html=True)
                with c3:
                    st.markdown(f"""<div class="metric-card"><h2>{review['functions']}</h2><p>Functions</p></div>""", unsafe_allow_html=True)
                with c4:
                    st.markdown(f"""<div class="metric-card"><h2>{review['comments']}</h2><p>Comments</p></div>""", unsafe_allow_html=True)

                st.markdown("<br>", unsafe_allow_html=True)

                col_left, col_right = st.columns([3, 2])

                with col_left:
                    st.subheader("📋 Code Review")
                    st.markdown(f"""<div class="review-box">
                        <b>🐛 Bugs / Issues:</b> {review['bugs']}<br><br>
                        <b>🔒 Security:</b> {review['security']}<br><br>
                        <b>⚡ Efficiency:</b> {review['efficiency']}<br><br>
                        <b>📖 Readability:</b> {review['readability']}
                    </div>""", unsafe_allow_html=True)

                    if suggestions:
                        st.subheader("💡 Smart Suggestions")
                        for s in suggestions:
                            st.markdown(f'<div class="suggestion-item">→ {s}</div>', unsafe_allow_html=True)

                with col_right:
                    st.subheader("📈 Score Breakdown")
                    fig = score_chart(breakdown)
                    st.pyplot(fig)
                    plt.close(fig)

                st.divider()
                st.subheader("📄 Download Report")
                pdf_bytes = generate_pdf_report(
                    username=st.session_state.username,
                    snippet_name=snippet_name or "untitled",
                    language=language,
                    code=code,
                    review=review,
                    score=score,
                    breakdown=breakdown,
                    suggestions=suggestions,
                )
                st.download_button(
                    "⬇️ Download PDF Report",
                    data=pdf_bytes,
                    file_name=f"code_review_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )

                # Save to DB
                save_history(
                    username=st.session_state.username,
                    snippet_name=snippet_name or "untitled",
                    language=language,
                    code=code,
                    score=score,
                )

    # ── History Page ──────────────────────────────────────────────────────────
    elif page == "📜 History":
        st.title("📜 Review History")
        rows = get_history(st.session_state.username)
        if not rows:
            st.info("No history yet. Review some code first!")
        else:
            for r in reversed(rows):
                rid, uname, sname, lang, code, score, ts = r
                with st.expander(f"[{ts}] {sname} ({lang}) — Score: {score}/10"):
                    st.code(code, language=lang.lower())

    # ── About Page ────────────────────────────────────────────────────────────
    elif page == "ℹ️ About":
        st.title("ℹ️ About This Project")
        st.markdown("""
### AI-Based Code Reviewer
An **Industrial Oriented Mini Project** by:
- P.Chaturya (23J21A05B7)
- J.Rahul (23J21A0561)
- K.Jayan Sai (23J21A0564)

**Under the guidance of:** Dr. T. Prabakaran

---

### Tech Stack
| Layer | Technology |
|-------|-----------|
| Frontend | Streamlit |
| Backend | Python |
| Database | SQLite |
| Graphs | Matplotlib |
| Reports | ReportLab |

---

### How It Works
1. User logs in / registers
2. Paste code & select language
3. Rule-based + ML-inspired analysis runs
4. Score, review, suggestions & PDF report generated
5. Results saved to history
        """)

# ── Entry Point ───────────────────────────────────────────────────────────────
if st.session_state.logged_in:
    main_app()
else:
    auth_page()
