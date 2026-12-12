import base64
import io
import os
import re
import time
import wave
from concurrent.futures import ThreadPoolExecutor, as_completed

import streamlit as st
from google import genai
from pypdf import PdfReader

st.set_page_config(page_title="Gemini Hinglish Audiobook", page_icon="🎙️", layout="centered")

st.title("🎙️ Gemini Hinglish Audiobook App")
st.caption("Single-Speaker Natural Hinglish TTS — pure chapters aur PDFs ke liye.")

VOICES = {
    "Kore (Clear & Natural - Female)": "Kore",
    "Puck (Energetic & Friendly - Male)": "Puck",
    "Charon (Deep & Calm - Male)": "Charon",
    "Fenrir (Strong & Bold - Male)": "Fenrir",
    "Aoede (Warm & Smooth - Female)": "Aoede",
    "Zephyr (Bright & Crisp - Female)": "Zephyr",
    "Orus (Steady Teacher - Male)": "Orus",
    "Leda (Soft & Clear - Female)": "Leda",
}

STYLE_PRESETS = {
    "🎓 Indian Teacher (Best for Study Chapters)": (
        "clear, engaging, and natural Indian Hinglish teacher explaining a textbook chapter "
        "smoothly at a steady pace with natural pauses and crisp pronunciation of English terms"
    ),
    "🎧 Documentary / Podcast (Calm & Deep)": (
        "calm, warm, and authoritative documentary narrator speaking natural Hinglish "
        "like an Indian educational YouTube video with smooth flow"
    ),
    "⚡ Fast Exam Revision": (
        "brisk, clear, and energetic Indian Hinglish tutor doing quick exam revision "
        "at a slightly faster pace without slurring words"
    ),
    "📖 Friendly Storyteller": (
        "warm, conversational, and expressive Indian Hinglish storyteller explaining concepts "
        "like a friend with natural rhythm"
    ),
}

ROMAN_NUMERALS = {
    "I": "1", "II": "2", "III": "3", "IV": "4", "V": "5",
    "VI": "6", "VII": "7", "VIII": "8", "IX": "9", "X": "10",
    "XI": "11", "XII": "12",
}

ABBREVIATIONS = [
    (r"\bArt\.\s*", "Article "),
    (r"\bSec\.\s*", "Section "),
    (r"\bCh\.\s*", "Chapter "),
    (r"\bPg\.\s*", "Page "),
    (r"\bGovt\.\s*", "Government "),
    (r"\bConst\.\s*", "Constitution "),
    (r"\be\.g\.,?\s*", "for example, "),
    (r"\bi\.e\.,?\s*", "that is, "),
    (r"\betc\.", "et cetera"),
    (r"\bvs\.?\b", "versus"),
    (r"\bRs\.\s*", "Rupees "),
    (r"\bDr\.\s*", "Doctor "),
]

ROMAN_CONTEXT_PATTERN = re.compile(
    r"\b(Part|Chapter|Schedule|Volume|Unit|Phase|Section|Class|World War)\s+(XII|XI|IX|VIII|VII|VI|IV|V|III|II|X|I)\b",
    flags=re.IGNORECASE,
)


def get_saved_api_key() -> str:
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return str(st.secrets["GEMINI_API_KEY"]).strip()
    except Exception:
        pass
    return os.getenv("GEMINI_API_KEY", "").strip()


def reflow_pdf_text(pages_text: list[str]) -> str:
    joined = "\n\n".join(pages_text).replace("\r\n", "\n")
    joined = re.sub(r"([A-Za-z])-\s*\n\s*([a-z])", r"\1\2", joined)
    joined = re.sub(
        r"^\s*[-–—]?\s*(?:page\s*)?\d+\s*[-–—]?\s*$",
        "",
        joined,
        flags=re.IGNORECASE | re.MULTILINE,
    )

    merged: list[str] = []
    for raw_line in joined.split("\n"):
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if not line:
            if merged and merged[-1] != "":
                merged.append("")
            continue
        is_bullet = bool(re.match(r"^(?:\d+[\.\)]|[•▪➤\-*])\s+", line))
        if not merged or merged[-1] == "" or is_bullet:
            merged.append(line)
            continue
        prev = merged[-1]
        if prev[-1] in ".!?।:;" or (len(prev) < 55 and not prev.endswith(",") and line[0].isupper()):
            merged.append(line)
        else:
            merged[-1] = f"{prev} {line}"
    return "\n".join(merged).strip()


