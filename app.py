import asyncio
import re
import streamlit as st
import edge_tts
from pypdf import PdfReader

st.set_page_config(page_title="Hinglish & English TTS App", page_icon="🎙️", layout="centered")

st.title("🎙️ English & Hinglish Audiobook App")
st.caption("Apna text paste karein ya PDF/TXT chapter upload karke audio banayein.")

VOICES = {
    "Indian English / Roman Hinglish - Male (Prabhat)": "en-IN-PrabhatNeural",
    "Indian English / Roman Hinglish - Female (Neerja)": "en-IN-NeerjaNeural",
    "Hindi + English Mixed - Male (Madhur)": "hi-IN-MadhurNeural",
    "Hindi + English Mixed - Female (Swara)": "hi-IN-SwaraNeural",
    "US English - Male (Guy)": "en-US-GuyNeural",
    "US English - Female (Aria)": "en-US-AriaNeural",
}


def clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n")
    # Markdown links [text](url) me se sirf text rakho
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    # Horizontal lines (---, ***, ===) hatao
    text = re.sub(r"^\s*[-=_*]{3,}\s*$", "", text, flags=re.MULTILINE)
    # Markdown symbols (*, #, _, `, ~) hatao taaki "asterisk" na bole
    text = re.sub(r"[*_`~#]+", "", text)
    # Bullets aur arrows hatao
    text = re.sub(r"^\s*[>\-+]+\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[•▪➤→➔➡]+", " ", text)
    text = text.replace("->", " ")
    # Table ke bars (|) ko comma mein badlo
    text = text.replace("|", ", ")
    # Emojis hatao (Hindi aur English text bilkul safe rahega)
    text = re.sub(r"[\U00010000-\U0010FFFF\u2600-\u27BF\uFE0F\u200D]", "", text)
    # Extra spaces aur blank lines saaf karo
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def split_into_chunks(text: str, max_chars: int = 1500) -> list[str]:
    sentences = re.split(r"(?<=[.!?।\n])\s+", text)
    chunks, current = [], ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        if len(sentence) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            for i in range(0, len(sentence), max_chars):
                chunks.append(sentence[i : i + max_chars].strip())
        elif len(current) + len(sentence) + 1 <= max_chars:
            current += " " + sentence
        else:
            chunks.append(current.strip())
            current = sentence
    if current.strip():
        chunks.append(current.strip())
    return chunks


async def generate_chunk_audio(text: str, voice: str, rate: str, retries: int = 3) -> bytes:
    for attempt in range(1, retries + 1):
        try:
            communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
            audio_data = bytearray()
            async for msg in communicate.stream():
                if msg["type"] == "audio":
                    audio_data.extend(msg["data"])
            return bytes(audio_data)
        except Exception:
            if attempt == retries:
                raise
            await asyncio.sleep(2)
    return b""


input_mode = st.radio(
    "Input ka tarika chunein:",
    ["📝 Text paste karein", "📄 PDF / TXT file upload karein"],
    horizontal=True,
)

raw_text = ""
if input_mode == "📝 Text paste karein":
    raw_text = st.text_area(
        "Yahan apna text likhein ya paste karein:",
        height=200,
        placeholder="Jaise: Indian Constitution duniya ka sabse bada written constitution hai...",
    )
else:
    uploaded_file = st.file_uploader("PDF ya TXT file chunein", type=["pdf", "txt"])
    if uploaded_file is not None:
        if uploaded_file.name.endswith(".txt"):
            raw_text = uploaded_file.read().decode("utf-8", errors="ignore")
        elif uploaded_file.name.endswith(".pdf"):
            reader = PdfReader(uploaded_file)
            raw_text = "\n".join([page.extract_text() or "" for page in reader.pages])
        st.success(f"File load ho gayi! Kul {len(raw_text)} characters mile.")

col1, col2 = st.columns(2)
with col1:
    selected_voice_label = st.selectbox("Awaaz chunein:", list(VOICES.keys()))
    voice_code = VOICES[selected_voice_label]
with col2:
    speed = st.slider("Bolne ki speed (%)", min_value=-30, max_value=50, value=0, step=5)
    rate_str = f"+{speed}%" if speed >= 0 else f"{speed}%"

if st.button("🔊 Audio Banayein", type="primary", use_container_width=True):
    cleaned = clean_text(raw_text)
    if not cleaned:
        st.warning("Kripya pehle kuch text dalein ya file upload karein.")
    else:
        chunks = split_into_chunks(cleaned)
        progress_bar = st.progress(0, text="Audio taiyaar ho raha hai...")
        final_audio = bytearray()

        async def run_all():
            for idx, chunk in enumerate(chunks, start=1):
                chunk_bytes = await generate_chunk_audio(chunk, voice_code, rate_str)
                final_audio.extend(chunk_bytes)
                progress_bar.progress(idx / len(chunks), text=f"Process ho raha hai: {idx}/{len(chunks)} hisse")

        asyncio.run(run_all())
        progress_bar.empty()

        st.session_state["audio_bytes"] = bytes(final_audio)
        st.success("🎉 Audio taiyaar hai!")

if "audio_bytes" in st.session_state:
    st.audio(st.session_state["audio_bytes"], format="audio/mp3")
    st.download_button(
        label="⬇️ MP3 Download karein",
        data=st.session_state["audio_bytes"],
        file_name="audiobook.mp3",
        mime="audio/mp3",
        use_container_width=True,
    )
    
