import asyncio
import re
import streamlit as st
import edge_tts
from pypdf import PdfReader

st.set_page_config(page_title="Pro Hinglish Audiobook App", page_icon="🎙️", layout="centered")

st.title("🎙️ Pro Hinglish & English Audiobook App")
st.caption("Natural Indian Teacher/Podcast style mein apne notes aur PDF chapters ko MP3 banayein.")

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

# Strong Hinglish markers: sirf jin sentences mein ye milenge, unhi par Hinglish conversion chalega
# (taaki pure English textbook definitions / quotes 100% crisp English rahein)
HINGLISH_MARKERS = {
    "hai", "hain", "tha", "thi", "thee", "mein", "aur", "lekin", "magar", "kyunki", "kyonki",
    "kyuki", "isliye", "matlab", "yaani", "yani", "toh", "bhi", "nahi", "nahin", "nhi",
    "ka", "ki", "ke", "ko", "se", "ne", "pe", "tak", "agar", "jab", "kya", "kyu", "kyun",
    "kaise", "kaisa", "kaisi", "kahan", "yahan", "wahan", "jahan", "hum", "aap", "tum",
    "yeh", "woh", "koi", "kuch", "sab", "apna", "apni", "apne", "hamara", "humara",
    "hota", "hoti", "hote", "hoga", "hogi", "honge", "hua", "hui", "hue", "raha", "rahi",
    "rahe", "karna", "karke", "karta", "karti", "karte", "kiya", "kiye", "karo", "karein",
    "karenge", "sakta", "sakti", "sakte", "chahiye", "padta", "padhna", "samajh", "samjho",
    "dekho", "bataya", "diya", "liya", "gaya", "gayi", "gaye", "wala", "wali", "wale",
    "bahut", "bohot", "zyada", "jyada", "thoda", "jaise", "waise", "aise", "sirf", "bilkul",
    "samvidhan", "sarkar", "bharat", "duniya", "desh", "baare", "tarah", "wajah", "karan",
}

# Context-safe phrases (ambiguous words jaise 'use', 'pure', 'door', 'is', 'do', 'main', 'log' ko safe rakhne ke liye)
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
    "us baat": "उस बात",
    "us samay": "उस समय",
    "is samay": "इस समय",
    "us waqt": "उस वक़्त",
    "is waqt": "इस वक़्त",
    "us dauran": "उस दौरान",
    "is dauran": "इस दौरान",
    "is desh": "इस देश",
    "is wajah": "इस वजह",
    "is karan": "इस कारण",
    "is kaaran": "इस कारण",
    "isliye": "इसलिए",
    "do tarah": "दो तरह",
    "do baatein": "दो बातें",
    "do hisson": "दो हिस्सों",
    "do bhagon": "दो भागों",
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
    "main tumhe": "मैं तुम्हें",
    "main batata": "मैं बताता",
    "main samjhata": "मैं समझाता",
    "toh phir": "तो फिर",
    "toh fir": "तो फिर",
    "ab hum": "अब हम",
    "aaj hum": "आज हम",
    "chaliye shuru": "चलिए शुरू",
    "use pata": "उसे पता",
    "use lagta": "उसे लगता",
    "use kehte": "उसे कहते",
    "use kaha": "उसे कहा",
    "use mila": "उसे मिला",
    "use diya": "उसे दिया",
    "pure desh": "पूरे देश",
    "pure bharat": "पूरे भारत",
    "pure chapter": "पूरे chapter",
    "pure saal": "पूरे साल",
    "pure samaj": "पूरे समाज",
    "door se": "दूर से",
    "door tak": "दूर तक",
    "door rakhna": "दूर रखना",
    "door karne": "दूर करने",
    "tab tak": "तब तक",
    "tab se": "तब से",
    "jab tak": "जब तक",
    "jab se": "जब से",
    "baad mein": "बाद में",
    "pehle se": "पहले से",
    "aapas mein": "आपस में",
    "saath mein": "साथ में",
    "beech mein": "बीच में",
    "ant mein": "अंत में",
    "shuru mein": "शुरू में",
}