def clean_text_for_gemini(text: str) -> str:
    """Symbols (*, #, bullets, citations) saaf karta hai, par <short pause> jaise tags safe rakhta hai."""
    text = text.replace("\r\n", "\n")
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+|www\.\S+", "", text)
    text = re.sub(r"\[\d+\]", "", text)
    text = re.sub(r"^\s*[-=_*]{3,}\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"[*_`~#]+", "", text)
    text = re.sub(r"^\s*[>\-+]+\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[•▪➤→➔➡]+", " ", text)
    text = text.replace("->", ", ").replace("=>", ", ").replace("|", ", ")
    text = re.sub(r"[\U00010000-\U0010FFFF\u2600-\u27BF\uFE0F\u200D]", "", text)

    # Study notations clean karo
    text = re.sub(r"\b(Article|Section)\s+(\d+)\((\d+)\)\(([a-z])\)", r"\1 \2, clause \3, \4", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(Article|Section)\s+(\d+)\(([a-z0-9]+)\)", r"\1 \2, \3", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(1\d{3}|20\d{2})\s*[-–—]\s*(1\d{3}|20\d{2})\b", r"\1 to \2", text)
    text = ROMAN_CONTEXT_PATTERN.sub(
        lambda m: f"{m.group(1)} {ROMAN_NUMERALS[m.group(2).upper()]}", text
    )
    text = re.sub(r"(\d+)\s*%", r"\1 percent", text)
    text = re.sub(r"\s*&\s*", " and ", text)

    for pattern, replacement in ABBREVIATIONS:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

    # Headings ke baad halka pause
    fixed_lines = []
    for line in text.split("\n"):
        stripped = re.sub(r"[ \t]+", " ", line).strip()
        if not stripped:
            fixed_lines.append("")
            continue
        if stripped[-1] not in ".!?।,:;>":
            stripped += "."
        fixed_lines.append(stripped)

    text = "\n".join(fixed_lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def split_into_chunks(text: str, max_chars: int = 950) -> list[str]:
    """Lambe chapter ko safe ~950 character chunks mein baantta hai taaki Gemini TTS bina kate fast bole."""
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        sentences = re.split(r"(?<=[.!?।])\s+", para)
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence or not re.search(r"[A-Za-z0-9\u0900-\u097F]", sentence):
                continue

            if len(sentence) > max_chars:
                if current:
                    chunks.append(current.strip())
                    current = ""
                for i in range(0, len(sentence), max_chars):
                    part = sentence[i : i + max_chars].strip()
                    if part:
                        chunks.append(part)
            elif len(current) + len(sentence) + 1 <= max_chars:
                current = f"{current} {sentence}".strip()
            else:
                chunks.append(current.strip())
                current = sentence

        if current and len(current) > max_chars * 0.75:
            chunks.append(current.strip())
            current = ""

    if current.strip():
        chunks.append(current.strip())
    return chunks


def generate_single_chunk(
    client: genai.Client,
    text_chunk: str,
    voice_name: str,
    style_prompt: str,
    retries: int = 4,
) -> bytes:
    """Single-speaker Gemini 3.8 Flash TTS call with automatic retry."""
    for attempt in range(1, retries + 1):
        try:
            interaction = client.interactions.create(
                model="gemini-3.8-flash-tts",
                input=[
                    {
                        "type": "user_input",
                        "content": [
                            {
                                "type": "text",
                                "text": text_chunk,
                                "annotations": [
                                    {
                                        "type": "speech_metadata",
                                        "speaker": "Narrator",
                                        "style": style_prompt,
                                    }
                                ],
                            }
                        ],
                    }
                ],
                response_format={"type": "audio"},
                generation_config={
                    "speech_config": {
                        "speakers": [
                            {"speaker": "Narrator", "voice": voice_name},
                        ],
                    }
                },
            )
            audio_obj = getattr(interaction, "output_audio", None)
            data = getattr(audio_obj, "data", None) if audio_obj else None
            if not data:
                raise RuntimeError("Empty audio data from Gemini TTS.")
            return base64.b64decode(data) if isinstance(data, str) else bytes(data)
        except Exception as err:
            if attempt == retries:
                raise RuntimeError(f"Chunk fail hua: {err}") from err
            # Rate limit (429) ya temporary error par backoff wait
            wait_sec = 2.5 * attempt
            if "429" in str(err) or "quota" in str(err).lower() or "resource" in str(err).lower():
                wait_sec = 5.0 * attempt
            time.sleep(wait_sec)
    return b""


def stitch_wav_chunks(chunks: list[bytes], pause_ms: int = 250) -> bytes:
    """Saare WAV / PCM16 chunks ko bina break kiye ek clean single WAV file mein jodta hai."""
    pcm_parts: list[bytes] = []
    nchannels, sampwidth, framerate = 1, 2, 24000
    params_locked = False

    for chunk in chunks:
        if not chunk:
            continue
        if chunk[:4] == b"RIFF":
            with wave.open(io.BytesIO(chunk), "rb") as w:
                if not params_locked:
                    nchannels = w.getnchannels()
                    sampwidth = w.getsampwidth()
                    framerate = w.getframerate()
                    params_locked = True
                pcm_parts.append(w.readframes(w.getnframes()))
        else:
            pcm_parts.append(chunk)

    if not pcm_parts:
        return b""

    silence_frames = int(framerate * (pause_ms / 1000.0))
    silence_bytes = b"\x00" * (silence_frames * nchannels * sampwidth)
    combined_pcm = silence_bytes.join(pcm_parts)

    out_buf = io.BytesIO()
    with wave.open(out_buf, "wb") as out_wav:
        out_wav.setnchannels(nchannels)
        out_wav.setsampwidth(sampwidth)
        out_wav.setframerate(framerate)
        out_wav.writeframes(combined_pcm)
    return out_buf.getvalue()


# ==================== UI ====================
saved_key = get_saved_api_key()
if saved_key:
    api_key = saved_key
    st.caption("🔑 Gemini API Key connected (Secrets se auto-loaded)")
else:
    api_key = st.text_input(
        "🔑 Gemini API Key dalein:",
        type="password",
        placeholder="AIzaSy...",
        help="Bar-bar na dalna pade iske liye ise Streamlit Cloud -> Settings -> Secrets mein save kar dein.",
    )

input_mode = st.radio(
    "Input ka tarika chunein:",
    ["📝 Text paste karein", "📄 PDF / TXT file upload karein"],
    horizontal=True,
)

raw_text = ""
default_filename = "gemini_hinglish_audiobook"

if input_mode == "📝 Text paste karein":
    raw_text = st.text_area(
        "Yahan apna Hinglish / English text ya chapter paste karein:",
        height=200,
        placeholder="Jaise: Aaj hum Indian Constitution ke Fundamental Rights aur Article 19 ko deeply samjhenge...",
    )
else:
    uploaded_file = st.file_uploader("PDF ya TXT file chunein", type=["pdf", "txt"])
    if uploaded_file is not None:
        default_filename = re.sub(r"\.(pdf|txt)$", "", uploaded_file.name, flags=re.IGNORECASE)
        if uploaded_file.name.lower().endswith(".txt"):
            raw_text = uploaded_file.read().decode("utf-8", errors="ignore")
            st.success(f"TXT load ho gayi! ({len(raw_text.split())} words)")
        elif uploaded_file.name.lower().endswith(".pdf"):
            reader = PdfReader(uploaded_file)
            total_pages = len(reader.pages)
            if total_pages > 1:
                p1, p2 = st.columns(2)
                with p1:
                    start_page = st.number_input("Start Page:", 1, total_pages, 1)
                with p2:
                    end_page = st.number_input("End Page:", start_page, total_pages, min(total_pages, start_page + 9))
            else:
                start_page, end_page = 1, 1
            pages = [reader.pages[p].extract_text() or "" for p in range(start_page - 1, end_page)]
            raw_text = reflow_pdf_text(pages)
            st.success(f"PDF Pages {start_page}–{end_page} (of {total_pages}) load ho gaye!")

if raw_text.strip():
    wc = len(raw_text.split())
    est_chunks = max(1, len(split_into_chunks(clean_text_for_gemini(raw_text))))
    st.caption(f"📊 {wc:,} words • {est_chunks} smart parts • Lagbhag ~{max(1, round(wc / 150))} min audio")

col1, col2 = st.columns(2)
with col1:
    voice_label = st.selectbox("🎙️ Single Speaker Voice:", list(VOICES.keys()))
    selected_voice = VOICES[voice_label]
with col2:
    style_label = st.selectbox("🎭 Bolne ka Andaaz:", list(STYLE_PRESETS.keys()))


with st.expander("⚙️ Speed, Style & File Name Settings"):
    custom_style = st.text_area(
        "Delivery Style (chahein toh edit karein):",
        value=STYLE_PRESETS[style_label],
        height=70,
    )
    s1, s2 = st.columns(2)
    with s1:
        max_workers = st.slider(
            "⚡ Parallel Speed (Workers)",
            min_value=1,
            max_value=4,
            value=2,
            help="2 ya 3 sabse fast aur safe hai. Agar rate-limit error aaye toh 1 kar dein.",
        )
    with s2:
        chunk_size = st.slider(
            "✂️ Chunk Size (Characters)",
            min_value=500,
            max_value=1400,
            value=950,
            step=100,
            help="Chhota chunk zyada fast aur stable rehta hai.",
        )
    custom_filename = st.text_input("Audio file ka naam:", value=default_filename)

b1, b2 = st.columns([1, 2])
with b1:
    test_clicked = st.button("🎧 Quick Test", use_container_width=True)
with b2:
    full_clicked = st.button("🔊 Full Chapter Audio Banayein", type="primary", use_container_width=True)


def run_gemini_tts(text: str, is_preview: bool = False):
    if not api_key:
        st.error("Pehle apna Gemini API Key dalein (ya Streamlit Secrets mein save karein).")
        return

    cleaned = clean_text_for_gemini(text)
    chunks = split_into_chunks(cleaned, max_chars=chunk_size)
    if not chunks:
        st.warning("Bolne ke liye koi valid text nahi mila.")
        return

    if is_preview:
        chunks = [chunks[0][:300]]

    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    progress_bar = st.progress(0, text=f"Gemini TTS shuru ho raha hai (0/{len(chunks)} parts)...")
    results: list[bytes | None] = [None] * len(chunks)

    start_time = time.time()
    try:
        workers = 1 if len(chunks) == 1 else min(max_workers, len(chunks))
        with ThreadPoolExecutor(max_workers=workers) as executor:
            future_to_idx = {
                executor.submit(
                    generate_single_chunk, client, chunk, selected_voice, custom_style
                ): idx
                for idx, chunk in enumerate(chunks)
            }
            completed = 0
            for future in as_completed(future_to_idx):
                idx = future_to_idx[future]
                results[idx] = future.result()
                completed += 1
                progress_bar.progress(
                    completed / len(chunks),
                    text=f"⚡ Audio ban raha hai: {completed}/{len(chunks)} parts complete",
                )
    except Exception as err:
        progress_bar.empty()
        st.error(f"Gemini TTS Error: {err}")
        return

    progress_bar.empty()

    final_wav = stitch_wav_chunks([r for r in results if r])
    elapsed = time.time() - start_time
    size_mb = len(final_wav) / (1024 * 1024)

    clean_name = re.sub(r"[^A-Za-z0-9_\-]", "_", custom_filename.strip()) or "audiobook"
    st.session_state["audio_bytes"] = final_wav
    st.session_state["audio_filename"] = f"{clean_name}{'_test' if is_preview else ''}.wav"

    label = "Quick Test" if is_preview else "Full Chapter Audiobook"
    st.success(f"🎉 {label} taiyaar hai! ({size_mb:.2f} MB • {elapsed:.1f} sec mein bana)")


if test_clicked or full_clicked:
    if not raw_text.strip():
        st.warning("Kripya pehle kuch text paste karein ya PDF/TXT upload karein.")
    else:
        run_gemini_tts(raw_text, is_preview=test_clicked)

if "audio_bytes" in st.session_state:
    st.audio(st.session_state["audio_bytes"], format="audio/wav")
    st.download_button(
        label=f"⬇️ Download {st.session_state.get('audio_filename', 'audiobook.wav')}",
        data=st.session_state["audio_bytes"],
        file_name=st.session_state.get("audio_filename", "audiobook.wav"),
        mime="audio/wav",
        use_container_width=True,
    )
    
