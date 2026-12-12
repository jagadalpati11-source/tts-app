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
    text = re.sub(r"[\U00010000-\U0010FFFF\u2600-\u27BF\uFE0F\u200D]", "", text)

    # Study notations clean karo: Article 19(1)(a), year ranges, Roman numerals, &, %
    text = re.sub(
        r"\b(Article|Section)\s+(\d+)\((\d+)\)\(([a-z])\)",
        r"\1 \2, clause \3, \4",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\b(Article|Section)\s+(\d+)\(([a-z0-9]+)\)",
        r"\1 \2, \3",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"\b(1\d{3}|20\d{2})\s*[-–—]\s*(1\d{3}|20\d{2})\b", r"\1 to \2", text)
    text = ROMAN_CONTEXT_PATTERN.sub(
        lambda m: f"{m.group(1)} {ROMAN_NUMERALS[m.group(2).upper()]}", text
    )
    text = re.sub(r"(\d+)\s*%", r"\1 percent", text)
    text = re.sub(r"\s*&\s*", " and ", text)

    # Parentheses ko natural comma pause mein badlo
    text = re.sub(r"\(\s*([^()]+?)\s*\)", r", \1, ", text)

    # Abbreviations expand karo
    for pattern, replacement in ABBREVIATIONS:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

    # Slash (/) ko spoken word banao
    text = re.sub(r"(?<=[A-Za-z\u0900-\u097F])/(?=[A-Za-z\u0900-\u097F])", " or ", text)

    # Custom user pronunciation ko placeholders se protect karo taaki custom rule hamesha jeete
    placeholders: dict[str, str] = {}
    if custom_dict:
        custom_pat = re.compile(
            r"\b(" + "|".join(re.escape(k) for k in sorted(custom_dict, key=len, reverse=True)) + r")\b",
            flags=re.IGNORECASE,
        )

        def _protect_custom(m: re.Match) -> str:
            token = f"__CUST_{len(placeholders)}__"
            placeholders[token] = custom_dict[m.group(0).lower()]
            return token

        text = custom_pat.sub(_protect_custom, text)

    # Smart Sentence-Aware Hinglish Enhancement
    if enhance_hinglish:
        text = enhance_hinglish_by_sentence(text)

    # Custom replacements wapas lagao
    for token, replacement in placeholders.items():
        text = text.replace(token, replacement)

    # Headings aur complete lines par natural pause jodo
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

    # Extra commas aur spaces clean karo
    text = re.sub(r",\s*,+", ",", text)
    text = re.sub(r"\s+([.,!?।])", r"\1", text)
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
                if part and re.search(r"[A-Za-z0-9\u0900-\u097F]", part):
                    chunks.append(part)
        elif len(current) + len(sentence) + 1 <= max_chars:
            current = f"{current} {sentence}".strip()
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
            await asyncio.sleep(1.5 * attempt)
    return b""


async def generate_all_chunks_concurrent(
    chunks: list[str],
    voice: str,
    rate: str,
    pitch: str,
    progress_bar,
    max_concurrency: int = 4,
) -> bytes:
    """Ek saath 4 chunks parallel process karta hai (3x-4x faster) aur order bilkul exact rakhta hai."""
    semaphore = asyncio.Semaphore(max_concurrency)
    results: list[bytes] = [b""] * len(chunks)
    completed = 0

    async def worker(idx: int, chunk: str):
        nonlocal completed
        async with semaphore:
            results[idx] = await generate_chunk_audio(chunk, voice, rate, pitch)
            completed += 1
            progress_bar.progress(
                completed / len(chunks),
                text=f"⚡ Fast process chal raha hai: {completed}/{len(chunks)} hisse",
            )

    await asyncio.gather(*(worker(i, c) for i, c in enumerate(chunks)))
    return b"".join(results)


def run_async(coro):
    """Streamlit mein safely async code chalane ka helper."""
    try:
        return asyncio.run(coro)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()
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
        placeholder="Jaise: Aaj hum Indian Constitution ke Part III aur Article 19(1)(a) ke baare mein padhenge...",
    )
else:
    uploaded_file = st.file_uploader("PDF ya TXT file chunein", type=["pdf", "txt"])
    if uploaded_file is not None:
        default_filename = re.sub(r"\.(pdf|txt)$", "", uploaded_file.name, flags=re.IGNORECASE)
        if uploaded_file.name.lower().endswith(".txt"):
            raw_text = uploaded_file.read().decode("utf-8", errors="ignore")
            st.success(f"TXT file load ho gayi! ({len(raw_text.split())} words)")
        elif uploaded_file.name.lower().endswith(".pdf"):
            reader = PdfReader(uploaded_file)
            total_pages = len(reader.pages)
            if total_pages > 1:
                p_col1, p_col2 = st.columns(2)
                with p_col1:
                    start_page = st.number_input("Start Page:", min_value=1, max_value=total_pages, value=1)
                with p_col2:
                    end_page = st.number_input("End Page:", min_value=start_page, max_value=total_pages, value=min(total_pages, start_page + 9))
            else:
                start_page, end_page = 1, 1

            selected_pages = [
                reader.pages[p].extract_text() or ""
                for p in range(start_page - 1, end_page)
            ]
            raw_text = reflow_pdf_text(selected_pages)
            st.success(f"PDF Pages {start_page}–{end_page} (of {total_pages}) load aur reflow ho gaye!")

