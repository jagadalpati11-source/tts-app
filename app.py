import asyncio
import re
import streamlit as st
import edge_tts
from pypdf import PdfReader

st.set_page_config(page_title="Pro Hinglish Audiobook App", page_icon="🎙️", layout="centered")

st.title("🎙️ Pro Hinglish & English Audiobook App")
st.caption("Natural Indian Teacher/Podcast style mein apne chapters ko MP3 audiobook banayein.")

VOICES = {
    "🔥 Best for Hinglish - Male (Madhur)": "hi-IN-MadhurNeural",
    "🔥 Best for Hinglish - Female (Swara)": "hi-IN-SwaraNeural",
    "Indian English - Male (Prabhat)": "en-IN-PrabhatNeural",
    "Indian English - Female (Neerja)": "en-IN-NeerjaNeural",
    "US English - Male (Guy)": "en-US-GuyNeural",
    "US English - Female (Aria)": "en-US-AriaNeural",
}

PRESETS = {
    "🎓 Teacher Mode (Balanced & Clear)": {"speed": 5, "pitch": 0},
    "⚡ Fast Revision Mode": {"speed": 18, "pitch": 0},
    "🎧 Deep Calm Podcast": {"speed": 0, "pitch": -2},
    "🐢 Slow & Detailed": {"speed": -10, "pitch": 0},
}

# Phrase rules pehle apply honge (ambiguous words jaise 'is', 'do', 'bare', 'log' ko safe rakhne ke liye)
HINGLISH_PHRASES = {
    "ke baare mein": "के बारे में",
    "ke bare mein": "के बारे में",
    "ke baare me": "के बारे में",
    "ke bare me": "के बारे में",
    "is tarah": "इस तरह",
    "us tarah": "उस तरह",
    "kis tarah": "किस तरह",
    "jis tarah": "जिस तरह",
    "is baat": "इस बात",
    "us samay": "उस समय",
    "us waqt": "उस वक़्त",
    "us dauran": "उस दौरान",
    "is dauran": "इस दौरान",
    "is desh": "इस देश",
    "is wajah": "इस वजह",
    "is karan": "इस कारण",
    "is kaaran": "इस कारण",
    "do tarah": "दो तरह",
    "do baatein": "दो बातें",
    "do hisson": "दो हिस्सों",
    "ye log": "ये लोग",
    "wo log": "वो लोग",
    "sab log": "सब लोग",
    "kuch log": "कुछ लोग",
    "bahut log": "बहुत लोग",
    "ek hi": "एक ही",
    "aise hi": "ऐसे ही",
    "waise hi": "वैसे ही",
    "jaise hi": "जैसे ही",
    "wahan hi": "वहाँ ही",
    "yahin par": "यहीं पर",
    "wahin par": "वहीं पर",
    "mat karo": "मत करो",
    "mat bhulo": "मत भूलो",
    "mat bhulna": "मत भूलना",
    "main aapko": "मैं आपको",
    "main batata": "मैं बताता",
    "main samjhata": "मैं समझाता",
    "toh phir": "तो फिर",
    "toh fir": "तो फिर",
    "ab hum": "अब हम",
    "aaj hum": "आज हम",
    "chaliye shuru": "चलिए शुरू",
}

