"""Mock e-Shram field config: prompts, short names and spoken aliases per language.

The page's JSON config (frontend/index.html) is the source of truth for ids, types, labels and
options; tests/test_fields.py checks the two stay in step.

Native-language text here was written for the demo and still needs a check by a native speaker
of each language (TODO 11 Dec, while recording benchmark clips).
Aadhaar is deliberately absent: it is never a voice field.
"""

from __future__ import annotations

from server.models import FieldSpec, Option


def _opt(value: str, hi: str = "", te: str = "", ta: str = "") -> Option:
    split = lambda s: [w.strip() for w in s.split(",") if w.strip()]  # noqa: E731
    return Option(value=value, aliases={"hi": split(hi), "te": split(te), "ta": split(ta)})


STATES = [
    "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar",
    "Chandigarh", "Chhattisgarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa",
    "Gujarat", "Haryana", "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand", "Karnataka",
    "Kerala", "Ladakh", "Lakshadweep", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya",
    "Mizoram", "Nagaland", "Odisha", "Puducherry", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu",
    "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
]
# Hand-written aliases for the most likely states; the rest are translated once per session.
_STATE_ALIASES: dict[str, tuple[str, str, str]] = {
    "Andhra Pradesh": ("आंध्र प्रदेश", "ఆంధ్రప్రదేశ్, ఆంధ్ర ప్రదేశ్, ఆంధ్ర", "ஆந்திரா, ஆந்திரப் பிரதேசம்"),
    "Bihar": ("बिहार", "బీహార్", "பீகார்"),
    "Delhi": ("दिल्ली", "ఢిల్లీ", "டெல்லி"),
    "Karnataka": ("कर्नाटक", "కర్ణాటక", "கர்நாடகா"),
    "Kerala": ("केरल", "కేరళ", "கேரளா"),
    "Madhya Pradesh": ("मध्य प्रदेश, एमपी", "మధ్యప్రదేశ్", "மத்தியப் பிரதேசம்"),
    "Maharashtra": ("महाराष्ट्र", "మహారాష్ట్ర", "மகாராஷ்டிரா"),
    "Rajasthan": ("राजस्थान", "రాజస్థాన్", "ராஜஸ்தான்"),
    "Tamil Nadu": ("तमिलनाडु", "తమిళనాడు", "தமிழ்நாடு, தமிழ் நாடு"),
    "Telangana": ("तेलंगाना", "తెలంగాణ", "தெலுங்கானா"),
    "Uttar Pradesh": ("उत्तर प्रदेश, यूपी", "ఉత్తరప్రదేశ్", "உத்தரப் பிரதேசம்"),
}