# Safe Roman Hinglish -> Devanagari dictionary
# Ambiguous English words ('use', 'pure', 'door', 'thin', 'tab', 'is', 'in', 'me', 'main', 'do', 'to', 'or') hata diye gaye hain
HINGLISH_WORDS = {
    # Connectors & Grammar
    "hai": "है", "hain": "हैं", "tha": "था", "thi": "थी", "thee": "थी", "theen": "थीं",
    "mein": "में", "aur": "और", "lekin": "लेकिन", "magar": "मगर", "parantu": "परंतु", "kintu": "किंतु",
    "kyunki": "क्योंकि", "kyonki": "क्योंकि", "kyuki": "क्योंकि", "isliye": "इसलिए", "isiliye": "इसीलिए",
    "matlab": "मतलब", "mtlb": "मतलब", "yaani": "यानी", "yani": "यानी", "toh": "तो", "bhi": "भी",
    "nahi": "नहीं", "nahin": "नहीं", "nhi": "नहीं",
    "ka": "का", "ki": "की", "ke": "के", "ko": "को", "se": "से", "ne": "ने", "par": "पर", "pe": "पे",
    "tak": "तक", "ya": "या", "na": "ना", "agar": "अगर", "yadi": "यदि", "jab": "जब", "kab": "कब",
    "ab": "अब", "abhi": "अभी", "kabhi": "कभी", "tabhi": "तभी", "sabhi": "सभी",
    "phir": "फिर", "fir": "फिर", "sirf": "सिर्फ", "keval": "केवल", "bas": "बस",
    "bilkul": "बिल्कुल", "kaafi": "काफ़ी", "kafi": "काफ़ी", "bahut": "बहुत", "bohot": "बहुत", "bhot": "बहुत",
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
    "uska": "उसका", "uski": "उसकी", "uske": "उसके", "usko": "उसको", "usme": "उसमें", "usmein": "उसमें",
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
    "poora": "पूरा", "pura": "पूरा", "puri": "पूरी", "poore": "पूरे", "sabse": "सबसे",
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
    "aage": "आगे", "peeche": "पीछे", "piche": "पीछे", "beech": "बीच", "paas": "पास",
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

ROMAN_CONTEXT_PATTERN = re.compile(
    r"\b(Part|Chapter|Schedule|Volume|Unit|Phase|Section|Tier|Class|Grade|World War)\s+(XII|XI|IX|VIII|VII|VI|IV|V|III|II|X|I)\b",
    flags=re.IGNORECASE,
)


def reflow_pdf_text(pages_text: list[str]) -> str:
    """PDF ke toote hue line-breaks, hyphenated words aur page numbers ko clean paragraphs mein badalta hai."""
    joined = "\n\n".join(pages_text)
    joined = joined.replace("\r\n", "\n")

    # Hyphenated words across lines jodo: "Consti-\ntution" -> "Constitution"
    joined = re.sub(r"([A-Za-z])-\s*\n\s*([a-z])", r"\1\2", joined)

    # Standalone page numbers hatao ("14", "- 14 -", "Page 14")
    joined = re.sub(r"^\s*[-–—]?\s*(?:page\s*)?\d+\s*[-–—]?\s*$", "", joined, flags=re.IGNORECASE | re.MULTILINE)

    # Broken mid-sentence lines ko merge karo, headings aur bullets ko alag rakho
    lines = joined.split("\n")
    merged: list[str] = []
    for raw_line in lines:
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
        prev_ends_sentence = prev[-1] in ".!?।:;"
        prev_looks_like_heading = len(prev) < 55 and not prev.endswith(",") and line[0].isupper()

        if prev_ends_sentence or prev_looks_like_heading:
            merged.append(line)
        else:
            merged[-1] = f"{prev} {line}"

    return "\n".join(merged).strip()


def parse_custom_dict(raw_rules: str) -> dict[str, str]:
    custom = {}
    for line in raw_rules.splitlines():
        if "=" in line:
            left, right = line.split("=", 1)
            left, right = left.strip(), right.strip()
            if left and right:
                custom[left.lower()] = right
    return custom


def is_hinglish_sentence(sentence: str) -> bool:
    """Check karta hai ki sentence mein Hinglish words hain ya wo pure English hai."""
    tokens = re.findall(r"[A-Za-z]+", sentence.lower())
    return any(tok in HINGLISH_MARKERS for tok in tokens)


def enhance_hinglish_by_sentence(text: str) -> str:
    """Sirf Hinglish sentences ko enhance karta hai; pure English sentences ko bina chhede crisp rakhta hai."""
    def _replace_word(match: re.Match) -> str:
        w = match.group(0)
        if w.isupper() and len(w) >= 2:
            return w
        return HINGLISH_WORDS.get(w.lower(), w)

    lines_out = []
    for line in text.split("\n"):
        if not line.strip():
            lines_out.append("")
            continue

        parts = re.split(r"([.!?।]+)", line)
        rebuilt = []
        for part in parts:
            if not part or re.fullmatch(r"[.!?।]+", part):
                rebuilt.append(part)
                continue
            if is_hinglish_sentence(part):
                part = HINGLISH_PHRASE_PATTERN.sub(
                    lambda m: HINGLISH_PHRASES[m.group(0).lower()], part
                )
                part = HINGLISH_WORD_PATTERN.sub(_replace_word, part)
            rebuilt.append(part)
        lines_out.append("".join(rebuilt))
    return "\n".join(lines_out)


def clean_and_enhance_text(
    text: str,
    enhance_hinglish: bool = True,
    add_natural_pauses: bool = True,
    custom_dict: dict[str, str] | None = None,
) -> str:
    text = text.replace("\r\n", "\n")

    # URLs, Markdown links aur [1] citations hatao
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+|www\.\S+", "", text)
    text = re.sub(r"\[\d+\]", "", text)

    # Dividers aur Markdown symbols hatao
    text = re.sub(r"^\s*[-=_*]{3,}\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"[*_`~#]+", "", text)

    # Bullets, arrows aur table bars saaf karo
    text = re.sub(r"^\s*[>\-+]+\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[•▪➤→➔➡]+", " ", text)
    text = text.replace("->", ", ").replace("=>", ", ").replace("|", ", ")

    # Emojis hatao
    text = re.sub(r"[\U00010
