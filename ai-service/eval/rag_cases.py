"""Labelled questions for the retrieval-augmented answering path.

The NLP sets (`dataset`, `challenge`, `holdout*`) ask "did the parser read the
question correctly?". These ask the question a farmer would: "was I told what
I asked?" Each case names the knowledge card that answers it and one or more
facts the answer must state, in the language it was asked in.

This is the **development** set: it was written before the retrieval layer
existed, used to measure the original system, and then used to build and tune
the new one. Its score is therefore a ceiling, not an estimate of how the
system does on questions nobody anticipated — that is what
`eval/rag_holdout.py` is for.

``expect`` says what a correct response looks like:

* ``answer``   — a knowledge card answers the question;
* ``market``   — an ordinary market question: it must still get its price,
  and no card may displace it;
* ``overview`` — a price question about a place with no crop: several crops'
  prices;
* ``clarify``  — a market question that names no crop: the system must ask,
  and must not quote a price;
* ``decline``  — not a question for this service: no price may be invented.

``facts`` is a tuple of groups; the answer must contain at least one string
from every group. ``absent`` strings must not appear at all.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RagCase:
    query: str
    language: str
    expect: str = "answer"
    topic: str | None = None
    doc: str | None = None
    facts: tuple[tuple[str, ...], ...] = ()
    absent: tuple[str, ...] = ()
    crop: str | None = None
    context: dict | None = None
    tags: tuple[str, ...] = field(default_factory=tuple)


def _msp(query: str, language: str, commodity: str, *values: str, **extra) -> RagCase:
    return RagCase(query, language, "answer", "msp", f"msp:{commodity}", (tuple(values),),
                   crop=extra.pop("crop", commodity), **extra)


def _season(query: str, language: str, commodity: str, *months: str, **extra) -> RagCase:
    return RagCase(query, language, "answer", "season", f"season:{commodity}", (tuple(months),),
                   crop=commodity, **extra)


def _guide(query: str, language: str, topic: str, slug: str, *facts: str, **extra) -> RagCase:
    return RagCase(query, language, "answer", topic, f"guide:{slug}",
                   ((tuple(facts)),) if facts else (), **extra)


# Wording each language uses to say a crop has no support price.
NO_MSP = {
    "en": "no Minimum Support Price",
    "hi": "कोई न्यूनतम समर्थन मूल्य (MSP) नहीं",
    "mr": "(हमीभाव, MSP) नाही",
    "bn": "কোনো ন্যূনতম সহায়ক মূল্য (MSP) নেই",
    "ta": "(MSP) இல்லை",
}

PADDY = "Paddy(Dhan)(Common)"
GRAM = "Bengal Gram (Gram)(Whole)"
TUR = "Arhar (Tur/Red Gram)(Whole)"
MOONG = "Green Gram (Moong)(Whole)"
URAD = "Black Gram (Urd Beans)(Whole)"
MASUR = "Lentil (Masur)(Whole)"
BAJRA = "Bajra(Pearl Millet/Cumbu)"
JOWAR = "Jowar(Sorghum)"
RAGI = "Ragi (Finger Millet)"
SESAME = "Sesamum(Sesame,Gingelly,Til)"

# --------------------------------------------------------------------------- #
# Support prices
# --------------------------------------------------------------------------- #
MSP_CASES: list[RagCase] = [
    _msp("What is the MSP of wheat?", "en", "Wheat", "2585", "2610"),
    _msp("गेहूं का एमएसपी क्या है?", "hi", "Wheat", "2585", "2610"),
    _msp("gehu ka msp kitna hai", "hi", "Wheat", "2585", "2610", tags=("romanised",)),
    _msp("धान का समर्थन मूल्य कितना है", "hi", PADDY, "2441"),
    _msp("paddy msp 2026", "en", PADDY, "2441"),
    _msp("सरसों का सरकारी रेट क्या है", "hi", "Mustard", "6200", "6613"),
    _msp("चना का न्यूनतम समर्थन मूल्य बताइए", "hi", GRAM, "5875", "5958"),
    _msp("tur msp", "en", TUR, "8450"),
    _msp("soyabean ka samarthan mulya", "hi", "Soyabean", "5708", tags=("romanised",)),
    _msp("कापसाचा हमीभाव किती आहे?", "mr", "Cotton", "8267"),
    _msp("सोयाबीनचा हमीभाव", "mr", "Soyabean", "5708"),
    _msp("तुरीचा हमीभाव काय आहे", "mr", TUR, "8450"),
    _msp("ধানের সহায়ক মূল্য কত?", "bn", PADDY, "2441"),
    _msp("পাটের এমএসপি কত", "bn", "Jute", "5925"),
    _msp("நெல் குறைந்தபட்ச ஆதரவு விலை என்ன?", "ta", PADDY, "2441"),
    _msp("கொப்பரை ஆதரவு விலை எவ்வளவு", "ta", "Copra", "12027"),
    _msp("मक्का के एमएसपी केतना बा?", "bho", "Maize", "2410"),
    _msp("गहूम के समर्थन मूल्य कतेक अछि?", "mai", "Wheat", "2585", "2610"),
    _msp("moong msp this year", "en", MOONG, "8780"),
    _msp("What is the support price for groundnut?", "en", "Groundnut", "7517"),
    _msp("ragi msp", "en", RAGI, "5205"),
    _msp("bajra ka sarkari bhav", "hi", BAJRA, "2900", tags=("romanised",)),
    _msp("मसूर का एमएसपी", "hi", MASUR, "7000", "7390"),
    _msp("What is the FRP of sugarcane?", "en", "Sugarcane", "365"),
    _msp("गन्ने का रेट सरकार ने कितना तय किया है", "hi", "Sugarcane", "365", tags=("hard",)),
    _msp("चावल का एमएसपी क्या है", "hi", PADDY, "2441", crop="Rice"),
    _msp("Is wheat selling above MSP in Patna?", "en", "Wheat", "2585"),
    _msp("गेहूं का भाव एमएसपी से कम है क्या", "hi", "Wheat", "2585"),
    _msp("urad msp kya hai", "hi", URAD, "8200", tags=("romanised",)),
    _msp("jowar msp", "en", JOWAR, "4023"),
    _msp("sunflower msp", "en", "Sunflower", "8343"),
    _msp("barley support price", "en", "Barley (Jau)", "2150", "2286"),
    _msp("तिल का समर्थन मूल्य", "hi", SESAME, "10346"),
]

NO_MSP_CASES: list[RagCase] = [
    RagCase("What is the MSP of tomato?", "en", "answer", "msp", "guide:msp-explained",
            ((NO_MSP["en"],),), crop="Tomato"),
    RagCase("प्याज का एमएसपी क्या है", "hi", "answer", "msp", "guide:msp-explained",
            ((NO_MSP["hi"],),), crop="Onion"),
    RagCase("आलू का समर्थन मूल्य", "hi", "answer", "msp", "guide:msp-explained",
            ((NO_MSP["hi"],),), crop="Potato"),
    RagCase("कांद्याचा हमीभाव किती", "mr", "answer", "msp", "guide:msp-explained",
            ((NO_MSP["mr"],),), crop="Onion"),
    RagCase("আলুর সহায়ক মূল্য কত", "bn", "answer", "msp", "guide:msp-explained",
            ((NO_MSP["bn"],),), crop="Potato"),
    RagCase("தக்காளி ஆதரவு விலை என்ன", "ta", "answer", "msp", "guide:msp-explained",
            ((NO_MSP["ta"],),), crop="Tomato"),
    RagCase("garlic msp", "en", "answer", "msp", "guide:msp-explained",
            ((NO_MSP["en"],),), crop="Garlic"),
]

MSP_GENERAL_CASES: list[RagCase] = [
    _guide("What is MSP?", "en", "msp", "msp-explained", "22"),
    _guide("एमएसपी क्या होता है", "hi", "msp", "msp-explained", "22"),
    _guide("हमीभाव म्हणजे काय?", "mr", "msp", "msp-explained", "22"),
    _guide("Which crops have MSP?", "en", "msp", "msp-explained", "22"),
    _guide("How do I sell my crop at MSP?", "en", "procurement", "msp-procurement", "register"),
    _guide("एमएसपी पर गेहूं कैसे बेचें", "hi", "procurement", "msp-procurement", "पंजीकरण",
           crop="Wheat"),
    _guide("सरकारी खरीद के लिए रजिस्ट्रेशन कैसे करें", "hi", "procurement", "msp-procurement",
           "पंजीकरण"),
]

# --------------------------------------------------------------------------- #
# Seasons
# --------------------------------------------------------------------------- #
SEASON_CASES: list[RagCase] = [
    _season("Why do onion prices rise in October?", "en", "Onion", "September"),
    _season("Which month is tomato cheapest?", "en", "Tomato", "December"),
    _season("When is the best time to sell potatoes?", "en", "Potato", "October"),
    _season("आलू सबसे सस्ता कब होता है", "hi", "Potato", "फरवरी"),
    _season("प्याज का भाव किस महीने में सबसे ज्यादा रहता है", "hi", "Onion", "सितंबर"),
    _season("गेहूं की कटाई कब होती है", "hi", "Wheat", "अप्रैल"),
    _season("tamatar kis mahine me mehenga hota hai", "hi", "Tomato", "जून", tags=("romanised",)),
    _season("कांद्याचा भाव कोणत्या महिन्यात वाढतो?", "mr", "Onion", "सप्टेंबर"),
    _season("सोयाबीनचा हंगाम कधी असतो", "mr", "Soyabean", "ऑक्टोबर"),
    _season("আলুর দাম কোন মাসে সবচেয়ে কম থাকে?", "bn", "Potato", "ফেব্রুয়ারি"),
    _season("পেঁয়াজের দাম কখন বাড়ে", "bn", "Onion", "সেপ্টেম্বর"),
    _season("தக்காளி விலை எந்த மாதத்தில் குறைவாக இருக்கும்?", "ta", "Tomato", "டிசம்பர்"),
    _season("வெங்காயம் விலை எப்போது அதிகமாக இருக்கும்", "ta", "Onion", "செப்டம்பர்"),
    _season("पियाज के भाव कब जादे रहेला?", "bho", "Onion", "सितंबर"),
    _season("आलू के भाव कोन महीना मे कम रहैत अछि?", "mai", "Potato", "फरवरी"),
    _season("mango season in India", "en", "Mango", "May"),
    _season("When does the litchi season start?", "en", "Litchi", "May"),
    _season("Which states grow the most onion?", "en", "Onion", "Maharashtra"),
    _season("What affects cotton prices?", "en", "Cotton", "international"),
    _season("chana kab sasta hota hai", "hi", GRAM, "मार्च", tags=("romanised",)),
    _season("ragi ka season kab hota hai", "hi", RAGI, "दिसंबर", tags=("romanised",)),
    _season("सरसों की आवक कब ज्यादा होती है", "hi", "Mustard", "मार्च"),
    _season("apple season kab hai", "hi", "Apple", "अगस्त", tags=("romanised",)),
    _season("Why are tomato prices so volatile?", "en", "Tomato", "spoils"),
    _season("हल्दी का भाव कब कम रहता है", "hi", "Turmeric", "फरवरी"),
    _season("When is garlic harvested?", "en", "Garlic", "March"),
    _season("कापूस आवक कधी जास्त असते", "mr", "Cotton", "नोव्हेंबर"),
]

# --------------------------------------------------------------------------- #
# Storage
# --------------------------------------------------------------------------- #
STORAGE_CASES: list[RagCase] = [
    _guide("How should I store onions so they do not rot?", "en", "storage", "onion-storage",
           "ventilated", crop="Onion"),
    _guide("प्याज को सड़ने से कैसे बचाएं", "hi", "storage", "onion-storage", "हवादार", crop="Onion"),
    _guide("pyaj kaise rakhe ki kharab na ho", "hi", "storage", "onion-storage", "हवादार",
           crop="Onion", tags=("romanised",)),
    _guide("कांदा साठवण कशी करावी?", "mr", "storage", "onion-storage", "हवेशीर", crop="Onion"),
    _guide("পেঁয়াজ কীভাবে মজুত করব", "bn", "storage", "onion-storage", "হাওয়া", crop="Onion"),
    _guide("வெங்காயத்தை எப்படி சேமிப்பது?", "ta", "storage", "onion-storage", "காற்றோட்ட",
           crop="Onion"),
    _guide("How long can I keep potatoes in cold storage?", "en", "storage", "potato-storage",
           "cold store", crop="Potato"),
    _guide("आलू कोल्ड स्टोरेज में कैसे रखें", "hi", "storage", "potato-storage", "कोल्ड स्टोरेज",
           crop="Potato"),
    _guide("How do I store wheat at home without insects?", "en", "storage", "grain-storage",
           "hermetic", crop="Wheat"),
    _guide("गेहूं में घुन न लगे इसके लिए क्या करें", "hi", "storage", "grain-storage", "हवाबंद",
           crop="Wheat"),
    _guide("tomatoes spoil fast, how to keep them fresh", "en", "storage", "perishables",
           "crates", crop="Tomato"),
    _guide("टमाटर जल्दी खराब हो जाता है क्या करूं", "hi", "storage", "perishables", "क्रेट",
           crop="Tomato"),
    _guide("धान्य साठवताना कीड लागू नये म्हणून काय करावे", "mr", "storage", "grain-storage",
           "हवाबंद"),
    _guide("আলু হিমঘরে কীভাবে রাখব", "bn", "storage", "potato-storage", "হিমঘর", crop="Potato"),
]

# --------------------------------------------------------------------------- #
# How the market works
# --------------------------------------------------------------------------- #
TERMS_CASES: list[RagCase] = [
    _guide("What does modal price mean?", "en", "terms", "modal-price", "most of the produce"),
    _guide("मॉडल भाव क्या होता है", "hi", "terms", "modal-price", "सबसे ज़्यादा माल"),
    _guide("How many kg are in one quintal?", "en", "units", "quintal", "100 kg"),
    _guide("एक क्विंटल में कितने किलो होते हैं", "hi", "units", "quintal", "100 किलो"),
    _guide("ek quintal me kitne kilo", "hi", "units", "quintal", "100 किलो", tags=("romanised",)),
    _guide("एक क्विंटल म्हणजे किती किलो?", "mr", "units", "quintal", "100 किलो"),
    _guide("ஒரு குவிண்டால் எத்தனை கிலோ?", "ta", "units", "quintal", "100"),
    _guide("এক কুইন্টালে কত কেজি", "bn", "units", "quintal", "100"),
    _guide("What is arrival in a mandi?", "en", "terms", "arrivals", "quantity"),
    _guide("आवक का क्या मतलब है", "hi", "terms", "arrivals", "मात्रा"),
    _guide("Where do these prices come from?", "en", "data", "price-source", "Agmarknet"),
    _guide("ये भाव कहाँ से आते हैं", "hi", "data", "price-source", "एगमार्कनेट"),
    _guide("Why is the shop price higher than the mandi price?", "en", "terms", "retail-gap",
           "wholesale"),
    _guide("दुकान में सब्ज़ी महंगी और मंडी में सस्ती क्यों", "hi", "terms", "retail-gap", "थोक"),
]

SELLING_CASES: list[RagCase] = [
    _guide("What is eNAM and how do I use it?", "en", "enam", "enam", "1800 270 0224"),
    _guide("ई-नाम पर रजिस्ट्रेशन कैसे करें", "hi", "enam", "enam", "1800 270 0224"),
    _guide("enam kya hai", "hi", "enam", "enam", "1800 270 0224", tags=("romanised",)),
    _guide("ई-नाम म्हणजे काय?", "mr", "enam", "enam", "1800 270 0224"),
    _guide("ஆன்லைனில் விளைபொருளை விற்க முடியுமா?", "ta", "enam", "enam", "1800 270 0224",
           tags=("hard",)),
    _guide("What deductions does the mandi take from my sale?", "en", "charges", "mandi-charges",
           "market fee"),
    _guide("मंडी में कितना कमीशन कटता है", "hi", "charges", "mandi-charges", "मंडी शुल्क"),
    _guide("आढ़त कितनी लगती है", "hi", "charges", "mandi-charges", "मंडी शुल्क"),
    _guide("अडत किती असते?", "mr", "charges", "mandi-charges", "अडत"),
    _guide("Is it worth taking my wheat to another mandi 100 km away?", "en", "transport",
           "transport", "63", crop="Wheat"),
    _guide("दूसरी मंडी ले जाने में कितना भाड़ा लगेगा", "hi", "transport", "transport", "63"),
    _guide("ट्रक का किराया कितना पड़ता है", "hi", "transport", "transport", "63"),
    _guide("Can I get a loan against my stored grain?", "en", "loan", "warehouse-receipt",
           "e-NWR"),
    _guide("भाव कम है और पैसे की ज़रूरत है, क्या करूं", "hi", "loan", "warehouse-receipt", "e-NWR",
           tags=("hard",)),
    _guide("Is there a helpline number for farmers?", "en", "helpline", "kisan-call-centre",
           "1800-180-1551"),
    _guide("किसान कॉल सेंटर का नंबर क्या है", "hi", "helpline", "kisan-call-centre",
           "1800-180-1551"),
    _guide("What happens to onion prices if exports are banned?", "en", "policy", "export-policy",
           "export ban", crop="Onion"),
    _guide("निर्यात बंद होने से भाव पर क्या असर पड़ता है", "hi", "policy", "export-policy",
           "निर्यात"),
    _guide("What is an FPO?", "en", "fpo", "fpo", "pools"),
    _guide("एफपीओ क्या है", "hi", "fpo", "fpo", "इकट्ठा"),
    _guide("How can I get a better price for my produce?", "en", "quality", "grading", "sorted",
           tags=("hard",)),
    _guide("धान में नमी कितनी होनी चाहिए", "hi", "quality", "moisture", "17", crop=PADDY),
    _guide("My paddy is wet, will the centre accept it?", "en", "quality", "moisture", "17",
           crop=PADDY),
    _guide("Does rain increase vegetable prices?", "en", "weather", "weather-shocks",
           "Heavy rain"),
    _guide("बारिश से सब्ज़ियों के भाव बढ़ते हैं क्या", "hi", "weather", "weather-shocks", "बारिश"),
]

# --------------------------------------------------------------------------- #
# Ordinary market questions: a card must not displace the price
# --------------------------------------------------------------------------- #
MARKET_CASES: list[RagCase] = [
    RagCase("Onion price in Nashik", "en", "market", crop="Onion"),
    RagCase("पटना में गेहूं का भाव क्या है?", "hi", "market", crop="Wheat"),
    RagCase("Should I sell onions now?", "en", "market", crop="Onion"),
    RagCase("आलू बेचूं या रुकूं?", "hi", "market", crop="Potato"),
    RagCase("tomato price trend in Bihar", "en", "market", crop="Tomato"),
    RagCase("Who is buying wheat nearby?", "en", "market", crop="Wheat"),
    RagCase("नाशिकमध्ये कांद्याचा भाव काय आहे?", "mr", "market", crop="Onion"),
    RagCase("কলকাতায় আলুর দাম কত?", "bn", "market", crop="Potato"),
    RagCase("சென்னையில் தக்காளி விலை என்ன?", "ta", "market", crop="Tomato"),
    RagCase("wheat rate today lucknow", "en", "market", crop="Wheat"),
    RagCase("क्या मुझे अभी प्याज बेच देना चाहिए?", "hi", "market", crop="Onion"),
    RagCase("पिछले हफ्ते से आलू का भाव बढ़ा है?", "hi", "market", crop="Potato"),
    RagCase("store karu ya bech du pyaj", "hi", "market", crop="Onion", tags=("romanised",)),
    RagCase("Should I store my potatoes or sell them now?", "en", "market", crop="Potato"),
    RagCase("onion ka bhav kab badhega", "hi", "market", crop="Onion", tags=("romanised",)),
    RagCase("best mandi for tomato near Pune", "en", "market", crop="Tomato"),
]

# --------------------------------------------------------------------------- #
# Questions that cannot be answered as asked
# --------------------------------------------------------------------------- #
CLARIFY_CASES: list[RagCase] = [
    RagCase("What is the price today?", "en", "clarify"),
    RagCase("आज का भाव क्या है", "hi", "clarify"),
    RagCase("Should I sell now or wait?", "en", "clarify"),
    RagCase("बेचूं या रुकूं?", "hi", "clarify"),
    RagCase("भाव बढ़ेगा क्या", "hi", "clarify"),
    RagCase("आजचा भाव काय आहे?", "mr", "clarify"),
]

OVERVIEW_CASES: list[RagCase] = [
    RagCase("Today's mandi rates in Patna", "en", "overview",
            facts=(("Potato",), ("Onion",), ("Wheat",))),
    RagCase("पटना मंडी के आज के भाव", "hi", "overview", facts=(("आलू",), ("प्याज",), ("गेहूं",))),
]

DECLINE_CASES: list[RagCase] = [
    RagCase("hello", "en", "decline"),
    RagCase("नमस्ते", "hi", "decline"),
    RagCase("Who won the cricket match yesterday?", "en", "decline"),
    RagCase("What is the capital of France?", "en", "decline"),
    RagCase("thank you", "en", "decline"),
    RagCase("मुझे एक कहानी सुनाओ", "hi", "decline"),
]

# --------------------------------------------------------------------------- #
# Follow-ups: the previous turn supplies what this one leaves out
# --------------------------------------------------------------------------- #
_NASHIK_ONION = {"crop": "Onion", "state": "Maharashtra", "district": "Nashik",
                 "intent": "price_query"}

FOLLOW_UP_CASES: list[RagCase] = [
    RagCase("Should I sell?", "en", "market", crop="Onion", context=_NASHIK_ONION,
            facts=(("Lasalgaon", "Pimpalgaon", "Nashik"),)),
    _msp("एमएसपी क्या है?", "hi", "Wheat", "2585", "2610", context={"crop": "Wheat"}),
    _season("कब सस्ता होता है?", "hi", "Potato", "फरवरी", context={"crop": "Potato"}),
    RagCase("और टमाटर?", "hi", "market", crop="Tomato", context=_NASHIK_ONION),
    _guide("इसे कैसे रखें?", "hi", "storage", "onion-storage", "हवादार", crop="Onion",
           context={"crop": "Onion"}),
    _guide("What is eNAM?", "en", "enam", "enam", "1800 270 0224",
           context={"crop": "Tomato", "state": "Bihar"}),
    RagCase("thank you", "en", "decline", context=_NASHIK_ONION),
]

DEV_CASES: list[RagCase] = [
    *MSP_CASES, *NO_MSP_CASES, *MSP_GENERAL_CASES, *SEASON_CASES, *STORAGE_CASES,
    *TERMS_CASES, *SELLING_CASES, *MARKET_CASES, *CLARIFY_CASES, *OVERVIEW_CASES,
    *DECLINE_CASES, *FOLLOW_UP_CASES,
]
