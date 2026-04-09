"""
ThumbAI Studio — Streamlit Frontend v2.0
=========================================
Features:
  • Text prompt + style chips
  • Provider selector (Auto / Gemini / HuggingFace / Replicate)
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

PROVIDER_OPTIONS = {
    "auto": "⚡ Auto (Smart Fallback)",
    "gemini": "✨ Gemini (Google Imagen)",
    "huggingface": "🤗 HuggingFace (FLUX)",
    "replicate": "🔁 Replicate (SDXL)",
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
        @import url('https://fonts.googleapis.com/css2?family=Archivo+Black&family=Space+Grotesk:wght@300;400;500;600;700&display=swap');

        /* ── Base ── */
        .stApp {
            background:
                radial-gradient(ellipse at 0% 0%, rgba(99,102,241,0.15) 0%, transparent 50%),
                radial-gradient(ellipse at 100% 0%, rgba(139,92,246,0.12) 0%, transparent 45%),
                radial-gradient(ellipse at 50% 100%, rgba(6,182,212,0.08) 0%, transparent 50%),
                linear-gradient(180deg, #060b14 0%, #080d1a 50%, #0a1020 100%);
            color: #e8eaf6;
            font-family: 'Space Grotesk', sans-serif;
        }

        /* ── Main header ── */
        .thumb-header {
            padding: 2rem 2.4rem 1.6rem;
            border-radius: 24px;
            background: linear-gradient(135deg,
                rgba(15,20,40,0.95) 0%,
                rgba(20,28,55,0.90) 100%);
            border: 1px solid rgba(99,102,241,0.3);
            box-shadow:
                0 0 40px rgba(99,102,241,0.08),
                0 24px 60px rgba(0,0,0,0.5);
            margin-bottom: 1.8rem;
            position: relative;
            overflow: hidden;
        }
        .thumb-header::before {
            content: '';
            position: absolute;
            top: -60px; left: -60px;
            width: 220px; height: 220px;
            background: radial-gradient(circle, rgba(99,102,241,0.2), transparent 70%);
            pointer-events: none;
        }
        .thumb-title {
            font-family: 'Archivo Black', sans-serif;
            font-size: 2.6rem;
            line-height: 1.05;
            background: linear-gradient(135deg, #a5b4fc 0%, #818cf8 40%, #6366f1 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            background-clip: text;
            margin-bottom: 0.5rem;
        }
        .thumb-subtitle {
            color: #94a3b8;
            font-size: 1.05rem;
            line-height: 1.6;
            max-width: 56rem;
        }
        .thumb-badge {
            display: inline-block;
            padding: 4px 12px;
            background: rgba(99,102,241,0.2);
            border: 1px solid rgba(99,102,241,0.4);
            border-radius: 100px;
            font-size: 0.75rem;
            color: #a5b4fc;
            margin-top: 0.8rem;
            letter-spacing: 0.04em;
        }

        /* ── Section cards ── */
        .section-card {
            background: rgba(15,20,40,0.85);
            border: 1px solid rgba(255,255,255,0.07);
            border-radius: 18px;
            padding: 1.4rem 1.6rem;
            margin-bottom: 1.2rem;
            backdrop-filter: blur(12px);
        }
        .section-label {
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.1em;
            color: #64748b;
            text-transform: uppercase;
            margin-bottom: 0.8rem;
        }

        /* ── Style chips ── */
        .style-chips {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 0.4rem;
        }
        .chip {
            padding: 6px 16px;
            border-radius: 100px;
            border: 1px solid rgba(255,255,255,0.12);
            background: rgba(255,255,255,0.04);
            color: #94a3b8;
            font-size: 0.82rem;
            cursor: pointer;
            transition: all 0.2s ease;
        }
        .chip:hover { background: rgba(99,102,241,0.15); border-color: rgba(99,102,241,0.4); color: #a5b4fc; }
        .chip.active {
            background: linear-gradient(135deg, rgba(99,102,241,0.35), rgba(139,92,246,0.35));
            border-color: rgba(99,102,241,0.7);
            color: #c7d2fe;
            box-shadow: 0 0 12px rgba(99,102,241,0.2);
        }

        /* ── Provider pills ── */
        .provider-grid {
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 8px;
        }
        .provider-pill {
            padding: 10px 14px;
            border-radius: 12px;
            border: 1px solid rgba(255,255,255,0.08);
            background: rgba(255,255,255,0.03);
            color: #94a3b8;
            font-size: 0.82rem;
            text-align: center;
            cursor: pointer;
        }
        .provider-pill.active {
            background: rgba(6,182,212,0.15);
            border-color: rgba(6,182,212,0.5);
            color: #67e8f9;
        }

        /* ── Drop zone ── */
        .drop-zone {
            border: 2px dashed rgba(99,102,241,0.35);
            border-radius: 16px;
            padding: 2rem;
            text-align: center;
            color: #64748b;
            font-size: 0.9rem;
            background: rgba(99,102,241,0.04);
            transition: all 0.3s ease;
        }
        .drop-zone:hover {
            border-color: rgba(99,102,241,0.6);
            background: rgba(99,102,241,0.08);
            color: #94a3b8;
        }
        .drop-zone-icon { font-size: 2rem; margin-bottom: 0.5rem; }

        /* ── Result cards ── */
        .result-card {
            position: relative;
            border-radius: 16px;
            overflow: hidden;
            border: 1px solid rgba(255,255,255,0.08);
            background: rgba(15,20,40,0.9);
            transition: transform 0.25s ease, box-shadow 0.25s ease;
        }
        .result-card:hover {
            transform: translateY(-4px);
            box-shadow: 0 20px 50px rgba(0,0,0,0.6), 0 0 30px rgba(99,102,241,0.15);
        }
        .variation-badge {
            position: absolute;
            top: 10px; left: 10px;
            padding: 4px 10px;
            background: rgba(0,0,0,0.75);
            border: 1px solid rgba(255,255,255,0.15);
            border-radius: 100px;
            font-size: 0.72rem;
            color: #e2e8f0;
            backdrop-filter: blur(8px);
            z-index: 10;
        }

        /* ── Generate button ── */
        .stButton > button {
            background: linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%) !important;
            color: white !important;
            border: none !important;
            border-radius: 14px !important;
            padding: 0.85rem 2rem !important;
            font-family: 'Space Grotesk', sans-serif !important;
            font-weight: 700 !important;
            font-size: 1rem !important;
            letter-spacing: 0.02em !important;
            transition: all 0.2s ease !important;
            box-shadow: 0 4px 20px rgba(99,102,241,0.35) !important;
            width: 100% !important;
        }
        .stButton > button:hover {
            transform: translateY(-2px) !important;
            box-shadow: 0 8px 30px rgba(99,102,241,0.5) !important;
        }

        /* ── Text inputs ── */
        .stTextArea textarea, .stTextInput input {
            background: rgba(255,255,255,0.04) !important;
            border: 1px solid rgba(255,255,255,0.10) !important;
            border-radius: 12px !important;
            color: #e8eaf6 !important;
            font-family: 'Space Grotesk', sans-serif !important;
        }
        .stTextArea textarea:focus, .stTextInput input:focus {
            border-color: rgba(99,102,241,0.6) !important;
            box-shadow: 0 0 0 3px rgba(99,102,241,0.15) !important;
        }

        /* ── Tabs ── */
        .stTabs [data-baseweb="tab-list"] {
            background: rgba(15,20,40,0.85) !important;
            border-radius: 12px !important;
            padding: 4px !important;
            gap: 4px !important;
            border: 1px solid rgba(255,255,255,0.07) !important;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 8px !important;
            color: #64748b !important;
        }
        .stTabs [aria-selected="true"] {
            background: rgba(99,102,241,0.25) !important;
            color: #a5b4fc !important;
        }

        /* ── Selectbox ── */
        .stSelectbox > div > div {
            background: rgba(255,255,255,0.04) !important;
            border: 1px solid rgba(255,255,255,0.10) !important;
            border-radius: 12px !important;
            color: #e8eaf6 !important;
        }

        /* ── Sidebar ── */
        [data-testid="stSidebar"] {
            background: rgba(6,9,20,0.95) !important;
            border-right: 1px solid rgba(255,255,255,0.06) !important;
        }
        .history-item {
            padding: 0.7rem 0.8rem;
            border-radius: 12px;
            border: 1px solid rgba(255,255,255,0.06);
            background: rgba(255,255,255,0.03);
            margin-bottom: 0.6rem;
            cursor: pointer;
            transition: all 0.2s ease;
        }
        .history-item:hover {
            background: rgba(99,102,241,0.12);
            border-color: rgba(99,102,241,0.3);
        }
        .history-time { font-size: 0.68rem; color: #475569; margin-bottom: 2px; }
        .history-prompt { font-size: 0.8rem; color: #94a3b8; }
        .history-meta { font-size: 0.7rem; color: #6366f1; margin-top: 2px; }

        /* ── Alerts ── */
        .stAlert { border-radius: 12px !important; }

        /* ── Spinner ── */
        .stSpinner { color: #6366f1 !important; }

        /* ── Dividers ── */
        hr { border-color: rgba(255,255,255,0.06) !important; }

        /* ── File uploader ── */
        [data-testid="stFileUploaderDropzone"] {
            background: rgba(99,102,241,0.05) !important;
            border: 2px dashed rgba(99,102,241,0.35) !important;
            border-radius: 16px !important;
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
    if "selected_provider" not in st.session_state:
        st.session_state.selected_provider = "auto"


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
            provider_icon = {"gemini": "✨", "huggingface": "🤗", "replicate": "🔁"}.get(
                entry.get("provider_used", ""), "⚡"
            )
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
                Gemini Imagen, HuggingFace FLUX, and Replicate SDXL — each with a unique
                composition tailored exactly to your content.
            </div>
            <div>
                <span class="thumb-badge">✦ Gemini 2.0 &nbsp;·&nbsp; FLUX.1 &nbsp;·&nbsp; SDXL</span>
                &nbsp;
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
        if cols[i].button(label, key=f"style_chip_{style}", use_container_width=True):
            st.session_state.selected_style = style
    return st.session_state.selected_style


# ── Provider selector ───────────────────────────────────────────────────────────

def render_provider_selector() -> str:
    st.markdown(
        "<div class='section-label' style='margin-top:1rem'>Image Provider</div>",
        unsafe_allow_html=True,
    )
    provider = st.selectbox(
        label="Provider",
        options=list(PROVIDER_OPTIONS.keys()),
        format_func=lambda k: PROVIDER_OPTIONS[k],
        index=list(PROVIDER_OPTIONS.keys()).index(st.session_state.selected_provider),
        label_visibility="collapsed",
        key="provider_select",
    )
    st.session_state.selected_provider = provider
    return provider


# ── Sketch / camera input ───────────────────────────────────────────────────────

def render_sketch_input() -> tuple[bytes | None, str | None]:
    """Returns (image_bytes, filename) or (None, None)."""
    upload_tab, camera_tab = st.tabs(["📁 Upload Sketch / Photo", "📷 Camera Capture"])

    sketch_bytes: bytes | None = None
    sketch_name: str | None = None

    with upload_tab:
        st.markdown(
            """
            <div class="drop-zone">
                <div class="drop-zone-icon">🖼️</div>
                <strong>Drag & drop your sketch or reference photo here</strong><br>
                <span style="font-size:0.8rem">PNG, JPG, JPEG · Max 8 MB · Optional</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        uploaded = st.file_uploader(
            label="Upload sketch or reference image",
            type=["png", "jpg", "jpeg", "webp"],
            accept_multiple_files=False,
            label_visibility="collapsed",
            key="sketch_uploader",
        )
        if uploaded is not None:
            sketch_bytes = uploaded.read()
            sketch_name = uploaded.name
            st.image(
                sketch_bytes,
                caption=f"✅ Reference loaded: {uploaded.name}",
                use_container_width=True,
            )

    with camera_tab:
        st.markdown(
            "<p style='color:#64748b;font-size:0.875rem;margin-bottom:0.5rem'>"
            "📸 Take a photo with your webcam or phone camera to use as a composition reference.</p>",
            unsafe_allow_html=True,
        )
        camera_image = st.camera_input(
            label="Capture reference photo",
            label_visibility="collapsed",
            key="camera_capture",
        )
        if camera_image is not None and sketch_bytes is None:
            sketch_bytes = camera_image.read()
            sketch_name = "camera_capture.jpg"
            st.success("✅ Photo captured! It will guide the thumbnail composition.")

    return sketch_bytes, sketch_name


