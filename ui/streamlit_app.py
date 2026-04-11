"""
ThumbAI Studio — Streamlit Frontend v2.0
=========================================
Features:
  • Text prompt + style chips
  • Optional thumbnail overlay text
  • Sketch upload — drag-and-drop zone
  • Camera capture tab (webcam / phone camera)
  • Session-based generation history sidebar (last 10 sets)
  • Rich result grid with composition labels and download buttons
  • Dark glassmorphism design system
"""

from __future__ import annotations

import base64
import io
import os
from datetime import datetime
from urllib.parse import urljoin

import requests
import streamlit as st
from requests import HTTPError, RequestException
from requests.exceptions import ConnectionError as RequestsConnectionError

# ── Config ─────────────────────────────────────────────────────────────────────
BACKEND_URL = os.getenv("AI_THUMBNAIL_BACKEND_URL", "http://127.0.0.1:8000")

STYLE_OPTIONS = ["gaming", "tech", "fitness", "social", "kids", "business", "finance"]

STYLE_EMOJIS = {
    "gaming": "🎮",
    "tech": "💻",
    "fitness": "💪",
    "social": "📱",
    "kids": "🎨",
    "business": "💼",
    "finance": "💰",
}



VARIATION_LABELS = [
    "🔍 Close-Up Face",
    "🏃 Half-Body Action",
    "🎬 Cinematic Wide",
]

MAX_HISTORY_SETS = 10

# ── CSS Design System ──────────────────────────────────────────────────────────