# Safe Roman Hinglish -> Devanagari dictionary (English words jaise 'in', 'is', 'the', 'to', 'or', 'me', 'main' skip kiye gaye hain)
HINGLISH_WORDS = {
    # Connectors & Grammar
    "hai": "है", "hain": "हैं", "tha": "था", "thi": "थी", "thin": "थीं",
    "mein": "में", "aur": "और", "lekin": "लेकिन", "magar": "मगर", "parantu": "परंतु",
    "kyunki": "क्योंकि", "kyonki": "क्योंकि", "isliye": "इसलिए", "matlab": "मतलब",
    "yaani": "यानी", "yani": "यानी", "toh": "तो", "bhi": "भी", "nahi": "नहीं", "nahin": "नहीं",
    "ka": "का", "ki": "की", "ke": "के", "ko": "को", "se": "से", "ne": "ने", "par": "पर", "pe": "पे",
    "tak": "तक", "ya": "या", "na": "ना", "agar": "अगर", "yadi": "यदि", "jab": "जब", "tab": "तब",
    "kab": "कब", "ab": "अब", "abhi": "अभी", "kabhi": "कभी", "tabhi": "तभी", "sabhi": "सभी",
    "phir": "फिर", "fir": "फिर", "sirf": "सिर्फ", "keval": "केवल", "bas": "बस",
    "bilkul": "बिल्कुल", "kaafi": "काफ़ी", "kafi": "काफ़ी", "bahut": "बहुत", "bohot": "बहुत",
    "zyada": "ज़्यादा", "jyada": "ज़्यादा", "thoda": "थोड़ा", "thodi": "थोड़ी", "thode": "थोड़े",
    "jaise": "जैसे", "jaisa": "जैसा", "jaisi": "जैसी", "waise": "वैसे", "waisa": "वैसा",
    "aise": "ऐसे", "aisa": "ऐसा", "aisi": "ऐसी", "kaise": "कैसे", "kaisa": "कैसा", "kaisi": "कैसी",
    "kya": "क्या", "kyu": "क्यों", "kyun": "क्यों", "kyon": "क्यों",
    "kahan": "कहाँ", "yahan": "यहाँ", "wahan": "वहाँ", "jahan": "जहाँ",
    "yahin": "यहीं", "wahin": "वहीं", "kahin": "कहीं",
    # Pronouns
    "hum": "हम", "aap": "आप", "tum": "तुम", "ye": "ये", "yeh": "यह", "wo": "वो", "woh": "वह",
    "jo": "जो", "jis": "जिस", "kis": "किस", "koi": "कोई", "kuch": "कुछ", "sab": "सब", "har": "हर",
    "khud": "खुद", "swayam": "स्वयं", "apna": "अपना", "apni": "अपनी", "apne": "अपने",
    "hamara": "हमारा", "hamari": "हमारी", "hamare": "हमारे",
    "humara": "हमारा", "humari": "हमारी", "humare": "हमारे",
    "aapka": "आपका", "aapki": "आपकी", "aapke": "आपके",
    "tumhara": "तुम्हारा", "tumhari": "तुम्हारी", "tumhare": "तुम्हारे",
    "iska": "इसका", "iski": "इसकी", "iske": "इसके", "isko": "इसको", "ise": "इसे", "isme": "इसमें", "ismein": "इसमें",
    "uska": "उसका", "uski": "उसकी", "uske": "उसके", "usko": "उसको", "use": "उसे", "usme": "उसमें", "usmein": "उसमें",
    "unka": "उनका", "unki": "उनकी", "unke": "उनके", "unko": "उनको", "unhe": "उन्हें", "unhein": "उन्हें",
    "inka": "इनका", "inki": "इनकी", "inke": "इनके", "inko": "इनको", "inhe": "इन्हें", "inhein": "इन्हें",
    "jiska": "जिसका", "jiski": "जिसकी", "jiske": "जिसके", "jisko": "जिसको", "jise": "जिसे", "jisme": "जिसमें", "jismein": "जिसमें",
    "kiska": "किसका", "kiski": "किसकी", "kiske": "किसके", "kisko": "किसको", "kise": "किसे",
    "hume": "हमें", "humein": "हमें", "humko": "हमको", "aapko": "आपको", "mujhe": "मुझे", "tumhe": "तुम्हें",
    "humne": "हमने", "aapne": "आपने", "maine": "मैंने", "usne": "उसने", "isne": "इसने", "kisne": "किसने",
    "unhone": "उन्होंने", "inhone": "इन्होंने", "jinhone": "जिन्होंने",
    # Verbs
    "ho": "हो", "hota": "होता", "hoti": "होती", "hote": "होते",
    "hoga": "होगा", "hogi": "होगी", "honge": "होंगे",
    "hua": "हुआ", "hui": "हुई", "hue": "हुए", "hona": "होना", "hone": "होने", "hokar": "होकर",
    "raha": "रहा", "rahi": "रही", "rahe": "रहे", "rehna": "रहना", "rehta": "रहता", "rehti": "रहती", "rehte": "रहते",
    "kar": "कर", "karna": "करना", "karni": "करनी", "karne": "करने", "karke": "करके",
    "karta": "करता", "karti": "करती", "karte": "करते", "kiya": "किया", "kiye": "किए",
    "karo": "करो", "karein": "करें", "karenge": "करेंगे", "karega": "करेगा", "karegi": "करेगी", "kijiye": "कीजिए",
    "sakta": "सकता", "sakti": "सकती", "sakte": "सकते", "sake": "सके", "saken": "सकें",
    "chahiye": "चाहिए", "padta": "पड़ता", "padti": "पड़ती", "padte": "पड़ते", "pada": "पड़ा", "padi": "पड़ी", "pade": "पड़े",
    "padhna": "पढ़ना", "padhte": "पढ़ते", "padhenge": "पढ़ेंगे", "padha": "पढ़ा", "padhiye": "पढ़िए", "padhkar": "पढ़कर",
    "samajh": "समझ", "samajhna": "समझना", "samajhte": "समझते", "samjho": "समझो", "samjhe": "समझे",
    "samjha": "समझा", "samjhenge": "समझेंगे", "samajhiye": "समझिए", "samajhkar": "समझकर", "samjhana": "समझाना",
    "dekha": "देखा", "dekho": "देखो", "dekhte": "देखते", "dekhna": "देखना", "dekhiye": "देखिए", "dekhein": "देखें", "dekhkar": "देखकर",
    "bata": "बता", "bataya": "बताया", "batate": "बताते", "batana": "बताना", "bataiye": "बताइए", "batayein": "बताएँ", "batata": "बताता",
    "bolna": "बोलना", "bolte": "बोलते", "bola": "बोला", "boli": "बोली", "bole": "बोले",
    "sunna": "सुनना", "sunte": "सुनते", "suna": "सुना", "suniye": "सुनिए", "sunkar": "सुनकर",
    "dena": "देना", "deta": "देता", "deti": "देती", "dete": "देते", "diya": "दिया", "diye": "दिए", "dijiye": "दीजिए", "dekar": "देकर",
    "lena": "लेना", "leta": "लेता", "leti": "लेती", "lete": "लेते", "liya": "लिया", "liye": "लिए", "lijiye": "लीजिए", "lekar": "लेकर",
    "aana": "आना", "aata": "आता", "aati": "आती", "aate": "आते", "aaya": "आया", "aayi": "आई", "aaye": "आए", "aaiye": "आइए", "aakar": "आकर",
    "jaana": "जाना", "jana": "जाना", "jaata": "जाता", "jaati": "जाती", "jaate": "जाते",
    "jata": "जाता", "jati": "जाती", "jate": "जाते", "gaya": "गया", "gayi": "गई", "gaye": "गए", "jakar": "जाकर", "jaakar": "जाकर",
    "milta": "मिलता", "milti": "मिलती", "milte": "मिलते", "mila": "मिला", "mili": "मिली", "milkar": "मिलकर",
    "banta": "बनता", "banti": "बनती", "bante": "बनते", "bana": "बना", "bani": "बनी",
    "banaya": "बनाया", "banayi": "बनाई", "banaye": "बनाए", "banane": "बनाने", "banakar": "बनाकर",
    "lagta": "लगता", "lagti": "लगती", "lagte": "लगते", "laga": "लगा", "lagi": "लगी", "lage": "लगे",
    "rakhna": "रखना", "rakhta": "रखता", "rakhti": "रखती", "rakhte": "रखते", "rakha": "रखा", "rakhi": "रखी", "rakhe": "रखे", "rakhein": "रखें",
    "chalna": "चलना", "chalta": "चलता", "chalti": "चलती", "chalte": "चलते", "chala": "चला", "chali": "चली", "chale": "चले", "chaliye": "चलिए",
    "kehna": "कहना", "kehta": "कहता", "kehti": "कहती", "kehte": "कहते", "kaha": "कहा", "kahi": "कही",
    "maana": "माना", "maante": "मानते", "jaanna": "जानना", "jaante": "जानते", "jaanta": "जानता",
    "shuru": "शुरू", "khatam": "खत्म", "khatm": "खत्म", "seekhna": "सीखना", "sikhna": "सीखना", "seekha": "सीखा",
    "wala": "वाला", "wali": "वाली", "wale": "वाले",
    # Adjectives, Time & Everyday Words
    "ek": "एक", "dono": "दोनों", "teeno": "तीनों", "saare": "सारे", "sara": "सारा", "sari": "सारी",
    "poora": "पूरा", "pura": "पूरा", "puri": "पूरी", "pure": "पूरे", "sabse": "सबसे",
    "accha": "अच्छा", "achha": "अच्छा", "acchi": "अच्छी", "achhi": "अच्छी", "acche": "अच्छे", "achhe": "अच्छे",
    "bura": "बुरा", "buri": "बुरी", "bure": "बुरे",
    "bada": "बड़ा", "badi": "बड़ी", "bade": "बड़े",
    "chhota": "छोटा", "chota": "छोटा", "chhoti": "छोटी", "choti": "छोटी", "chhote": "छोटे", "chote": "छोटे",
    "naya": "नया", "nayi": "नई", "naye": "नए", "purana": "पुराना", "purani": "पुरानी", "purane": "पुराने",
    "pehla": "पहला", "pehli": "पहली", "pehle": "पहले",
    "doosra": "दूसरा", "dusra": "दूसरा", "doosri": "दूसरी", "dusri": "दूसरी", "doosre": "दूसरे", "dusre": "दूसरे",
    "teesra": "तीसरा", "tisra": "तीसरा", "aakhri": "आखिरी", "aakhiri": "आखिरी", "baaki": "बाकी", "baki": "बाकी",
    "zaroori": "ज़रूरी", "jaroori": "ज़रूरी", "zaruri": "ज़रूरी", "jaruri": "ज़रूरी",
    "aasaan": "आसान", "asan": "आसान", "mushkil": "मुश्किल", "kathin": "कठिन",
    "alag": "अलग", "saath": "साथ", "sath": "साथ", "bina": "बिना",
    "andar": "अंदर", "bahar": "बाहर", "upar": "ऊपर", "niche": "नीचे", "neeche": "नीचे",
    "aage": "आगे", "peeche": "पीछे", "piche": "पीछे", "beech": "बीच", "paas": "पास", "door": "दूर",
    "samne": "सामने", "saamne": "सामने", "taraf": "तरफ", "tarah": "तरह", "baad": "बाद",
    "wajah": "वजह", "vajah": "वजह", "karan": "कारण", "kaaran": "कारण",
    "aaj": "आज", "kal": "कल", "samay": "समय", "waqt": "वक़्त", "vaqt": "वक़्त",
    "din": "दिन", "raat": "रात", "saal": "साल", "mahina": "महीना", "logon": "लोगों",
    "baat": "बात", "baatein": "बातें", "kaam": "काम", "naam": "नाम", "dhyan": "ध्यान", "yaad": "याद",
    "soch": "सोच", "vichar": "विचार", "vichaar": "विचार", "sawal": "सवाल", "sawaal": "सवाल",
    "jawab": "जवाब", "jawaab": "जवाब", "udaharan": "उदाहरण", "misal": "मिसाल", "arth": "अर्थ",
    # Study / Polity / History / Geography Terms
    "duniya": "दुनिया", "desh": "देश", "bharat": "भारत", "bharatiya": "भारतीय", "bhartiya": "भारतीय",
    "rajya": "राज्य", "sarkar": "सरकार", "sarkaar": "सरकार", "samvidhan": "संविधान",
    "kanoon": "कानून", "kanun": "कानून", "adhikar": "अधिकार", "adhikaar": "अधिकार", "kartavya": "कर्तव्य",
    "nyay": "न्याय", "nyaypalika": "न्यायपालिका", "vidhayika": "विधायिका", "karyapalika": "कार्यपालिका",
    "sansad": "संसद", "loktantra": "लोकतंत्र", "ganatantra": "गणतंत्र",
    "aazadi": "आज़ादी", "azadi": "आज़ादी", "swatantrata": "स्वतंत्रता", "samanta": "समानता", "bandhutva": "बंधुत्व",
    "dharma": "धर्म", "dharm": "धर्म", "jaati": "जाति", "samaaj": "समाज", "samaj": "समाज",
    "arthvyavastha": "अर्थव्यवस्था", "rajneeti": "राजनीति", "rajniti": "राजनीति",
    "itihaas": "इतिहास", "itihas": "इतिहास", "bhugol": "भूगोल", "vigyan": "विज्ञान",
    "shakti": "शक्ति", "taqat": "ताक़त", "takat": "ताक़त", "niyam": "नियम", "siddhant": "सिद्धांत",
    "uddeshya": "उद्देश्य", "mahatva": "महत्व", "prabhav": "प्रभाव", "parinam": "परिणाम", "parinaam": "परिणाम",
    "vikas": "विकास", "vikaas": "विकास", "badlav": "बदलाव", "badlaav": "बदलाव",
    "chunaav": "चुनाव", "chunav": "चुनाव", "matdaan": "मतदान", "nagrik": "नागरिक", "naagrik": "नागरिक",
    "janta": "जनता", "janata": "जनता", "neta": "नेता", "mantri": "मंत्री",
    "pradhanmantri": "प्रधानमंत्री", "rashtrapati": "राष्ट्रपति", "mukhyamantri": "मुख्यमंत्री", "rajyapal": "राज्यपाल",
    "vidhan": "विधान", "sabha": "सभा", "parishad": "परिषद", "panchayat": "पंचायत",
    "shasan": "शासन", "prashasan": "प्रशासन", "vyavastha": "व्यवस्था", "sangh": "संघ", "kendra": "केंद्र",
    "kshetra": "क्षेत्र", "seema": "सीमा", "yuddha": "युद्ध", "yuddh": "युद्ध", "shanti": "शांति",
    "kranti": "क्रांति", "andolan": "आंदोलन", "aandolan": "आंदोलन", "sangharsh": "संघर्ष",
    "samjhauta": "समझौता", "sandhi": "संधि", "raja": "राजा", "samrat": "सम्राट", "vansh": "वंश",
    "samrajya": "साम्राज्य", "gulami": "गुलामी", "angrez": "अंग्रेज़", "angrezi": "अंग्रेज़ी",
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
    (r"\bMr\.\s*", "Mister "),
    (r"\bMrs\.\s*", "Missus "),
    (r"\bProf\.\s*", "Professor "),
]

