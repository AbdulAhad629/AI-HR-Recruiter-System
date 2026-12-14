"""Visual layer of the login screen (HTML/CSS only, no logic)."""
import textwrap

import streamlit as st

FONTS = (
    "@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700"
    "&family=Public+Sans:wght@400;500;600&display=swap');"
)

CSS = FONTS + """
:root { --ink:#14213D; --ink-2:#1D2F52; --cobalt:#2F5BEA; --sky:#8FB0FF; --canvas:#F6F7FB; --line:#CBD3E1; --muted:#5B6A85; --ok:#1F9D6B; }

html, body, [class*="css"], .stApp { font-family: 'Public Sans', system-ui, sans-serif; }
.stApp { background: var(--canvas); }
[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] { display: none !important; }
.block-container { max-width: 1160px; padding-top: 2.4rem; padding-bottom: 2rem; }

/* ---------- left: scorecard panel ---------- */
.ih-panel { background: var(--ink); color: #fff; border-radius: 20px; padding: 40px 40px 34px; min-height: 640px;
            display: flex; flex-direction: column; gap: 26px; }
.ih-brand { display: flex; align-items: center; gap: 12px; font-family: 'Bricolage Grotesque', sans-serif;
            font-weight: 700; font-size: 1.25rem; letter-spacing: -0.01em; }
.ih-mark { width: 34px; height: 34px; border-radius: 9px; background: var(--cobalt); display: grid; place-items: center; }
.ih-panel h1 { font-family: 'Bricolage Grotesque', sans-serif; font-weight: 700; font-size: 2.35rem; line-height: 1.08;
               letter-spacing: -0.025em; margin: 6px 0 0; color: #fff; padding: 0; max-width: 15ch; }
.ih-panel p.lead { color: #B9C6DE; font-size: 1rem; line-height: 1.55; margin: 0; max-width: 40ch; }

.ih-card { background: var(--ink-2); border: 1px solid #2D4268; border-radius: 14px; padding: 20px 22px 18px; }
.ih-card-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 14px; }
.ih-card-head b { font-weight: 600; font-size: .95rem; }
.ih-card-head span { color: #93A4C4; font-size: .8rem; }
.ih-score { font-family: 'Bricolage Grotesque', sans-serif; font-size: 1.6rem; font-weight: 700; }
.ih-score small { font-size: .85rem; color: #93A4C4; font-weight: 500; }
.ih-row { display: grid; grid-template-columns: 128px 1fr 46px; align-items: center; gap: 12px; margin: 9px 0; font-size: .84rem; color: #D5DEEF; }
.ih-row em { font-style: normal; color: #93A4C4; text-align: right; font-variant-numeric: tabular-nums; }
.ih-track { height: 8px; border-radius: 99px; background: #2B3F63; overflow: hidden; }
.ih-fill { height: 100%; border-radius: 99px; background: var(--sky); transform-origin: left; animation: ih-grow .9s cubic-bezier(.2,.7,.2,1) both; }
@keyframes ih-grow { from { transform: scaleX(0); } to { transform: scaleX(1); } }

.ih-decide { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 16px; }
.ih-chip { border-radius: 10px; padding: 10px 12px; font-size: .78rem; color: #B9C6DE; }
.ih-chip b { display: block; color: #fff; font-size: .92rem; font-weight: 600; margin-top: 2px; }
.ih-chip.ai { background: #243A63; }
.ih-chip.you { border: 1.5px dashed #5F78A8; }
.ih-foot { margin-top: auto; color: #93A4C4; font-size: .82rem; line-height: 1.5; }

/* ---------- right: form ---------- */
.ih-title { font-family: 'Bricolage Grotesque', sans-serif; font-weight: 700; font-size: 2rem; letter-spacing: -0.02em;
            color: var(--ink); margin: 18px 0 4px; }
.ih-sub { color: var(--muted); margin: 0 0 18px; font-size: .98rem; }
.ih-hint { color: var(--muted); font-size: .82rem; margin: -6px 0 10px; }
.ih-note { color: var(--muted); font-size: .82rem; margin-top: 18px; }

[data-testid="stForm"] { border: none; padding: 0; background: transparent; }
.stTextInput label p { font-weight: 500; font-size: .88rem; color: var(--ink); }
.stTextInput input { border-radius: 10px; border: 1px solid var(--line); background: #fff; color: var(--ink); height: 46px; }
.stTextInput input:focus { border-color: var(--cobalt); box-shadow: 0 0 0 3px rgba(47,91,234,.18); }
.stTextInput [data-baseweb="input"], .stTextInput [data-baseweb="base-input"] { border-radius: 10px; background: #fff; }
[data-testid="stElementContainer"]:has([data-testid="stFormSubmitButton"]),
[data-testid="stElementContainer"]:has([data-testid="stFormSubmitButton"]) > div,
[data-testid="stFormSubmitButton"] { width: 100% !important; }
.stFormSubmitButton button, [data-testid="stFormSubmitButton"] button { width: 100%; height: 48px; border-radius: 10px; background: var(--cobalt); color: #fff; border: none;
                             font-weight: 600; font-size: 1rem; }
.stFormSubmitButton button:hover, [data-testid="stFormSubmitButton"] button:hover { background: #2549C0; color: #fff; }
.stFormSubmitButton button:focus-visible { outline: 3px solid rgba(47,91,234,.35); outline-offset: 2px; }
.stTabs [data-baseweb="tab-list"] { gap: 22px; border-bottom: 1px solid var(--line); }
.stTabs [data-baseweb="tab"] { padding: 8px 2px; font-weight: 600; color: var(--muted); }
.stTabs [aria-selected="true"] { color: var(--ink); }
.stTabs [data-baseweb="tab-highlight"] { background: var(--cobalt); }

@media (max-width: 900px) {
  .ih-panel { min-height: auto; padding: 28px 24px; }
  .ih-panel h1 { font-size: 1.8rem; }
  .ih-row { grid-template-columns: 104px 1fr 42px; }
}
@media (prefers-reduced-motion: reduce) { .ih-fill { animation: none; } }
"""

