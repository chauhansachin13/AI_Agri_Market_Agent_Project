"""What a question is *about*, beyond the four market intents.

"What is the MSP of wheat?" and "what is wheat selling for?" are both price
questions to the intent classifier, and both used to get the same answer: a
mandi rate. The topic says which piece of knowledge the farmer is after —
the support price, the season, how to store the crop, what the mandi deducts
— so retrieval can fetch that card and the answer can lead with it.

Topics are detected the way intents are: weighted phrases in seven languages,
matched spelling-insensitively, the longest phrase claiming its span. A topic
needs a score of `THRESHOLD` to count, so one weak word ("loan", "grade")
never redirects an answer on its own; two together, or one specific phrase,
do. Most questions have no topic at all, and are answered as before.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from .triggers import Trigger, compile_triggers, match_triggers

THRESHOLD = 3

# Weight 4-5: a phrase that settles it. 3: enough on its own. 2: supporting
# evidence that needs company. Phrases prefixed "_" are cues, not topics: they
# refine a topic found by another phrase (see `_refine`).
TOPIC_TRIGGERS: dict[str, dict[str, int]] = {
    "msp": {
        "msp": 4, "minimum support price": 5, "support price": 4, "frp": 4,
        "fair and remunerative price": 5, "government rate": 3, "government price": 3,
        "govt rate": 3, "samarthan mulya": 4, "samarthan muly": 4, "sarkari rate": 3,
        "sarkari bhav": 3, "sarkari daam": 3, "sarkari dam": 3, "sarkari kimat": 3,
        "sarkar ne kitna": 3, "hamibhav": 4, "hami bhav": 4,
        "guaranteed price": 4, "guarantee price": 4, "assured price": 4,
        "procurement price": 4, "adharbhut kimat": 4, "adharbhut bhav": 4,
        "एमएसपी": 4, "एम एस पी": 4, "समर्थन मूल्य": 4, "न्यूनतम समर्थन": 4, "एफआरपी": 4,
        "सरकारी रेट": 3, "सरकारी भाव": 3, "सरकारी दाम": 3, "सरकारी दर": 3, "सरकारी कीमत": 3,
        "सरकार ने कितना": 3, "सरकार ने तय": 3,
        "हमीभाव": 4, "हमी भाव": 4, "आधारभूत किंमत": 4, "आधारभूत भाव": 4,
        "এমএসপি": 4, "সহায়ক মূল্য": 4, "সরকারি দর": 3, "সরকারি দাম": 3,
        "ஆதரவு விலை": 4, "எம்எஸ்பி": 4, "அரசு விலை": 3, "அரசு நிர்ணய": 3,
    },
    "procurement": {
        "sell at msp": 5, "sell my crop at msp": 5, "sell to the government": 4,
        "government procurement": 4, "procurement registration": 5, "msp registration": 5,
        "sarkari kharid": 4, "sarkari kharidi": 4,
        "सरकारी खरीद": 4, "सरकारी खरीदी": 4, "सरकार को बेच": 4, "सरकारी खरेदी": 4,
        "সরকারি ক্রয়": 4, "সরকারকে বিক্রি": 4, "அரசு கொள்முதல்": 4,
    },
    "season": {
        "which month": 4, "what month": 4, "which months": 4, "in which season": 4,
        "season": 3, "seasons": 3, "seasonal": 3, "harvest": 3, "harvested": 3, "harvesting": 3,
        "cheapest": 3, "costliest": 3, "dearest": 3, "best time": 3, "best month": 4,
        "right month": 4, "when is": 3, "when does": 3, "when do": 3, "when are": 3,
        "why do": 3, "why does": 3, "why are": 3, "why is": 3, "which states": 4,
        "which state": 4, "grow the most": 4, "what affects": 4, "what moves": 4,
        "what decides": 4, "what drives": 4, "peak arrival": 4, "peak arrivals": 4,
        "kis mahine": 4, "kaun se mahine": 4, "konse mahine": 4, "kab sasta": 4,
        "kab mehenga": 4, "kab mahanga": 4, "kab kam": 3, "kab jyada": 3, "kab zyada": 3,
        "sijan": 3, "katai kab": 4, "aavak kab": 4, "kis mausam": 4, "kis season": 4,
        "which season": 4, "किस मौसम": 4, "कौन से मौसम": 4, "किस सीजन": 4,
        "कब आता": 4, "कब आती": 4, "कब आते": 4,
        "किस महीने": 4, "कौन से महीने": 4, "कौनसे महीने": 4, "किन महीनों": 4, "कोन महीना": 4,
        "कवन महीना": 4, "सीजन": 3, "सीज़न": 3, "कटाई": 3, "तुड़ाई कब": 4, "आवक कब": 4,
        "सबसे सस्ता": 4, "सबसे सस्ती": 4, "सबसे कम भाव": 4, "कब सस्ता": 4, "कब सस्ती": 4,
        "कब महंगा": 4, "कब महंगी": 4, "कब कम": 3, "कब ज्यादा": 3, "कब जादे": 3,
        "कब बेसी": 3, "सही महीना": 4, "किस राज्य": 4, "कौन से राज्य": 4,
        "किन बातों": 3, "क्यों बढ़ता": 4, "क्यों बढ़ते": 4, "क्यों गिरता": 4, "क्यों घटता": 4,
        "कोणत्या महिन्यात": 4, "कोणत्या महिन्यांत": 4, "हंगाम": 3, "काढणी": 3,
        "कधी स्वस्त": 4, "कधी महाग": 4, "कधी जास्त": 3, "कधी कमी": 3, "आवक कधी": 4,
        "কোন মাসে": 4, "কোন মাস": 4, "মরসুম": 3, "মৌসুম": 3, "কখন বাড়ে": 4, "কখন কমে": 4,
        "কখন সস্তা": 4, "কখন বেশি": 3, "কখন কম": 3, "ফসল ওঠে": 3,
        "সবচেয়ে দামি": 4, "সবচেয়ে সস্তা": 4,
        "எந்த மாதம்": 4, "எந்த மாதத்தில்": 4, "எந்த மாதங்க": 4, "பருவம்": 3, "அறுவடை": 3,
        "எப்போது அதிகமாக": 4, "எப்போது குறைவாக": 4, "எப்போது மலிவு": 4,
    },
    "storage": {
        "how to store": 5, "how do i store": 5, "how should i store": 5, "how can i store": 5,
        "how to keep": 4, "how do i keep": 4, "how long can i keep": 5,
        "how long can i store": 5, "how long will": 3, "storage method": 5, "store safely": 4,
        "rot": 3, "rots": 3, "rotting": 3, "rotten": 3, "spoil": 3, "spoils": 3,
        "spoiling": 3, "spoilt": 3, "shelf life": 4, "keep them fresh": 4, "keep it fresh": 4,
        "insects": 3, "weevil": 4, "weevils": 4, "sprouting": 3, "cold storage": 2,
        "godown": 2, "storage": 2, "turn green": 4, "turns green": 4, "turning green": 4,
        "green potato": 4, "green potatoes": 4,
        "हरा पड़": 4, "हरे पड़": 4, "हरा हो जाता": 4, "हरे हो जाते": 4, "পোকা": 3,
        "கெட்டுப்போகா": 4,
        "kaise rakhe": 4, "kaise rakhu": 4, "kaise rakhen": 4, "kaise store": 4,
        "kharab na ho": 4, "kharab ho jata": 3, "kharab ho raha": 3, "sad raha": 4,
        "sad jata": 4, "sadne": 3, "ghun": 4, "bhandaran": 4, "kitne din rakh": 4,
        "कैसे रखें": 4, "कैसे रखूं": 4, "कैसे रखे": 4, "कैसे रखा": 4, "कैसे स्टोर": 4,
        "कैसे बचाएं": 3, "कैसे बचाऊं": 3, "भंडारण": 4, "सड़ने": 3, "सड़ रहा": 4, "सड़ जाता": 4,
        "सड़ता": 3, "खराब न हो": 4, "खराब ना हो": 4, "खराब हो जाता": 3, "खराब हो रहा": 3,
        "घुन": 4, "कीड़े": 3, "कीड़ा": 3, "कितने दिन रख": 4, "कितने दिन टिक": 4,
        "कोल्ड स्टोरेज": 2, "गोदाम": 2,
        "साठवण": 4, "साठवणूक": 4, "कशी साठवावी": 5, "कसा साठवावा": 5, "कसे साठवावे": 5,
        "साठवताना": 4, "कीड": 3, "सडतो": 4, "सडते": 4, "खराब होऊ नये": 4, "शीतगृह": 2,
        "মজুত": 3, "সংরক্ষণ": 4, "পচে": 3, "কীভাবে রাখব": 5, "কিভাবে রাখব": 5,
        "নষ্ট না হয়": 4, "হিমঘর": 2,
        "சேமிப்பது": 4, "சேமிப்பு": 3, "சேமிக்க": 3, "அழுகாமல்": 4, "அழுகல்": 3,
        "கெடாமல்": 4, "பூச்சி": 3,
    },
    "terms": {
        "modal price": 5, "modal": 4, "model price": 4, "model rate": 4, "model bhav": 4,
        "what is arrival": 5, "what are arrivals": 5, "meaning of arrival": 5,
        "retail price": 3, "retail": 3, "shop price": 4, "customers pay": 4,
        "customer pays": 4, "consumers pay": 4, "consumer pays": 4, "consumer price": 4,
        "maximum price": 4, "minimum price": 3, "max price": 4, "min price": 3,
        "min and max": 4, "minimum and maximum": 4,
        "न्यूनतम और अधिकतम": 4, "अधिकतम भाव": 4, "न्यूनतम भाव": 3, "अधिकतम दर": 4,
        "मॉडल भाव": 5, "मॉडल": 4, "मोडल": 4, "आवक क्या": 5, "आवक का मतलब": 5, "आवक का क्या": 5,
        "खुदरा": 3, "दुकान में": 3, "दुकान पर": 3,
        "मॉडल दर": 5, "आवक म्हणजे": 5, "किरकोळ": 3,
        "মোডাল": 4, "জোগান মানে": 5, "খুচরো": 3, "মোডাল দাম": 5,
        "மோடல்": 4, "வரத்து என்றால்": 5, "சில்லறை": 3,
    },
    "units": {
        "how many kg": 5, "how many kilos": 5, "how many kilograms": 5, "kg in": 4,
        "kilos in": 4, "one quintal": 3, "a quintal": 3, "per kg": 3, "kitne kilo": 4,
        "kitna kilo": 4, "ek quintal": 3, "ek kuntal": 3,
        "कितने किलो": 4, "कितना किलो": 4, "एक क्विंटल": 3, "एक कुंतल": 3, "केतना किलो": 4,
        "कतेक किलो": 4, "किती किलो": 4, "কত কেজি": 4, "এক কুইন্টাল": 3,
        "எத்தனை கிலோ": 4, "ஒரு குவிண்டால்": 3,
    },
    "data": {
        "where do these prices": 5, "where does this price": 5, "where do the prices": 5,
        "source of": 3, "is this price correct": 5, "is this price real": 5,
        "are these prices real": 5, "how old is": 3, "can i trust": 4, "agmarknet": 3,
        "live price": 4, "live prices": 4, "live rate": 4, "live rates": 4, "real time": 3,
        "old prices": 3, "latest prices": 3, "kitne purane": 4, "purane bhav": 3,
        "कितने पुराने": 4, "पुराने भाव": 3, "लाइव भाव": 4, "लाइव रेट": 4,
        "kahan se aata": 4, "kahan se aate": 4, "sahi hai kya": 3,
        "कहाँ से आते": 4, "कहां से आते": 4, "कहाँ से आता": 4, "कहां से आता": 4, "भाव सही है": 4,
        "एगमार्कनेट": 3, "कुठून येतात": 4, "কোথা থেকে": 4, "எங்கிருந்து": 4,
    },
    "enam": {
        "enam": 5, "e nam": 5, "national agriculture market": 5, "online mandi": 4,
        "sell online": 4, "online sell": 4, "online bech": 4, "online kaise bech": 5,
        "ई नाम": 5, "ईनाम": 4, "ऑनलाइन मंडी": 4, "ऑनलाइन बेच": 4, "ऑनलाइन बिक्री": 4,
        "ऑनलाइन विक्री": 4, "ऑनलाइन विक": 4,
        "ই ন্যাম": 5, "অনলাইনে বিক্রি": 4, "অনলাইন মান্ডি": 4,
        "இ நாம்": 5, "ஆன்லைனில்": 4, "ஆன்லைன் விற்பனை": 4,
    },
    "charges": {
        "commission": 3, "mandi fee": 4, "market fee": 4, "mandi tax": 4, "deduction": 3,
        "deductions": 3, "deduct": 3, "deducted": 3, "mandi charges": 4, "hamali": 3,
        "arhat": 3, "aadhat": 3, "adhat": 3, "dalali": 3, "katta hai": 3, "kitna katta": 4,
        "tax": 3, "taxes": 3, "fee": 3, "fees": 3, "टैक्स": 3, "शुल्क": 3,
        "कमीशन": 3, "मंडी शुल्क": 4, "मंडी टैक्स": 4, "कटौती": 3, "कटता": 3, "कटती": 3,
        "आढ़त": 3, "दलाली": 3, "हमाली": 3, "तुलाई": 3, "मंडी का खर्च": 4,
        "अडत": 3, "बाजार फी": 4, "कपात": 3, "तोलाई": 3,
        "কমিশন": 3, "বাজার ফি": 4, "কাটা যায়": 3, "আড়তদারি": 3,
        "தரகு": 3, "கமிஷன்": 3, "பிடித்தம்": 3, "சந்தைக் கட்டணம்": 4,
    },
    "transport": {
        "transport": 3, "transportation": 3, "freight": 3, "truck fare": 4, "truck rent": 4,
        "km away": 3, "another mandi": 3, "other mandi": 3, "far mandi": 3,
        "distant mandi": 3, "worth going": 4, "worth taking": 4, "worth travelling": 4,
        "worth the trip": 4, "kiraya": 3, "dhulai": 3, "truck": 3, "trucking": 3,
        "km": 2, "kms": 2, "kilometre": 2, "kilometres": 2, "kilometer": 2, "kilometers": 2,
        "किमी": 2, "किलोमीटर": 2, "কিমি": 2, "কিলোমিটার": 2, "கிலோமீட்டர்": 2,
        "dusri mandi": 3, "door ki mandi": 3,
        "भाड़ा": 3, "किराया": 3, "ढुलाई": 3, "दूसरी मंडी": 3, "दूर की मंडी": 3, "ट्रक का": 2,
        "वाहतूक": 3, "भाडे": 3, "दुसऱ्या मंडईत": 3, "दूरच्या मंडईत": 3,
        "পরিবহন": 3, "গাড়ি ভাড়া": 4, "দূরের মান্ডি": 3,
        "போக்குவரத்து": 3, "லாரி வாடகை": 4,
    },
    "quality": {
        "grading": 4, "sorting": 3, "moisture": 4, "wet": 3, "damp": 3, "get a better price": 4,
        "get better price": 4, "get a higher price": 4, "improve the price": 4, "grade": 2,
        "quality": 2, "nami": 3, "gila": 3, "geela": 3, "achha bhav kaise": 5,
        "jyada bhav kaise": 5,
        "नमी": 4, "गीला": 3, "गीली": 3, "ग्रेडिंग": 4, "छँटाई": 3, "छंटाई": 3,
        "अच्छा भाव कैसे": 5, "ज्यादा भाव कैसे": 5, "बेहतर भाव कैसे": 5,
        "ओलावा": 4, "ओलसर": 3, "प्रतवारी": 4, "चांगला भाव कसा": 5,
        "আর্দ্রতা": 4, "ভেজা": 3, "বাছাই": 3, "ভালো দাম কীভাবে": 5,
        "ஈரப்பதம்": 4, "ஈரமான": 3, "தரம் பிரி": 4,
    },
    "loan": {
        "warehouse receipt": 5, "loan against": 4, "pledge loan": 5, "pledge": 3, "e nwr": 5,
        "enwr": 5, "distress sale": 4, "need money": 3, "loan": 2, "godown loan": 5,
        "paise ki zarurat": 3, "paise ki jarurat": 3, "paise chahiye": 3, "fasal par loan": 5,
        "fasal par karz": 5, "need cash": 3, "cash": 2, "other than selling": 4,
        "instead of selling": 4, "without selling": 4, "bank loan": 2, "bina beche": 4,
        "bank se loan": 2, "बैंक से लोन": 2, "बैंक लोन": 2, "बिना बेचे": 4, "बेचे बिना": 4,
        "गोदाम रसीद": 5, "फसल पर लोन": 5, "फसल पर कर्ज": 5, "अनाज पर लोन": 5,
        "पैसे की ज़रूरत": 3, "पैसे की जरूरत": 3, "पैसों की ज़रूरत": 3, "पैसा चाहिए": 3,
        "मजबूरी में": 3, "लोन": 2, "कर्ज": 2, "ऋण": 2,
        "गोदाम पावती": 5, "तारण कर्ज": 5, "पैशांची गरज": 3,
        "গুদাম রসিদ": 5, "ঋণ": 2, "টাকার দরকার": 3,
        "கிடங்கு ரசீது": 5, "கடன்": 2, "பணம் தேவை": 3,
    },
    "helpline": {
        "helpline": 5, "toll free": 4, "call centre": 4, "call center": 4, "kisan call": 5,
        "who can i call": 4, "whom to call": 4, "kisko call": 4,
        "हेल्पलाइन": 5, "हेल्पलाईन": 5, "कॉल सेंटर": 4, "टोल फ्री": 4, "किसको फोन": 4,
        "किससे बात": 3, "হেল্পলাইন": 5, "কাকে ফোন": 4, "உதவி எண்": 5,
    },
    "policy": {
        "export ban": 5, "exports are banned": 5, "export is banned": 5, "ban on export": 5,
        "minimum export price": 5, "stock limit": 4, "stock limits": 4, "import duty": 4,
        "export": 2, "exports": 2, "niryat band": 5, "niryat": 2,
        "ban": 2, "bans": 2, "banned": 2, "prohibit": 2, "prohibited": 2,
        "रोक": 2, "पाबंदी": 2, "प्रतिबंध": 2, "बंदी": 2,
        "निर्यात बंद": 5, "निर्यात पर रोक": 5, "निर्यात बंदी": 5, "स्टॉक सीमा": 4,
        "स्टॉक लिमिट": 4, "आयात शुल्क": 4, "निर्यात": 2,
        "निर्यातबंदी": 5, "साठा मर्यादा": 4,
        "রপ্তানি বন্ধ": 5, "রপ্তানি নিষেধ": 5, "রপ্তানি": 2,
        "ஏற்றுமதித் தடை": 5, "ஏற்றுமதி தடை": 5, "ஏற்றுமதி": 2,
    },
    "fpo": {
        "fpo": 5, "farmer producer": 5, "producer organisation": 5, "producer company": 5,
        "farmer group": 5, "farmers group": 5, "farmer groups": 5, "kisan samuh": 5,
        "किसान समूह": 5, "समूह बनाकर": 4, "शेतकरी गट": 5, "কৃষক গোষ্ঠী": 5, "உழவர் குழு": 5,
        "एफपीओ": 5, "किसान उत्पादक": 5, "शेतकरी उत्पादक": 5, "কৃষক উৎপাদক": 5,
        "உழவர் உற்பத்தியாளர்": 5,
    },
    "weather": {
        "rain": 3, "rains": 3, "rainfall": 3, "flood": 3, "floods": 3, "heat wave": 4,
        "heatwave": 4, "barish": 3, "baarish": 3, "weather": 4, "mausam": 3,
        "temperature": 3, "tapman": 3,
        "बारिश": 3, "बाढ़": 3, "लू": 3, "पाऊस": 3, "বৃষ্টি": 3, "மழை": 3, "मौसम": 3,
        "हवामान": 4, "तापमान": 3, "আবহাওয়া": 4, "வானிலை": 4,
    },
    # Not a market question at all: how to grow the crop. Recognised so that
    # it is sent to the people who answer it, not answered with a price.
    "farming": {
        "fertiliser": 4, "fertilisers": 4, "fertilizer": 4, "fertilizers": 4, "urea": 4,
        "dap": 4, "manure": 3, "pesticide": 4, "pesticides": 4, "insecticide": 4,
        "fungicide": 4, "weedicide": 4, "herbicide": 4, "spray": 3, "disease": 3,
        "diseases": 3, "pest": 3, "pests": 3, "which seed": 4, "seed variety": 4,
        "best seed": 4, "which variety": 4, "sow": 3, "sowing": 3, "sown": 3,
        "how to grow": 5, "grow": 3, "growing": 3, "cultivation": 4,
        "cultivate": 4, "irrigation": 4, "irrigate": 4, "yield": 3, "per acre": 3,
        "khad": 4, "dawa": 3, "dawai": 3, "rog": 3, "bimari": 3, "kaun sa beej": 4,
        "buwai": 4,
        "buai": 4, "kheti kaise": 5, "sinchai": 4, "paidawar": 3,
        "खाद": 4, "उर्वरक": 4, "यूरिया": 4, "डीएपी": 4, "कीटनाशक": 4, "दवा": 3, "दवाई": 3,
        "रोग": 3, "बीमारी": 3, "कौन सा बीज": 4, "कौन सी किस्म": 4, "बीज कहाँ": 4, "बीज कहां": 4,
        "बुवाई": 4, "बुआई": 4, "बोआई": 4, "खेती कैसे": 5,
        "सिंचाई": 4, "पैदावार": 3, "छिड़काव": 4,
        "खत": 4, "बियाणे": 4, "फवारणी": 4, "कीडनाशक": 4, "पेरणी": 4, "लागवड": 4, "सिंचन": 4,
        "সার": 4, "কোন বীজ": 4, "কীটনাশক": 4, "চাষ কীভাবে": 5, "সেচ": 4,
        "உரம்": 4, "எந்த விதை": 4, "பூச்சிக்கொல்லி": 4, "நோய்": 3, "சாகுபடி": 4, "பாசனம்": 4,
    },
    # --- cues ---------------------------------------------------------------
    "_how_sell": {
        "how do i sell": 3, "how to sell": 3, "how can i sell": 3, "register": 3,
        "registration": 3, "kaise beche": 3, "kaise bechu": 3, "kaise bechen": 3,
        "कैसे बेचें": 3, "कैसे बेचूं": 3, "कैसे बेचे": 3, "पंजीकरण": 3, "रजिस्ट्रेशन": 3,
        "कसे विकावे": 3, "कशी विक्री": 3, "नोंदणी": 3, "কীভাবে বিক্রি": 3, "নথিভুক্ত": 3,
        "এমএসপিতে বিক্রি": 3, "বিক্রি করতে": 3, "কী করতে হবে": 3,
        "எப்படி விற்பது": 3, "பதிவு": 3,
    },
    # Cues that only mean something in pairs (see `_PAIRS`). "kab" (when) is a
    # season question beside "sasta" (cheap) and a forecast question beside
    # "badhega" (will rise); "kaise" (how) is a storage question beside
    # "rakhe" (keep) and a selling one beside "beche". Pairing them, wherever
    # they sit in the sentence, lets a farmer put words in between — "pyaz ko
    # lambe samay tak kaise surakshit rakhe" — or ask in an order no phrase
    # anticipated. Rise and fall are deliberately not `_move` words: "when
    # will it rise" asks for a forecast, not the crop calendar.
    "_when": dict.fromkeys((
        "when", "kab", "kab tak", "kis samay", "kis waqt", "कब", "कब तक", "किस समय", "कहिया",
        "कधी", "केव्हा", "কখন", "কোন সময়", "কোন সময়ে", "எப்போது",
    ), 1),
    "_move": dict.fromkeys((
        "cheap", "cheaper", "costly", "expensive", "dear", "high", "highest", "low",
        "lowest", "available", "arrive", "arrives", "come in", "comes in",
        "sasta", "sasti", "saste", "mehnga", "mehngi", "mehnge", "mahanga", "mahangi",
        "mehenga", "mehengi", "aata", "aati", "aate", "milta", "milti", "milte",
        "सस्त", "महंगा", "महंगी", "महंगे", "महँगा", "महँगी", "ऊँच", "ऊंचा", "ऊँचा", "ऊंची", "ऊँची",
        "मिलता", "मिलती", "मिलते", "भेटैत", "भेटत", "स्वस्त", "महाग",
        "येतो", "येते", "मिळतो", "मिळते",
        "সস্তা", "দামি", "আসে", "পাওয়া যায়", "மலிவாக", "மலிவு", "கிடைக்கும்", "வரும்",
    ), 1),
    "_where": dict.fromkeys((
        "where", "kahan", "kaha", "कहाँ", "कहां", "कुठे", "কোথায়", "எங்கே", "எங்கு",
    ), 1),
    "_grown": dict.fromkeys((
        "grown", "produced", "production", "paida", "ugaya", "ugta", "पैदा", "उगाया", "उगता",
        "उत्पादन", "पिकतो", "पिकते", "উৎপাদন", "চাষ হয়", "விளைகிறது", "உற்பத்தி",
    ), 1),
    "_how": dict.fromkeys((
        "how", "best way", "what to do", "kaise", "kese", "kya kare", "kya karen", "कैसे",
        "क्या करें", "क्या करे", "कसे", "कशी", "कसा", "কীভাবে", "কিভাবে", "কেমন করে", "எப்படி",
        "என்ன செய்வது", "என்ன செய்ய",
    ), 1),
    "_keep": dict.fromkeys((
        "keep", "kept", "preserve", "store", "stored", "storing", "rakhe",
        "rakhen", "rakhu", "rakhna", "rakhein", "rakhte", "rakhne", "surakshit", "bachaye",
        "bachayen", "रखें", "रखे", "रखूं", "रखना", "रखने", "रखते", "सुरक्षित", "बचाएं", "टिकव",
        "टिकेल", "टिकते", "ठेवा", "ठेवाव", "ठेवायच", "साठवा", "রাখব", "রাখলে", "রাখা",
        "রাখতে", "வைப்பது", "வைக்க", "பாதுகாப்பது", "பாதுகாக்க",
    ), 1),
    "_duration": dict.fromkeys((
        "how long", "how many days", "how many months", "kitne din", "kitne dino",
        "kitne mahine", "कितने दिन", "कितने दिनों", "कितने महीने", "किती दिवस", "जास्त दिवस",
        "কত দিন", "কতদিন", "எத்தனை நாள்", "எத்தனை மாதம்",
    ), 1),
    # "last" pairs only with a duration: "how many months do onions last", not
    # "how was the price last week".
    # A potato turning green in store: "आलू हरा क्यों पड़ जाता है रखने पर".
    "_green": dict.fromkeys(("green", "hara", "hare", "हरा", "हरे", "हिरवा", "সবুজ", "பச்சை"), 1),
    "_last": dict.fromkeys(("last", "lasts", "tikta", "tikti", "टिकता", "टिकती", "টেকে"), 1),
    "_govt": dict.fromkeys((
        "government", "govt", "sarkar", "sarkari", "सरकार", "सरकारी", "शासन", "शासकीय",
        "সরকার", "সরকারি", "அரசு", "அரசாங்கம்",
    ), 1),
    "_buy": dict.fromkeys((
        "buy", "buys", "bought", "purchase", "procure", "procures", "kharid", "kharide",
        "kharidegi", "kharidti", "खरीद", "खरेदी", "কিনবে", "কেনে", "ক্রয়", "வாங்கும்",
    ), 1),
    "_sell": dict.fromkeys((
        "sell", "selling", "sold", "bech", "bechna", "bechne", "bechu", "बेच", "बेचने", "बेचना",
        "बेचें", "बेचू", "बेचे", "विकण्या",
        "विकाय", "विक्री", "বিক্রি", "விற்க", "விற்பது", "விற்பனை",
    ), 1),
    "_docs": dict.fromkeys((
        "documents", "document", "papers", "kagaz", "kagaj", "कागज", "कागजात", "दस्तावेज",
        "कागदपत्र", "কাগজ", "নথি", "ஆவணம்", "ஆவணங்கள்",
    ), 1),
    "_why": dict.fromkeys(("why", "kyu", "kyun", "kyon", "क्यों", "क्यूं", "কেন", "ஏன்"), 1),
    "_consumer": dict.fromkeys((
        "customer", "customers", "consumer", "consumers", "shop", "shops", "dukan", "dukaan",
        "grahak", "दुकान", "ग्राहक", "গ্রাহক", "দোকান", "கடை", "வாடிக்கையாளர்",
    ), 1),
    "_bazar": dict.fromkeys(("bazar", "bazaar", "baazar", "बाजार", "बाज़ार", "বাজারে"), 1),
    "_mandi": dict.fromkeys(("mandi", "mandiyon", "मंडी", "मंडई", "মান্ডি", "மண்டி"), 1),
    # A unit conversion names two units: "ek ton me kitne quintal".
    "_unit_quintal": dict.fromkeys((
        "quintal", "quintals", "kuntal", "क्विंटल", "कुंतल", "কুইন্টাল", "குவிண்டால்",
    ), 1),
    "_unit_kg": dict.fromkeys((
        "kg", "kgs", "kilo", "kilos", "kilogram", "kilograms", "किलो", "किलोग्राम", "কেজি", "கிலோ",
    ), 1),
    "_unit_ton": dict.fromkeys(("ton", "tons", "tonne", "tonnes", "टन", "টন", "டன்"), 1),
}


# Cues added in the December 2026 pass where a topic had almost nothing in a
# language: Bengali and Tamil had one to four cues for most topics, Marathi
# and romanised Hindi few for procurement, loans and helplines. Weights follow
# the table above; a weight already set there wins.
_ADDED_TOPIC_TRIGGERS: dict[str, dict[str, int]] = {
    "msp": {
        "सरकारी खरीद भाव": 5, "सरकारी खरीद मूल्य": 5, "sarkari kharid bhav": 5,
        "msp kitna": 4, "msp kya hai": 4, "sarkari bhaav": 3, "সরকারি মূল্য": 3,
        "সরকারি দামে": 3, "அரசு கொள்முதல் விலை": 4, "किमान आधारभूत": 4,
    },
    "procurement": {
        "purchase centre": 4, "purchase center": 4, "procurement centre": 4,
        "procurement center": 4, "kharid kendra": 3, "sarkari kendra": 3,
        "खरीद केंद्र": 4, "सरकारी केंद्र": 3, "क्रय केंद्र": 4, "खरेदी केंद्र": 4,
        "ক্রয় কেন্দ্র": 4, "সরকারি কেন্দ্র": 4, "கொள்முதல் மையம்": 4,
    },
    "season": {
        "सबसे कम होते": 4, "सबसे कम होता": 4, "सबसे कम होती": 4, "सबसे कम रहते": 4,
        "सबसे ज्यादा होते": 4, "सबसे ज्यादा होता": 4, "best months": 4,
        "cheapest months": 4, "costliest months": 4, "कवना महीना": 4, "कवना महिना": 4,
        "வரத்து எப்போது": 4, "எப்போது அதிகம்": 4, "எப்போது குறைவு": 4,
        "কখন ওঠে": 4, "কখন আসে": 4, "কোন সময় পাওয়া": 4, "எப்போது வரும்": 4,
        "எப்போது கிடைக்கும்": 4, "சீசன்": 3, "कधी येतो": 4, "कधी येते": 4, "हंगाम कधी": 4,
        "कहिया सस्ता": 4, "कहिया आवेला": 4,
    },
    "storage": {
        "cold store": 3, "what care": 4, "precautions": 4, "precaution": 4,
        "क्या सावधानी": 4, "सावधानी": 3, "काय काळजी": 4, "काळजी घ्यावी": 4,
        "how to protect": 3, "kitne din tikega": 4, "kitne din tikta": 4,
        "কতদিন রাখা যায়": 5, "পচন": 3, "எத்தனை நாள் வைக்கலாம்": 5, "किती दिवस टिकतो": 5,
        "किती दिवस टिकते": 5,
    },
    "terms": {
        "மாடல் விலை": 5, "மாடல்": 4, "का मतलब": 3, "matlab kya": 3, "म्हणजे काय": 3,
        "মানে কী": 3, "என்றால் என்ன": 3, "what does it mean": 3,
        "modal rate": 5, "मॉडल रेट": 5, "মডেল দাম": 5, "average price": 3, "औसत भाव": 3,
        "সর্বোচ্চ দাম": 4, "সর্বনিম্ন দাম": 3, "அதிகபட்ச விலை": 4, "குறைந்தபட்ச விலை": 3,
        "किमान दर": 3, "कमाल दर": 4,
    },
    "data": {
        "website": 3, "वेबसाइट": 3, "किस साइट": 4, "कहां से लेते": 4, "कहाँ से लेते": 4,
        "ওয়েবসাইট": 3, "இணையதளம்": 3,
        "source kya": 4, "स्रोत": 3, "सोर्स": 3, "সূত্র": 3, "কোন ওয়েবসাইট": 4, "ஆதாரம்": 3,
        "माहिती कुठून": 4, "भाव कुठून": 4, "দাম কোথা থেকে": 5, "விலை எங்கிருந்து": 5,
    },
    "charges": {
        "mandi shulk": 4, "मंडी फीस": 4, "আড়তদারের কমিশন": 4, "மண்டி கட்டணம்": 4,
    },
    "transport": {
        # Not romanised "bhada": spelling folding makes it "badha" (has it risen).
        "गाड़ी भाड़ा": 4, "मालवाहतूक": 3, "ভাড়া": 2,
        "வண்டி வாடகை": 4,
    },
    "quality": {
        "nami kitni": 4, "kitni nami": 4,
        "গ্রেডিং": 4, "தரம்": 2, "தரம் பிரித்து": 4,
    },
    "loan": {
        "godam rasid": 5, "godown receipt": 5, "warehouse loan": 5, "गोदाम कर्ज": 5,
        "गुदाम रसीद": 5, "গুদামের রসিদ": 5, "ফসলের উপর ঋণ": 5, "சேமிப்புக் கிடங்கு": 4,
        "तारण": 3,
    },
    "helpline": {
        "किसान कॉल सेंटर": 5, "phone number": 3, "फोन नंबर": 3, "ফোন নম্বর": 3,
        "தொலைபேசி எண்": 3, "ஹெல்ப்லைன்": 5, "விவசாயிகள் அழைப்பு": 5,
    },
    "policy": {
        "export band": 5, "niryat par rok": 5, "আমদানি শুল্ক": 4, "आयात": 2,
    },
    "fpo": {
        "fpc": 4, "उत्पादक संगठन": 5, "उत्पादक कंपनी": 5,
    },
    "farming": {
        "பூச்சி மருந்து": 4, "পোকা মারার": 4, "রোগ": 3, "औषध फवारणी": 4, "इल्ली": 4,
        "माहू": 4, "keet": 3, "कीट": 3,
    },
}
for _topic, _cues in _ADDED_TOPIC_TRIGGERS.items():
    for _cue, _weight in _cues.items():
        TOPIC_TRIGGERS[_topic].setdefault(_cue, _weight)
del _topic, _cues, _cue, _weight

# (cue, cue, topic): both cues present make a question about the topic.
_PAIRS = (
    ("_when", "_move", "season"),
    ("_where", "_grown", "season"),
    ("_how", "_keep", "storage"),
    ("_duration", "_keep", "storage"),
    ("_duration", "_last", "storage"),
    ("_green", "_keep", "storage"),
    ("_govt", "_sell", "procurement"),
    ("_govt", "_buy", "msp"),
    ("_why", "_consumer", "terms"),
)
PAIR_WEIGHT = 4

# Where two topics score the same, the more specific one answers.
_PRIORITY = (
    "procurement", "enam", "msp", "units", "terms", "storage", "charges", "transport",
    "loan", "helpline", "fpo", "policy", "quality", "data", "farming", "season", "weather",
)

# Topics whose card is about one crop: without a crop there is nothing to say.
NEEDS_CROP = frozenset({"season"})
# Topics a crop question already answers better from live data.
ONLY_WITHOUT_CROP = frozenset({"weather"})


@dataclass(frozen=True)
class Topic:
    name: str | None
    score: float = 0.0

    def __bool__(self) -> bool:
        return self.name is not None


@lru_cache(maxsize=1)
def _triggers() -> tuple[Trigger, ...]:
    # Latin phrases must be whole words here. Spelling-folding is what lets
    # "bhav" match "bhaav", but it also makes "bhada" (fare) and "badha"
    # (rose) the same key, and a topic firing on the wrong one replaces the
    # answer; an intent merely adds to a score.
    return compile_triggers(TOPIC_TRIGGERS, latin_whole_word=True)


def score_topics(text: str) -> dict[str, float]:
    scores: dict[str, float] = {}
    for _begin, _end, trigger in match_triggers(text, _triggers()):
        scores[trigger.label] = scores.get(trigger.label, 0.0) + trigger.weight
    return scores


def _refine(raw: dict[str, float]) -> dict[str, float]:
    """Turn cues into topics, and drop the cues.

    Pairs of cues name a topic (`_PAIRS`); two units name a conversion; and
    "how do I sell" beside "MSP" is a question about procurement.
    """
    cues = {name for name, value in raw.items() if name.startswith("_") and value > 0}
    scores = {name: value for name, value in raw.items() if not name.startswith("_")}

    def add(topic: str, weight: float = PAIR_WEIGHT) -> None:
        scores[topic] = scores.get(topic, 0.0) + weight

    for first, second, topic in _PAIRS:
        if first in cues and second in cues:
            add(topic)
    # Buying from or selling to the government, asked "how", or with the
    # papers it takes, is about procurement — not about the rate itself.
    dealing = "_buy" in cues or "_sell" in cues
    if "_govt" in cues and dealing and cues & {"_how", "_docs", "_how_sell"}:
        add("procurement")
    if "_docs" in cues and scores.get("msp", 0.0) >= THRESHOLD:
        add("procurement")
    # "Cheap in the mandi, dear in the bazaar — why?"
    if {"_why", "_bazar", "_mandi"} <= cues:
        add("terms")
    if len(cues & {"_unit_quintal", "_unit_kg", "_unit_ton"}) >= 2:
        add("units")

    how_sell = raw.get("_how_sell", 0.0)
    if how_sell:
        if scores.get("enam", 0.0) >= THRESHOLD:
            scores["enam"] += how_sell
        elif scores.get("msp", 0.0) >= THRESHOLD or scores.get("procurement", 0.0) > 0:
            scores["procurement"] = scores.get("procurement", 0.0) + scores.pop("msp", 0.0) + how_sell
    return scores


def topic_scores(text: str) -> dict[str, float]:
    """The evidence for each topic in a question, cues already combined."""
    return _refine(score_topics(text))


def detect_topic(text: str, crop: str | None = None) -> Topic:
    """The knowledge topic a question is about, or an empty `Topic`."""
    scores = topic_scores(text)
    candidates = [
        (score, -_PRIORITY.index(name), name)
        for name, score in scores.items()
        if score >= THRESHOLD and name in _PRIORITY
        and not (name in NEEDS_CROP and crop is None)
        and not (name in ONLY_WITHOUT_CROP and crop is not None)
    ]
    if not candidates:
        return Topic(None)
    score, _, name = max(candidates)
    return Topic(name, score)