HINGLISH_PHRASE_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in sorted(HINGLISH_PHRASES, key=len, reverse=True)) + r")\b",
    flags=re.IGNORECASE,
)

HINGLISH_WORD_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in sorted(HINGLISH_WORDS, key=len, reverse=True)) + r")\b",
    flags=re.IGNORECASE,
)


def parse_custom_dict(raw_rules: str) -> dict[str, str]:
    custom = {}
    for line in raw_rules.splitlines():
        if "=" in line:
            left, right = line.split("=", 1)
            left, right = left.strip(), right.strip()
            if left and right:
                custom[left.lower()] = right
    return custom


def clean_and_enhance_text(
    text: str,
    enhance_hinglish: bool = True,
    add_natural_pauses: bool = True,
    custom_dict: dict[str, str] | None = None,
) -> str:
    text = text.replace("\r\n", "\n")

    # URLs aur Markdown links saaf karo
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+|www\.\S+", "", text)

    # Wikipedia style [1], [23] citations hatao
    text = re.sub(r"\[\d+\]", "", text)

    # Horizontal dividers hatao
    text = re.sub(r"^\s*[-=_*]{3,}\s*$", "", text, flags=re.MULTILINE)

    # Markdown symbols (*, #, _, `, ~) hatao
    text = re.sub(r"[*_`~#]+", "", text)

    # Bullets, quotes aur arrows saaf karo
    text = re.sub(r"^\s*[>\-+]+\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[•▪➤→➔➡]+", " ", text)
    text = text.replace("->", ", ").replace("=>", ", ").replace("|", ", ")

    # Emojis hatao (Hindi Devanagari aur English safe rahega)
    text = re.sub(r"[\U00010000-\U0010FFFF\u2600-\u27BF\uFE0F\u200D]", "", text)

    # Study abbreviations expand karo (Art., e.g., vs., Govt., etc.)
    for pattern, replacement in ABBREVIATIONS:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

    # Slash (/) ko spoken word banao (jaise "and/or" ya "state/central")
    text = re.sub(r"(?<=[A-Za-z\u0900-\u097F])/(?=[A-Za-z\u0900-\u097F])", " or ", text)

    # Custom user pronunciation rules apply karo
    if custom_dict:
        custom_pat = re.compile(
            r"\b(" + "|".join(re.escape(k) for k in sorted(custom_dict, key=len, reverse=True)) + r")\b",
            flags=re.IGNORECASE,
        )
        text = custom_pat.sub(lambda m: custom_dict[m.group(0).lower()], text)

    # Smart Roman Hinglish -> Mixed Devanagari + English
    if enhance_hinglish:
        text = HINGLISH_PHRASE_PATTERN.sub(
            lambda m: HINGLISH_PHRASES[m.group(0).lower()], text
        )

        def _replace_word(match: re.Match) -> str:
            w = match.group(0)
            # ALL-CAPS acronyms (UN, IAS, PM, CM, MP, NA) ko bilkul mat chhedo
            if w.isupper() and len(w) >= 2:
                return w
            return HINGLISH_WORDS.get(w.lower(), w)

        text = HINGLISH_WORD_PATTERN.sub(_replace_word, text)

    # Headings aur bullet lines ke end mein natural pause (full stop) jodo
    if add_natural_pauses:
        fixed_lines = []
        for line in text.split("\n"):
            stripped = re.sub(r"[ \t]+", " ", line).strip()
            if not stripped:
                fixed_lines.append("")
                continue
            if stripped[-1] not in ".!?।,:;":
                stripped += "."
            fixed_lines.append(stripped)
        text = "\n".join(fixed_lines)

    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def split_into_chunks(text: str, max_chars: int = 1200) -> list[str]:
    sentences = re.split(r"(?<=[.!?।\n])\s+", text)
    chunks, current = [], ""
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
            current += " " + sentence
        else:
            chunks.append(current.strip())
            current = sentence
    if current.strip():
        chunks.append(current.strip())
    return chunks