# (label, points, max_points) - the real five components of the scorer; values are illustrative.
_EXAMPLE = [("Required skills", 29, 35), ("Bonus skills", 8, 10), ("Text similarity", 14, 25),
            ("Experience", 18, 20), ("Education", 9, 10)]


def _rows() -> str:
    out = []
    for label, pts, mx in _EXAMPLE:
        out.append(
            f'<div class="ih-row"><span>{label}</span>'
            f'<div class="ih-track"><div class="ih-fill" style="width:{pts / mx * 100:.0f}%"></div></div>'
            f"<em>{pts}/{mx}</em></div>"
        )
    return "".join(out)


def _panel_html() -> str:
    total = sum(p for _, p, _ in _EXAMPLE)
    html = f"""
    <div class="ih-panel">
      <div class="ih-brand"><div class="ih-mark">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12.5l5 5L20 6.5"/></svg>
      </div>IntelliHire</div>
      <div>
        <h1>AI ranks the resumes. You make the call.</h1>
        <p class="lead" style="margin-top:14px">Every score shows its working, and every decision you make is logged.</p>
      </div>
      <div class="ih-card">
        <div class="ih-card-head"><div><b>Machine Learning Engineer</b><br><span>Example scorecard</span></div>
          <div class="ih-score">{total}<small>/100</small></div></div>
        {_rows()}
        <div class="ih-decide">
          <div class="ih-chip ai">AI suggestion<b>Shortlist</b></div>
          <div class="ih-chip you">Your decision<b>Waiting for you</b></div>
        </div>
      </div>
      <div class="ih-foot">With the local model, resumes stay on your machine and are never sent to a cloud service.</div>
    </div>
    """
    return "".join(line.strip() for line in textwrap.dedent(html).splitlines())


def inject_login_style():
    st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)


def render_panel():
    st.markdown(_panel_html(), unsafe_allow_html=True)


def heading(title: str, subtitle: str):
    st.markdown(f'<div class="ih-title">{title}</div><p class="ih-sub">{subtitle}</p>', unsafe_allow_html=True)


def hint(text: str):
    st.markdown(f'<p class="ih-hint">{text}</p>', unsafe_allow_html=True)


def note(text: str):
    st.markdown(f'<p class="ih-note">{text}</p>', unsafe_allow_html=True)