MOCK_ESHRAM_FIELDS: list[FieldSpec] = [
    FieldSpec(id="full_name", type="name", label="Full name (as in Aadhaar)"),
    FieldSpec(id="dob", type="date", label="Date of birth"),
    FieldSpec(
        id="gender",
        type="dropdown",
        label="Gender",
        options=[
            _opt("Male", "पुरुष, आदमी, मर्द, लड़का, मेल", "పురుషుడు, మగ, మగవాడు, మేల్", "ஆண், மேல்"),
            _opt("Female", "महिला, औरत, स्त्री, लड़की, फीमेल", "స్త్రీ, ఆడ, మహిళ, ఫీమేల్", "பெண், ஃபீமேல்"),
            _opt("Transgender", "ट्रांसजेंडर, किन्नर", "ట్రాన్స్‌జెండర్", "திருநங்கை, ட்ரான்ஸ்ஜெண்டர்"),
        ],
    ),
    FieldSpec(id="mobile", type="phone", label="Mobile number"),
    FieldSpec(
        id="state",
        type="dropdown",
        label="State",
        options=[_opt(s, *_STATE_ALIASES.get(s, ("", "", ""))) for s in STATES],
    ),
    FieldSpec(id="district", type="text", label="District"),
    FieldSpec(id="pin", type="pin", label="PIN code"),
    FieldSpec(
        id="occupation",
        type="dropdown",
        label="Occupation",
        options=[
            _opt("Construction worker", "राजमिस्त्री, बेलदार, कंस्ट्रक्शन, बिल्डिंग", "మేస్త్రి, తాపీ మేస్త్రి, కన్స్ట్రక్షన్", "கொத்தனார், கட்டிட வேலை, சித்தாள்"),
            _opt("Agricultural labourer", "खेत, खेती, खेतिहर, किसान", "వ్యవసాయ, పొలం, రైతు కూలీ", "விவசாய, விவசாயக் கூலி, வயல்"),
            _opt("Domestic worker", "घरेलू, घर का काम, कामवाली", "ఇంటి పని, పనిమనిషి", "வீட்டு வேலை"),
            _opt("Street vendor", "ठेला, रेहड़ी, फेरीवाला, सब्जी", "వీధి వ్యాపారి, బండి", "தெருவோர வியாபாரி, தள்ளுவண்டி"),
            _opt("Driver", "ड्राइवर, चालक, ऑटो, रिक्शा", "డ్రైవర్, ఆటో", "டிரைவர், ஓட்டுநர், ஆட்டோ"),
            _opt("Tailor", "दर्जी, दर्ज़ी, सिलाई, टेलर", "దర్జీ, టైలర్, కుట్టు", "தையல், டெய்லர்"),
            _opt("Other", "अन्य, दूसरा, कुछ और", "ఇతర, వేరే", "மற்றவை, வேறு"),
        ],
    ),
    FieldSpec(
        id="education",
        type="dropdown",
        label="Education",
        options=[
            _opt("No formal education", "अनपढ़, पढ़ाई नहीं, नहीं पढ़ा", "చదువు లేదు, చదువుకోలేదు", "படிக்கவில்லை, படிப்பு இல்லை"),
            _opt("Up to 5th", "पांचवीं, पाँचवीं", "ఐదో తరగతి, ఐదవ తరగతి", "ஐந்தாம் வகுப்பு"),
            _opt("Up to 8th", "आठवीं", "ఎనిమిదో తరగతి, ఎనిమిదవ తరగతి", "எட்டாம் வகுப்பு"),
            _opt("10th pass", "दसवीं, मैट्रिक, हाई स्कूल", "పదో తరగతి, పదవ తరగతి", "பத்தாம் வகுப்பு"),
            _opt("12th pass", "बारहवीं, इंटर, इंटरमीडिएट", "ఇంటర్, ఇంటర్మీడియట్", "பன்னிரண்டாம் வகுப்பு, பிளஸ் டூ"),
            _opt("Graduate", "ग्रेजुएट, स्नातक, बीए", "డిగ్రీ, గ్రాడ్యుయేట్", "பட்டப்படிப்பு, டிகிரி"),
            _opt("Post graduate", "पोस्ट ग्रेजुएट, स्नातकोत्तर, एमए", "పోస్ట్ గ్రాడ్యుయేట్, పీజీ", "முதுகலை"),
        ],
    ),
    FieldSpec(id="bank_holder", type="name", label="Bank account holder name"),
]
MOCK_BY_ID = {f.id: f for f in MOCK_ESHRAM_FIELDS}