# ── Result display ──────────────────────────────────────────────────────────────

def render_results(
    images: list[str],
    warnings: list[str],
    provider_used: str,
    prompt_provider: str,
) -> None:
    # Meta bar
    provider_icon = {"gemini": "✨", "huggingface": "🤗", "replicate": "🔁"}.get(provider_used, "⚡")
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

        # Two columns: provider + overlay text
        col_a, col_b = st.columns([1, 1])
        with col_a:
            selected_provider = render_provider_selector()
        with col_b:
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

    # ── Sketch / camera section ──────────────────────────────────────────────────
    with st.expander("🖼️ Add Sketch or Photo Reference (optional)", expanded=False):
        st.markdown(
            "<p style='color:#64748b;font-size:0.88rem;margin-bottom:1rem'>"
            "Upload a sketch, wireframe, or reference photo to guide the thumbnail's "
            "composition, pose, and visual style. The AI will preserve your intent while "
            "enhancing realism and cinematic quality.</p>",
            unsafe_allow_html=True,
        )
        sketch_bytes, sketch_name = render_sketch_input()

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
                        Describe your video idea above, pick a style and provider, then hit Generate.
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
    with st.spinner(f"🎨 Generating 3 thumbnail variations via **{selected_provider}**…"):
        try:
            if sketch_bytes:
                result = call_upload_api(
                    prompt=prompt.strip(),
                    style=selected_style,
                    provider=selected_provider,
                    thumbnail_text=overlay_text.strip() or None,
                    sketch_bytes=sketch_bytes,
                    sketch_name=sketch_name,
                )
            else:
                payload: dict = {
                    "prompt": prompt.strip(),
                    "style": selected_style,
                    "provider": selected_provider,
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