def inject_styles() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Inter:wght@400;500;600&display=swap');

        /* ── Base & Variables ── */
        :root {
            --primary: #8b5cf6;
            --primary-hover: #7c3aed;
            --secondary: #ec4899;
            --accent: #06b6d4;
            --bg-dark: #030712;
            --bg-card: rgba(17, 24, 39, 0.7);
            --border-glass: rgba(255, 255, 255, 0.08);
            --text-main: #f8fafc;
            --text-sub: #94a3b8;
        }

        .stApp {
            background-color: var(--bg-dark);
            background-image: 
                radial-gradient(ellipse 80% 50% at 50% -20%, rgba(139, 92, 246, 0.15), transparent),
                radial-gradient(ellipse 80% 50% at 80% 120%, rgba(236, 72, 153, 0.1), transparent),
                radial-gradient(circle at 15% 50%, rgba(6, 182, 212, 0.05), transparent);
            color: var(--text-main);
            font-family: 'Inter', sans-serif;
            background-attachment: fixed;
        }

        /* ── Main header ── */
        .thumb-header {
            padding: 3rem;
            border-radius: 28px;
            background: linear-gradient(145deg, rgba(30, 41, 59, 0.4) 0%, rgba(15, 23, 42, 0.8) 100%);
            border: 1px solid var(--border-glass);
            box-shadow:
                0 30px 60px -10px rgba(0,0,0,0.5),
                inset 0 1px 0 rgba(255,255,255,0.1);
            margin-bottom: 2rem;
            position: relative;
            overflow: hidden;
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
        }
        .thumb-header::before {
            content: '';
            position: absolute;
            top: -50%; left: -10%;
            width: 120%; height: 200%;
            background: linear-gradient(
                45deg, 
                transparent, 
                rgba(139, 92, 246, 0.03) 40%, 
                rgba(236, 72, 153, 0.03) 60%, 
                transparent
            );
            animation: rotateBg 15s linear infinite;
            z-index: 0;
            pointer-events: none;
        }
        @keyframes rotateBg {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        .thumb-header > * { position: relative; z-index: 1; }
        .thumb-title {
            font-family: 'Outfit', sans-serif;
            font-weight: 800;
            font-size: 3.5rem;
            letter-spacing: -0.03em;
            line-height: 1.1;
            background: linear-gradient(135deg, #f8fafc 0%, #c084fc 50%, #ec4899 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            margin-bottom: 1rem;
        }
        .thumb-subtitle {
            color: var(--text-sub);
            font-size: 1.15rem;
            line-height: 1.7;
            max-width: 60rem;
            font-weight: 400;
        }
        .thumb-badge {
            display: inline-flex;
            align-items: center;
            padding: 6px 16px;
            background: rgba(139, 92, 246, 0.1);
            border: 1px solid rgba(139, 92, 246, 0.3);
            border-radius: 20px;
            font-size: 0.85rem;
            font-weight: 500;
            color: #c4b5fd;
            margin-top: 1.5rem;
            letter-spacing: 0.02em;
            box-shadow: 0 0 20px rgba(139, 92, 246, 0.2);
        }

        /* ── Typography & Labels ── */
        .section-label {
            font-family: 'Outfit', sans-serif;
            font-size: 0.85rem;
            font-weight: 700;
            letter-spacing: 0.15em;
            color: var(--text-sub);
            text-transform: uppercase;
            margin-bottom: 1rem;
            display: flex;
            align-items: center;
            gap: 8px;
        }
        .section-label::before {
            content: '';
            display: block;
            width: 8px; height: 8px;
            background: var(--primary);
            border-radius: 50%;
            box-shadow: 0 0 10px var(--primary);
        }

        /* ── Style chips ── */
        .style-chips {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-bottom: 0.5rem;
        }

        /* ── Selected Style Button Override ── */
        div[data-testid="stColumn"] > div > div > div > button[data-testid="baseButton-primary"] {
            background: rgba(139, 92, 246, 0.4) !important;
            border-color: rgba(139, 92, 246, 0.8) !important;
            color: #fff !important;
            box-shadow: 0 0 10px rgba(139, 92, 246, 0.5) !important;
        }
        div[data-testid="stColumn"] > div > div > div > button.stButton > button {
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
            border-radius: 100px !important;
            padding: 8px 16px !important;
            background: rgba(255, 255, 255, 0.03) !important;
            border: 1px solid var(--border-glass) !important;
            color: var(--text-sub) !important;
            font-weight: 500 !important;
        }
        div[data-testid="stColumn"] > div > div > div > button.stButton > button:hover {
            border-color: rgba(139, 92, 246, 0.5) !important;
            background: rgba(139, 92, 246, 0.1) !important;
            color: #fff !important;
            transform: translateY(-2px);
            box-shadow: 0 10px 20px -10px rgba(139, 92, 246, 0.4);
        }

        /* ── Input Elements ── */
        .stTextArea textarea, .stTextInput input, .stSelectbox > div > div {
            background: rgba(15, 23, 42, 0.6) !important;
            border: 1px solid var(--border-glass) !important;
            border-radius: 16px !important;
            color: #f1f5f9 !important;
            font-family: 'Inter', sans-serif !important;
            font-size: 1rem !important;
            padding: 0.8rem 1rem !important;
            transition: all 0.3s ease !important;
            box-shadow: inset 0 2px 4px rgba(0,0,0,0.1) !important;
        }
        .stTextArea textarea:focus, .stTextInput input:focus, .stSelectbox > div > div:focus {
            border-color: var(--primary) !important;
            box-shadow: 0 0 0 4px rgba(139, 92, 246, 0.15) !important;
            background: rgba(15, 23, 42, 0.9) !important;
        }
        
        /* ── Drop zone ── */
        [data-testid="stFileUploaderDropzone"], .drop-zone {
            background: rgba(15, 23, 42, 0.4) !important;
            border: 2px dashed rgba(139, 92, 246, 0.3) !important;
            border-radius: 20px !important;
            padding: 2.5rem !important;
            text-align: center;
            color: var(--text-sub);
            transition: all 0.3s ease !important;
            backdrop-filter: blur(10px);
        }
        [data-testid="stFileUploaderDropzone"]:hover, .drop-zone:hover {
            border-color: var(--primary) !important;
            background: rgba(139, 92, 246, 0.05) !important;
            transform: scale(1.01);
        }

        /* ── Generate Button (Pulsing Gradient) ── */
        div[data-testid="stHorizontalBlock"] > div:nth-child(2) > div > div > button {
            background: linear-gradient(135deg, var(--primary) 0%, var(--secondary) 100%) !important;
            color: white !important;
            border: none !important;
            border-radius: 100px !important;
            padding: 1rem 2rem !important;
            font-family: 'Outfit', sans-serif !important;
            font-weight: 700 !important;
            font-size: 1.1rem !important;
            letter-spacing: 0.03em !important;
            transition: all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1) !important;
            box-shadow: 0 10px 30px -10px rgba(236, 72, 153, 0.6) !important;
            position: relative;
            overflow: hidden;
        }
        div[data-testid="stHorizontalBlock"] > div:nth-child(2) > div > div > button::after {
            content: '';
            position: absolute;
            top: 0; left: -100%;
            width: 50%; height: 100%;
            background: linear-gradient(to right, transparent, rgba(255,255,255,0.3), transparent);
            transform: skewX(-20deg);
            animation: shine 3s infinite;
        }
        @keyframes shine {
            0% { left: -100%; }
            20% { left: 200%; }
            100% { left: 200%; }
        }
        div[data-testid="stHorizontalBlock"] > div:nth-child(2) > div > div > button:hover {
            transform: translateY(-3px) scale(1.02) !important;
            box-shadow: 0 15px 40px -10px rgba(139, 92, 246, 0.8) !important;
        }

        /* ── Result Cards ── */
        .variation-badge {
            position: absolute;
            top: 15px; left: 15px;
            padding: 6px 14px;
            background: rgba(15, 23, 42, 0.8);
            border: 1px solid rgba(255,255,255,0.1);
            border-radius: 100px;
            font-size: 0.8rem;
            font-family: 'Outfit', sans-serif;
            font-weight: 600;
            color: #f8fafc;
            backdrop-filter: blur(12px);
            z-index: 10;
            box-shadow: 0 4px 15px rgba(0,0,0,0.3);
        }
        div[data-testid="stImage"] img {
            border-radius: 16px;
            transition: transform 0.4s cubic-bezier(0.4, 0, 0.2, 1), box-shadow 0.4s ease;
            box-shadow: 0 10px 30px -10px rgba(0,0,0,0.5);
            border: 1px solid rgba(255,255,255,0.05);
        }
        div[data-testid="stImage"] img:hover {
            transform: scale(1.03) translateY(-5px);
            box-shadow: 0 20px 40px -10px rgba(139, 92, 246, 0.3);
            border-color: rgba(139, 92, 246, 0.4);
        }

        /* ── Sidebar ── */
        [data-testid="stSidebar"] {
            background: rgba(3, 7, 18, 0.95) !important;
            border-right: 1px solid var(--border-glass) !important;
        }
        .history-item {
            padding: 1rem;
            border-radius: 16px;
            border: 1px solid rgba(255,255,255,0.04);
            background: linear-gradient(180deg, rgba(30, 41, 59, 0.3) 0%, rgba(15, 23, 42, 0.5) 100%);
            margin-bottom: 0.8rem;
            transition: all 0.2s ease;
            position: relative;
            overflow: hidden;
        }
        .history-item:hover {
            background: rgba(139, 92, 246, 0.1);
            border-color: rgba(139, 92, 246, 0.3);
            transform: translateX(4px);
        }
        .history-time { font-family: 'Outfit', sans-serif; font-size: 0.75rem; color: var(--text-sub); font-weight: 600; }
        .history-prompt { font-size: 0.85rem; color: #e2e8f0; margin: 4px 0; line-height: 1.4; }
        .history-meta { font-size: 0.75rem; color: var(--primary); font-family: 'Outfit', sans-serif; font-weight: 500; }

        /* ── Tabs ── */
        .stTabs [data-baseweb="tab-list"] {
            background: rgba(15, 23, 42, 0.6) !important;
            border-radius: 14px !important;
            padding: 6px !important;
            border: 1px solid var(--border-glass) !important;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 10px !important;
            color: var(--text-sub) !important;
            font-family: 'Inter', sans-serif !important;
            font-weight: 500 !important;
        }
        .stTabs [aria-selected="true"] {
            background: var(--primary) !important;
            color: #fff !important;
            box-shadow: 0 4px 15px rgba(139, 92, 246, 0.3) !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# ── Backend helpers ─────────────────────────────────────────────────────────────

def backend_is_alive() -> bool:
    try:
        r = requests.get(f"{BACKEND_URL}/health", timeout=4)
        return r.status_code == 200
    except RequestException:
        return False


def asset_url(path: str) -> str:
    return urljoin(f"{BACKEND_URL.rstrip('/')}/", path.lstrip("/"))


def call_json_api(payload: dict) -> dict:
    r = requests.post(f"{BACKEND_URL}/generate-thumbnail", json=payload, timeout=240)
    r.raise_for_status()
    return r.json()


def call_upload_api(
    prompt: str,
    style: str,
    provider: str,
    thumbnail_text: str | None,
    sketch_bytes: bytes | None,
    sketch_name: str | None,
) -> dict:
    data: dict = {
        "prompt": prompt,
        "style": style,
        "provider": provider,
    }
    if thumbnail_text:
        data["thumbnail_text"] = thumbnail_text

    files: dict = {}
    if sketch_bytes:
        mime = "image/jpeg" if (sketch_name or "").lower().endswith(".jpg") else "image/png"
        files["sketch_image"] = (sketch_name or "sketch.png", sketch_bytes, mime)

    r = requests.post(
        f"{BACKEND_URL}/generate-thumbnail/upload",
        data=data,
        files=files if files else None,
        timeout=240,
    )
    r.raise_for_status()
    return r.json()


def fetch_image_bytes(url: str) -> bytes:
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    return r.content


def fmt_error(exc: Exception) -> str:
    if isinstance(exc, RequestsConnectionError):
        return (
            f"❌ Cannot reach the backend at `{BACKEND_URL}`. "
            "Start the FastAPI server: `uvicorn app.main:app --reload`"
        )
    if isinstance(exc, HTTPError) and exc.response is not None:
        try:
            detail = exc.response.json().get("detail", exc.response.text)
        except ValueError:
            detail = exc.response.text or "Unexpected backend error."
        return f"❌ Generation failed: {detail}"
    return f"❌ Generation failed: {exc}"


# ── Session state ───────────────────────────────────────────────────────────────

def init_session() -> None:
    if "history" not in st.session_state:
        st.session_state.history = []          # list of history dicts
    if "selected_style" not in st.session_state:
        st.session_state.selected_style = "social"


# ── Sidebar: History ────────────────────────────────────────────────────────────

def render_sidebar() -> None:
    with st.sidebar:
        st.markdown(
            "<div style='font-family:Archivo Black,sans-serif;font-size:1.2rem;"
            "color:#a5b4fc;padding:0.5rem 0 1rem'>🎨 ThumbAI Studio</div>",
            unsafe_allow_html=True,
        )
        st.markdown(
            "<div style='font-size:0.72rem;letter-spacing:0.1em;color:#475569;"
            "text-transform:uppercase;font-weight:600;margin-bottom:0.8rem'>"
            "Recent Generations</div>",
            unsafe_allow_html=True,
        )

        history = st.session_state.history
        if not history:
            st.markdown(
                "<div style='color:#475569;font-size:0.85rem;padding:0.5rem 0'>"
                "No generations yet. Create your first thumbnail! 🚀</div>",
                unsafe_allow_html=True,
            )
            return

        for entry in reversed(history[-MAX_HISTORY_SETS:]):
            imgs = entry.get("images", [])
            prompt_short = entry["prompt"][:55] + "…" if len(entry["prompt"]) > 55 else entry["prompt"]
            provider_icon = "🤗"
            st.markdown(
                f"""
                <div class="history-item">
                    <div class="history-time">{entry['time']} · {entry['style'].upper()}</div>
                    <div class="history-prompt">{prompt_short}</div>
                    <div class="history-meta">{provider_icon} {entry.get('provider_used','auto')} · {len(imgs)} images</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            # Show tiny previews
            if imgs:
                cols = st.columns(min(len(imgs), 3))
                for i, img_path in enumerate(imgs[:3]):
                    url = asset_url(img_path)
                    cols[i].image(url, use_container_width=True)

        st.markdown("---")
        if st.button("🗑️ Clear History", use_container_width=True):
            st.session_state.history = []
            st.rerun()


# ── Header ──────────────────────────────────────────────────────────────────────

def render_header(backend_ok: bool) -> None:
    status_color = "#22c55e" if backend_ok else "#ef4444"
    status_text = "Backend Online" if backend_ok else "Backend Offline"

    st.markdown(
        f"""
        <div class="thumb-header">
            <div class="thumb-title">ThumbAI Studio</div>
            <div class="thumb-subtitle">
                Generate three distinct, click-driving YouTube thumbnail variations powered by
                HuggingFace FLUX — each with a unique composition tailored exactly to your content.
            </div>
            <div>
                <span style="font-size:0.75rem;color:{status_color};padding:4px 10px;
                background:rgba(255,255,255,0.05);border-radius:100px;border:1px solid {status_color}40">
                ● {status_text}
                </span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ── Style chips ─────────────────────────────────────────────────────────────────

def render_style_chips() -> str:
    st.markdown(
        "<div class='section-label'>Visual Style</div>",
        unsafe_allow_html=True,
    )
    cols = st.columns(len(STYLE_OPTIONS))
    for i, style in enumerate(STYLE_OPTIONS):
        label = f"{STYLE_EMOJIS[style]} {style.capitalize()}"
        is_selected = st.session_state.selected_style == style
        if cols[i].button(
            label, 
            type="primary" if is_selected else "secondary", 
            key=f"style_chip_{style}", 
            use_container_width=True
        ):
            st.session_state.selected_style = style
            st.rerun()
    return st.session_state.selected_style








# ── Result display ──────────────────────────────────────────────────────────────

def render_results(
    images: list[str],
    warnings: list[str],
    provider_used: str,
    prompt_provider: str,
) -> None:
    # Meta bar
    provider_icon = "🤗"
    st.markdown(
        f"""
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:1.4rem;
        padding:0.75rem 1rem;background:rgba(34,197,94,0.08);border:1px solid rgba(34,197,94,0.2);
        border-radius:12px">
            <span style="color:#22c55e;font-size:1.1rem">✓</span>
            <span style="color:#86efac;font-size:0.85rem">
                <strong>{len(images)} thumbnail{"s" if len(images) > 1 else ""} generated</strong>
                · {provider_icon} Image: <code style="color:#67e8f9">{provider_used}</code>
                · Prompts: <code style="color:#a78bfa">{prompt_provider}</code>
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if warnings:
        for w in warnings:
            st.warning(f"⚠️ {w}")

    st.markdown(
        "<div style='font-size:0.72rem;letter-spacing:0.1em;color:#475569;"
        "text-transform:uppercase;font-weight:600;margin-bottom:1rem'>"
        "Generated Thumbnails</div>",
        unsafe_allow_html=True,
    )

    cols = st.columns(len(images))
    for i, img_path in enumerate(images):
        url = asset_url(img_path)
        label = VARIATION_LABELS[i] if i < len(VARIATION_LABELS) else f"Variation {i + 1}"
        col = cols[i]

        col.markdown(
            f"<div class='variation-badge'>{label}</div>",
            unsafe_allow_html=True,
        )
        col.image(url, use_container_width=True)

        filename = img_path.rsplit("/", 1)[-1] or f"thumbnail-{i + 1}.jpg"
        try:
            img_bytes = fetch_image_bytes(url)
            col.download_button(
                label=f"⬇ Download {label.split(' ', 1)[-1]}",
                data=img_bytes,
                file_name=filename,
                mime="image/jpeg",
                key=f"dl_{i}_{filename}",
                use_container_width=True,
            )
        except RequestException:
            col.caption("Download temporarily unavailable.")


# ── Main ────────────────────────────────────────────────────────────────────────

def main() -> None:
    st.set_page_config(
        page_title="ThumbAI Studio",
        page_icon="🎨",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_styles()
    init_session()

    backend_ok = backend_is_alive()
    render_sidebar()
    render_header(backend_ok)

    if not backend_ok:
        st.error(
            "**Backend is offline.** Start it with:\n\n"
            "```\nuvicorn app.main:app --host 127.0.0.1 --port 8000 --reload\n```"
        )

    # ── Input form ──────────────────────────────────────────────────────────────
    with st.container():
        # Prompt
        st.markdown(
            "<div class='section-label'>Thumbnail Idea</div>",
            unsafe_allow_html=True,
        )
        prompt = st.text_area(
            label="Prompt",
            height=120,
            placeholder=(
                "Examples:\n"
                "• I tested EVERY AI coding tool for 30 days — here's the truth\n"
                "• Secret bodybuilding technique that PROs hide from beginners\n"
                "• I quit my $200k job to travel — biggest mistake of my life?"
            ),
            label_visibility="collapsed",
            key="prompt_input",
        )

        # Style chips
        selected_style = render_style_chips()

        st.markdown(
            "<div class='section-label' style='margin-top:1rem'>Overlay Text (Optional)</div>",
            unsafe_allow_html=True,
        )
        overlay_text = st.text_input(
            label="Overlay text",
            placeholder="e.g.  SECRET REVEALED  •  INSANE TRICK  •  YOU WON'T BELIEVE THIS",
            max_chars=80,
            label_visibility="collapsed",
            key="overlay_text",
        )



    # ── Generate button ──────────────────────────────────────────────────────────
    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)

    _, btn_col, _ = st.columns([1, 2, 1])
    with btn_col:
        generate_clicked = st.button(
            "🎨 Generate Thumbnails",
            key="generate_btn",
            use_container_width=True,
            disabled=not backend_ok,
        )

    # ── Generation logic ─────────────────────────────────────────────────────────
    if not generate_clicked:
        # Show empty state hint
        if not st.session_state.history:
            st.markdown(
                """
                <div style="text-align:center;padding:3rem 1rem;color:#334155">
                    <div style="font-size:3rem;margin-bottom:1rem">🎬</div>
                    <div style="font-size:1.1rem;font-weight:600;color:#475569;margin-bottom:0.5rem">
                        Ready to create viral thumbnails
                    </div>
                    <div style="font-size:0.875rem">
                        Describe your video idea above, pick a style, then hit Generate.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        return

    # Validate
    if not prompt.strip():
        st.error("Please describe your thumbnail idea before generating.")
        return

    if not backend_ok:
        st.error("Backend is not reachable. Start the FastAPI server first.")
        return

    # Call API
    with st.spinner(f"🎨 Generating 3 thumbnail variations via **Fast Image Engine**…"):
        try:
            payload: dict = {
                "prompt": prompt.strip(),
                "style": selected_style,
                "provider": "huggingface",
            }
            if overlay_text.strip():
                payload["thumbnail_text"] = overlay_text.strip()
            result = call_json_api(payload)

        except Exception as exc:
            st.error(fmt_error(exc))
            return

    images = result.get("images", [])
    if not images:
        st.warning("The API returned no images. Try a clearer prompt or different provider.")
        return

    # Save to history
    st.session_state.history.append({
        "time": datetime.now().strftime("%H:%M"),
        "prompt": prompt.strip(),
        "style": selected_style,
        "provider_used": result.get("provider_used", "unknown"),
        "images": images,
    })

    # Render results
    st.markdown("---")
    st.markdown(
        "<div style='font-family:Archivo Black,sans-serif;font-size:1.5rem;"
        "color:#a5b4fc;margin-bottom:1rem'>✦ Your Thumbnails</div>",
        unsafe_allow_html=True,
    )
    render_results(
        images=images,
        warnings=result.get("warnings", []),
        provider_used=result.get("provider_used", "unknown"),
        prompt_provider=result.get("prompt_provider", "fallback"),
    )


if __name__ == "__main__":
    main()