PROMPTS: dict[str, dict[str, str]] = {
    "full_name": {
        "hi": "आधार कार्ड के अनुसार अपना पूरा नाम बताइए।",
        "te": "ఆధార్ కార్డులో ఉన్నట్లుగా మీ పూర్తి పేరు చెప్పండి.",
        "ta": "ஆதார் அட்டையில் உள்ளபடி உங்கள் முழுப் பெயரைச் சொல்லுங்கள்.",
    },
    "dob": {
        "hi": "अपनी जन्म तिथि बताइए: दिन, महीना और साल।",
        "te": "మీ పుట్టిన తేదీ చెప్పండి: రోజు, నెల, సంవత్సరం.",
        "ta": "உங்கள் பிறந்த தேதியைச் சொல்லுங்கள்: நாள், மாதம், வருடம்.",
    },
    "gender": {
        "hi": "आप पुरुष हैं, महिला हैं, या ट्रांसजेंडर?",
        "te": "మీరు పురుషుడా, స్త్రీనా, లేదా ట్రాన్స్‌జెండరా?",
        "ta": "நீங்கள் ஆணா, பெண்ணா, அல்லது திருநங்கையா?",
    },
    "mobile": {
        "hi": "अपना दस अंकों का मोबाइल नंबर बताइए।",
        "te": "మీ పది అంకెల మొబైల్ నంబర్ చెప్పండి.",
        "ta": "உங்கள் பத்து இலக்க மொபைல் எண்ணைச் சொல்லுங்கள்.",
    },
    "state": {
        "hi": "आप किस राज्य में रहते हैं?",
        "te": "మీరు ఏ రాష్ట్రంలో నివసిస్తున్నారు?",
        "ta": "நீங்கள் எந்த மாநிலத்தில் வசிக்கிறீர்கள்?",
    },
    "district": {
        "hi": "अपने ज़िले का नाम बताइए।",
        "te": "మీ జిల్లా పేరు చెప్పండి.",
        "ta": "உங்கள் மாவட்டத்தின் பெயரைச் சொல்லுங்கள்.",
    },
    "pin": {
        "hi": "अपने इलाके का छह अंकों का पिन कोड बताइए।",
        "te": "మీ ప్రాంతం ఆరు అంకెల పిన్ కోడ్ చెప్పండి.",
        "ta": "உங்கள் பகுதியின் ஆறு இலக்க பின் கோடைச் சொல்லுங்கள்.",
    },
    "occupation": {
        "hi": "आप क्या काम करते हैं?",
        "te": "మీరు ఏ పని చేస్తారు?",
        "ta": "நீங்கள் என்ன வேலை செய்கிறீர்கள்?",
    },
    "education": {
        "hi": "आपने कहाँ तक पढ़ाई की है?",
        "te": "మీరు ఎంతవరకు చదువుకున్నారు?",
        "ta": "நீங்கள் எதுவரை படித்திருக்கிறீர்கள்?",
    },
    "bank_holder": {
        "hi": "बैंक खाते में खाताधारक का नाम क्या है?",
        "te": "బ్యాంక్ ఖాతాదారుని పేరు ఏమిటి?",
        "ta": "வங்கிக் கணக்கு வைத்திருப்பவரின் பெயர் என்ன?",
    },
}

# Short names, used in read-back and to recognise "change the X" by voice.
SHORT_NAMES: dict[str, dict[str, str]] = {
    "full_name": {"hi": "नाम", "te": "పేరు", "ta": "பெயர்"},
    "dob": {"hi": "जन्म तिथि", "te": "పుట్టిన తేదీ", "ta": "பிறந்த தேதி"},
    "gender": {"hi": "लिंग", "te": "లింగం", "ta": "பாலினம்"},
    "mobile": {"hi": "मोबाइल नंबर", "te": "మొబైల్ నంబర్", "ta": "மொபைல் எண்"},
    "state": {"hi": "राज्य", "te": "రాష్ట్రం", "ta": "மாநிலம்"},
    "district": {"hi": "ज़िला", "te": "జిల్లా", "ta": "மாவட்டம்"},
    "pin": {"hi": "पिन कोड", "te": "పిన్ కోడ్", "ta": "பின் கோடு"},
    "occupation": {"hi": "काम", "te": "పని", "ta": "வேலை"},
    "education": {"hi": "पढ़ाई", "te": "చదువు", "ta": "படிப்பு"},
    "bank_holder": {"hi": "बैंक खाताधारक का नाम", "te": "బ్యాంక్ ఖాతాదారుని పేరు", "ta": "வங்கிக் கணக்குப் பெயர்"},
}


def enrich(spec: FieldSpec) -> FieldSpec:
    """Add our hand-written spoken aliases to a page-config field we know."""
    known = MOCK_BY_ID.get(spec.id)
    if not known or spec.type != "dropdown":
        return spec
    aliases = {o.value: o.aliases for o in known.options}
    options = [o if o.aliases else Option(value=o.value, aliases=aliases.get(o.value, {})) for o in spec.options]
    return spec.model_copy(update={"options": options})