async def generate_chunk_audio(
    text: str, voice: str, rate: str, pitch: str, retries: int = 3
) -> bytes:
    for attempt in range(1, retries + 1):
        try:
            communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
            audio_data = bytearray()
            async for msg in communicate.stream():
                if msg["type"] == "audio":
                    audio_data.extend(msg["data"])
            if audio_data:
                return bytes(audio_data)
            raise RuntimeError("Empty audio received")
        except Exception:
            if attempt == retries:
                raise
            await asyncio.sleep(2)
    return b""


# ==================== UI ====================
input_mode = st.radio(
    "Input ka tarika chunein:",
    ["📝 Text paste karein", "📄 PDF / TXT file upload karein"],
    horizontal=True,
)

raw_text = ""
default_filename = "hinglish_audiobook"

if input_mode == "📝 Text paste karein":
    raw_text = st.text_area(
        "Yahan apna Hinglish / English text paste karein:",
        height=200,
        placeholder="Jaise: Aaj hum Indian Constitution ke baare mein padhenge. Ye duniya ka sabse bada written constitution hai...",
    )
else:
    uploaded_file = st.file_uploader("PDF ya TXT file chunein", type=["pdf", "txt"])
    if uploaded_file is not None:
        default_filename = re.sub(r"\.(pdf|txt)$", "", uploaded_file.name, flags=re.IGNORECASE)
        if uploaded_file.name.lower().endswith(".txt"):
            raw_text = uploaded_file.read().decode("utf-8", errors="ignore")
        elif uploaded_file.name.lower().endswith(".pdf"):
            reader = PdfReader(uploaded_file)
            raw_text = "\n".join([page.extract_text() or "" for page in reader.pages])
        st.success(f"File load ho gayi! Kul {len(raw_text)} characters mile.")

# Voice & Preset Settings
col1, col2 = st.columns(2)
with col1:
    selected_voice_label = st.selectbox("🎙️ Awaaz chunein:", list(VOICES.keys()))
    voice_code = VOICES[selected_voice_label]
with col2:
    selected_preset = st.selectbox("🎛️ Style Preset:", list(PRESETS.keys()))

preset_vals = PRESETS[selected_preset]

col3, col4 = st.columns(2)
with col3:
    speed = st.slider(
        "Speed (%)",
        min_value=-30,
        max_value=50,
        value=preset_vals["speed"],
        step=5,
        key=f"speed_{selected_preset}",
    )
    rate_str = f"+{speed}%" if speed >= 0 else f"{speed}%"
with col