# Word count aur estimated audio time dikhao
if raw_text.strip():
    word_count = len(raw_text.split())
    est_mins = max(1, round(word_count / 150))
    st.caption(f"📊 {word_count:,} words • Lagbhag ~{est_mins} min ka audio banega")

# Voice & Preset Settings
col1, col2 = st.columns(2)
with col1:
    selected_voice_label = st.selectbox("🎙️ Awaaz chunein:", list(VOICES.keys()))
    voice_code = VOICES[selected_voice_label]
with col2:
    selected_preset = st.selectbox("🎛️ Style Preset:", list(PRESETS.keys()))

is_hindi_voice = voice_code.startswith("hi-IN")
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
with col4:
    pitch = st.slider(
        "Voice Depth / Pitch (Hz)",
        min_value=-10,
        max_value=10,
        value=preset_vals["pitch"],
        step=1,
        key=f"pitch_{selected_preset}",
    )
    pitch_str = f"+{pitch}Hz" if pitch >= 0 else f"{pitch}Hz"

# Smart Hinglish Toggle (English voices ke liye auto-safe disable)
c1, c2 = st.columns(2)
with c1:
    if is_hindi_voice:
        enhance_hinglish = st.checkbox(
            "✨ Smart Hinglish Mode (Recommended)",
            value=True,
            help="Sirf Hinglish sentences ko Hindi+English mix mein badalta hai; pure English sentences safe rehte hain.",
        )
    else:
        enhance_hinglish = False
        st.checkbox(
            "✨ Smart Hinglish Mode (Hindi voice ke liye)",
            value=False,
            disabled=True,
            help="English voices (Prabhat/Neerja/Guy/Aria) ke liye ye auto-off rehta hai.",
        )
with c2:
    add_pauses = st.checkbox(
        "⏸️ Natural Heading Pauses",
        value=True,
        help="Headings aur bullet points ke baad natural pause lagata hai.",
    )

# Optional Custom Pronunciation & File Name
with st.expander("⚙️ Advanced: Custom Pronunciation & MP3 Naam"):
    custom_filename = st.text_input("MP3 file ka naam:", value=default_filename)
    custom_rules_raw = st.text_area(
        "Agar koi word galat bole toh yahan fix karein (ek line mein ek: galat = sahi):",
        height=90,
        placeholder="Jaise:\nMauryan = मौर्यन\nPreamble = प्रीएम्बल\nKautilya = कौटिल्य",
    )

custom_dict = parse_custom_dict(custom_rules_raw)

# Buttons: Quick Test + Full Audiobook
btn_col1, btn_col2 = st.columns([1, 2])
with btn_col1:
    test_clicked = st.button("🎧 Quick Test", use_container_width=True)
with btn_col2:
    full_clicked = st.button("🔊 Full Audio Banayein", type="primary", use_container_width=True)


def run_generation(text_to_speak: str, is_preview: bool = False):
    chunks = split_into_chunks(text_to_speak)
    if not chunks:
        st.warning("Bolne ke liye koi valid text nahi mila.")
        return

    if is_preview:
        chunks = [chunks[0][:350]]

    progress_bar = st.progress(0, text="Audio taiyaar ho raha hai...")
    try:
        audio_bytes = run_async(
            generate_all_chunks_concurrent(
                chunks, voice_code, rate_str, pitch_str, progress_bar
            )
        )
    except Exception as err:
        progress_bar.empty()
        st.error(f"Audio banane mein network/TTS error aaya: {err}. Kripya 5 second baad dobara try karein.")
        return

    progress_bar.empty()

    st.session_state["audio_bytes"] = audio_bytes
    st.session_state["enhanced_preview"] = text_to_speak[:2000]
    clean_name = re.sub(r"[^A-Za-z0-9_\-]", "_", custom_filename.strip()) or "audiobook"
    st.session_state["audio_filename"] = f"{clean_name}{'_test' if is_preview else ''}.mp3"
    size_mb = len(audio_bytes) / (1024 * 1024)
    label = "Quick Test" if is_preview else "Full Audiobook"
    st.success(f"🎉 {label} taiyaar hai! ({size_mb:.2f} MB)")


if test_clicked or full_clicked:
    if not raw_text.strip():
        st.warning("Kripya pehle kuch text paste karein ya file upload karein.")
    else:
        enhanced = clean_and_enhance_text(
            raw_text,
            enhance_hinglish=enhance_hinglish,
            add_natural_pauses=add_pauses,
            custom_dict=custom_dict,
        )
        run_generation(enhanced, is_preview=test_clicked)

# Output Player & Download
if "audio_bytes" in st.session_state:
    st.audio(st.session_state["audio_bytes"], format="audio/mp3")
    st.download_button(
        label=f"⬇️ Download {st.session_state.get('audio_filename', 'audiobook.mp3')}",
        data=st.session_state["audio_bytes"],
        file_name=st.session_state.get("audio_filename", "audiobook.mp3"),
        mime="audio/mp3",
        use_container_width=True,
    )
    with st.expander("👀 Dekhein app ne aapke text ko kaise improve kiya"):
        st.text(st.session_state.get("enhanced_preview", ""))
                
