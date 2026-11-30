"""The holdout for retrieval-augmented answering.

Written after the retrieval layer was built and tuned on `eval/rag_cases.py`,
and written to be unlike it: other verbs, other ways into the same question,
more Marathi, Bengali, Tamil, Bhojpuri and Maithili, questions with no obvious
keyword ("what is the guaranteed price"), market questions salted with words
that belong to a knowledge topic ("cold storage potato rate"), and questions
the knowledge base does not cover at all.

Its first, untouched run is the only honest estimate of how the system does
on a question nobody anticipated; that figure is recorded in
`docs/ACCURACY.md` and in the Accuracy page's history, and does not change
when the code does. Anything fixed against this file afterwards turns it into
development data, and is reported as such.

Where a question is typed in Latin script but is not English, either Hindi or
English wording of the fact is accepted: the test is whether the fact was
stated, and which language the answer came back in is scored separately.
"""

from __future__ import annotations

from eval.rag_cases import (
    BAJRA, GRAM, MASUR, MOONG, NO_MSP, PADDY, TUR, RagCase, _guide, _msp, _season,
)

MSP_CASES: list[RagCase] = [
    _msp("wheat ka sarkari daam kya chal raha hai", "hi", "Wheat", "2585", "2610"),
    _msp("धान सरकार कितने में खरीदेगी इस साल", "hi", PADDY, "2441", tags=("hard",)),
    _msp("What's the guaranteed price for maize this year?", "en", "Maize", "2410",
         tags=("hard",)),
    _msp("arhar ka msp kitna hua", "hi", TUR, "8450"),
    _msp("mungachi adharbhut kimmat", "mr", MOONG, "8780", tags=("hard", "romanised")),
    _msp("हरभऱ्याचा हमीभाव सांगा", "mr", GRAM, "5875", "5958"),
    _msp("गव्हाचा हमीभाव किती?", "mr", "Wheat", "2585", "2610"),
    _msp("সরষের এমএসপি কত টাকা", "bn", "Mustard", "6200", "6613"),
    _msp("গমের ন্যূনতম সহায়ক মূল্য", "bn", "Wheat", "2585", "2610"),
    _msp("பருத்தி ஆதரவு விலை எவ்வளவு?", "ta", "Cotton", "8267"),
    _msp("நிலக்கடலை MSP என்ன", "ta", "Groundnut", "7517"),
    _msp("मूंग के समर्थन मूल्य केतना बा", "bho", MOONG, "8780"),
    _msp("धानक सरकारी रेट की अछि", "mai", PADDY, "2441"),
    _msp("msp of bajra", "en", BAJRA, "2900"),
    _msp("minimum support price cotton long staple", "en", "Cotton", "8667"),
    _msp("jute msp 2026-27", "en", "Jute", "5925"),
    _msp("ganne ka frp kitna hai", "hi", "Sugarcane", "365"),
    _msp("What is the MSP for copra?", "en", "Copra", "12027"),
    _msp("masoor dal msp", "en", MASUR, "7000", "7390"),
    _msp("chana ka sarkari rate is saal", "hi", GRAM, "5875", "5958"),
    _msp("My wheat is getting less than MSP in the mandi, what is the MSP?", "en", "Wheat",
         "2585"),
    RagCase("Is there an MSP for potatoes?", "en", "answer", "msp", "guide:msp-explained",
            ((NO_MSP["en"],),), crop="Potato"),
    RagCase("टमाटर पर एमएसपी मिलता है क्या", "hi", "answer", "msp", "guide:msp-explained",
            ((NO_MSP["hi"],),), crop="Tomato"),
    RagCase("लसणाला हमीभाव आहे का", "mr", "answer", "msp", "guide:msp-explained",
            ((NO_MSP["mr"],),), crop="Garlic"),
]

MSP_GENERAL_CASES: list[RagCase] = [
    _guide("msp kya hota hai samjhao", "hi", "msp", "msp-explained", "22"),
    _guide("किन फसलों पर एमएसपी मिलता है", "hi", "msp", "msp-explained", "22"),
    _guide("How do I register to sell paddy to the government?", "en", "procurement",
           "msp-procurement", "register", crop=PADDY),
    _guide("सरकारी केंद्र पर धान बेचने के लिए क्या कागज़ चाहिए", "hi", "procurement",
           "msp-procurement", "आधार", crop=PADDY, tags=("hard",)),
    _guide("हमीभावाने सोयाबीन विकण्यासाठी नोंदणी कशी करायची", "mr", "procurement",
           "msp-procurement", "नोंदणी", crop="Soyabean"),
    _guide("এমএসপিতে ধান বিক্রি করতে কী করতে হবে", "bn", "procurement", "msp-procurement",
           "নথিভুক্ত", crop=PADDY, tags=("hard",)),
]

SEASON_CASES: list[RagCase] = [
    _season("In which months are potato prices highest?", "en", "Potato", "October"),
    _season("what time of year is onion cheapest", "en", "Onion", "April", tags=("hard",)),
    _season("mustard harvest months", "en", "Mustard", "March"),
    _season("soyabean kab aati hai mandi me", "hi", "Soyabean", "अक्टूबर", "October",
            tags=("hard", "romanised")),
    _season("लहसुन कब सस्ता मिलता है", "hi", "Garlic", "मार्च"),
    _season("धान की आवक किस महीने में सबसे ज्यादा होती है", "hi", PADDY, "अक्टूबर"),
    _season("कपास का सीजन कब से कब तक रहता है", "hi", "Cotton", "नवंबर"),
    _season("आम कब आता है बाजार में", "hi", "Mango", "मार्च", "मई", tags=("hard",)),
    _season("टोमॅटोचा भाव कधी जास्त असतो?", "mr", "Tomato", "जून"),
    _season("हळदीचा हंगाम कोणता", "mr", "Turmeric", "फेब्रुवारी"),
    _season("আলু কোন সময়ে সবচেয়ে দামি হয়", "bn", "Potato", "অক্টোবর", tags=("hard",)),
    _season("টমেটোর মরসুম কখন", "bn", "Tomato", "ডিসেম্বর"),
    _season("வெங்காயம் எந்த மாதங்களில் மலிவாக கிடைக்கும்?", "ta", "Onion", "ஏப்ரல்"),
    _season("மஞ்சள் அறுவடை எப்போது", "ta", "Turmeric", "பிப்ரவரி"),
    _season("आलू के भाव कब ऊँच रहेला", "bho", "Potato", "अक्टूबर", tags=("hard",)),
    _season("गहूम कहिया सस्त भेटैत अछि", "mai", "Wheat", "अप्रैल", tags=("hard",)),
    _season("Where is most of India's cotton grown?", "en", "Cotton", "Gujarat", tags=("hard",)),
    _season("What drives wheat prices?", "en", "Wheat", "MSP"),
    _season("Why does tomato get so cheap in winter?", "en", "Tomato", "December"),
    _season("banana kis mausam me milta hai", "hi", "Banana", "साल भर", "through the year",
            tags=("hard", "romanised")),
    _season("litchi kab tak milti hai", "hi", "Litchi", "मई", "May", tags=("hard", "romanised")),
]

STORAGE_CASES: list[RagCase] = [
    _guide("My onions are sprouting in storage, what am I doing wrong?", "en", "storage",
           "onion-storage", "ventilated", crop="Onion"),
    _guide("pyaz ko lambe samay tak kaise surakshit rakhe", "hi", "storage", "onion-storage",
           "हवादार", "ventilated", crop="Onion", tags=("hard", "romanised")),
    _guide("आलू हरा क्यों पड़ जाता है रखने पर", "hi", "storage", "potato-storage", "रोशनी",
           crop="Potato", tags=("hard",)),
    _guide("धान को घर में कैसे सुरक्षित रखें", "hi", "storage", "grain-storage", "हवाबंद",
           crop=PADDY),
    _guide("चना में कीड़े लग जाते हैं, क्या उपाय है", "hi", "storage", "grain-storage", "हवाबंद",
           crop=GRAM),
    _guide("बटाटे जास्त दिवस कसे टिकवायचे?", "mr", "storage", "potato-storage", "शीतगृह",
           crop="Potato", tags=("hard",)),
    _guide("गहू साठवताना काय काळजी घ्यावी", "mr", "storage", "grain-storage", "हवाबंद",
           crop="Wheat"),
    _guide("ধান ঘরে কীভাবে রাখলে পোকা ধরবে না", "bn", "storage", "grain-storage", "বায়ুরোধী",
           crop=PADDY),
    _guide("தக்காளி சீக்கிரம் கெட்டுப்போகாமல் இருக்க என்ன செய்வது", "ta", "storage",
           "perishables", "கிரேட்", crop="Tomato", tags=("hard",)),
    _guide("நெல்லை பூச்சி தாக்காமல் எப்படி சேமிப்பது", "ta", "storage", "grain-storage",
           "காற்றுப்புகாத", crop=PADDY),
    _guide("best way to keep garlic after harvest", "en", "storage", "onion-storage",
           "ventilated", crop="Garlic", tags=("hard",)),
    _guide("how many months do rabi onions last", "en", "storage", "onion-storage", "months",
           crop="Onion", tags=("hard",)),
]

TERMS_CASES: list[RagCase] = [
    _guide("what is the difference between min price, max price and modal price", "en",
           "terms", "modal-price", "most of the produce"),
    _guide("मंडी में न्यूनतम और अधिकतम भाव का क्या मतलब होता है", "hi", "terms", "modal-price",
           "सबसे ज़्यादा माल", tags=("hard",)),
    _guide("1 quintal = ? kg", "en", "units", "quintal", "100 kg", tags=("hard",)),
    _guide("ek ton me kitne quintal hote hai", "hi", "units", "quintal", "10 क्विंटल",
           "10 quintals", tags=("hard", "romanised")),
    _guide("क्विंटल आणि किलो यात काय फरक", "mr", "units", "quintal", "100 किलो", tags=("hard",)),
    _guide("மண்டியில் வரத்து என்றால் என்ன?", "ta", "terms", "arrivals", "அளவு"),
    _guide("Are these live prices or old ones?", "en", "data", "price-source", "Agmarknet",
           tags=("hard",)),
    _guide("এই দামগুলো কোথা থেকে পাওয়া", "bn", "data", "price-source", "অ্যাগমার্কনেট"),
    _guide("sabji mandi me sasti aur bazar me mehngi kyu", "hi", "terms", "retail-gap", "थोक",
           "wholesale", tags=("hard", "romanised")),
    _guide("why do I get so much less than what customers pay", "en", "terms", "retail-gap",
           "wholesale", tags=("hard",)),
]

SELLING_CASES: list[RagCase] = [
    _guide("How to register on e-NAM?", "en", "enam", "enam", "1800 270 0224"),
    _guide("ई नाम ऐप से फसल कैसे बेचें", "hi", "enam", "enam", "1800 270 0224"),
    _guide("ऑनलाइन मंडी में माल कैसे बेचते हैं", "hi", "enam", "enam", "1800 270 0224"),
    _guide("ই-ন্যাম কী?", "bn", "enam", "enam", "1800 270 0224"),
    _guide("இ-நாம் பதிவு செய்வது எப்படி", "ta", "enam", "enam", "1800 270 0224"),
    _guide("how much commission does the arhtiya charge", "en", "charges", "mandi-charges",
           "market fee"),
    _guide("mandi me kitna tax lagta hai", "hi", "charges", "mandi-charges", "मंडी शुल्क",
           "market fee", tags=("romanised",)),
    _guide("हमाली और तुलाई कौन देता है", "hi", "charges", "mandi-charges", "मज़दूरी"),
    _guide("बाजार समितीत किती कपात होते?", "mr", "charges", "mandi-charges", "बाजार फी"),
    _guide("மண்டியில் கமிஷன் எவ்வளவு பிடிப்பார்கள்?", "ta", "charges", "mandi-charges",
           "கமிஷன்"),
    _guide("How much does it cost to truck onions 200 km?", "en", "transport", "transport", "63",
           crop="Onion", tags=("hard",)),
    _guide("50 किमी दूर की मंडी में ले जाना फायदेमंद है क्या", "hi", "transport", "transport",
           "63"),
    _guide("वाहतूक खर्च किती येतो", "mr", "transport", "transport", "63"),
    _guide("I need cash now but prices are low, any option other than selling?", "en", "loan",
           "warehouse-receipt", "e-NWR", tags=("hard",)),
    _guide("गोदाम में रखे अनाज पर बैंक से लोन मिलता है क्या", "hi", "loan", "warehouse-receipt",
           "e-NWR"),
    _guide("Who can I call for help with farming questions?", "en", "helpline",
           "kisan-call-centre", "1800-180-1551"),
    _guide("शेतकरी हेल्पलाइन नंबर काय आहे", "mr", "helpline", "kisan-call-centre",
           "1800-180-1551"),
    _guide("Will a ban on onion exports lower prices?", "en", "policy", "export-policy",
           "export ban", crop="Onion", tags=("hard",)),
    _guide("गेहूं पर स्टॉक लिमिट लगने से भाव गिरेगा?", "hi", "policy", "export-policy",
           "स्टॉक सीमा", crop="Wheat"),
    _guide("what's the benefit of joining a farmer producer company", "en", "fpo", "fpo",
           "pools"),
    _guide("किसान समूह बनाकर बेचने से क्या फायदा", "hi", "fpo", "fpo", "इकट्ठा", tags=("hard",)),
    _guide("Does sorting my tomatoes by size help me earn more?", "en", "quality", "grading",
           "sorted", crop="Tomato"),
    _guide("गीला धान मंडी में बिकेगा क्या", "hi", "quality", "moisture", "17", crop=PADDY),
    _guide("Which fertiliser is best for wheat?", "en", "farming", "farming-advice",
           "1800-180-1551", crop="Wheat"),
    _guide("टमाटर में कौन सी दवा डालें", "hi", "farming", "farming-advice", "1800-180-1551",
           crop="Tomato"),
    _guide("कपाशीवर कोणती फवारणी करावी", "mr", "farming", "farming-advice", "1800-180-1551",
           crop="Cotton"),
    _guide("ধানে কোন সার দেব", "bn", "farming", "farming-advice", "1800-180-1551", crop=PADDY),
    _guide("நெல் பயிருக்கு என்ன உரம் போடலாம்", "ta", "farming", "farming-advice",
           "1800-180-1551", crop=PADDY),
    _guide("how to increase onion yield", "en", "farming", "farming-advice", "1800-180-1551",
           crop="Onion"),
]

# Market questions, several carrying a word that belongs to a knowledge topic.
MARKET_CASES: list[RagCase] = [
    RagCase("cold storage potato rate in Agra", "en", "market", crop="Potato",
            tags=("adversarial",)),
    RagCase("season ka pehla aam kya bhav hai", "hi", "market", crop="Mango",
            tags=("adversarial", "romanised")),
    RagCase("export quality grapes price in Nashik", "en", "market", crop="Grapes",
            tags=("adversarial",)),
    RagCase("barish ke baad tamatar ka bhav kya hai", "hi", "market", crop="Tomato",
            tags=("adversarial", "romanised")),
    RagCase("आज लासलगांव में प्याज किस भाव बिका", "hi", "market", crop="Onion"),
    RagCase("soyabean rate indore today", "en", "market", crop="Soyabean"),
    RagCase("गहू विकू की थांबू?", "mr", "market", crop="Wheat"),
    RagCase("আলু এখন বেচব না রেখে দেব?", "bn", "market", crop="Potato"),
    RagCase("தக்காளி விலை உயருமா?", "ta", "market", crop="Tomato"),
    RagCase("who buys maize in Davangere", "en", "market", crop="Maize"),
    RagCase("kapas ka bhav agle hafte kaisa rahega", "hi", "market", crop="Cotton",
            tags=("romanised",)),
    RagCase("लखनऊ में आलू का थोक भाव", "hi", "market", crop="Potato"),
    RagCase("wheat price per kg in Patna", "en", "market", crop="Wheat", tags=("adversarial",)),
    RagCase("tur dal ka rate gulbarga mandi", "hi", "market", crop=TUR, tags=("romanised",)),
    RagCase("is it a good time to sell soyabean", "en", "market", crop="Soyabean"),
    RagCase("प्याज की आवक बढ़ने से भाव गिरेगा क्या", "hi", "market", crop="Onion",
            tags=("adversarial",)),
]

CLARIFY_CASES: list[RagCase] = [
    RagCase("rate batao", "hi", "clarify", tags=("romanised",)),
    RagCase("kya bhav chal raha hai aaj kal", "hi", "clarify", tags=("romanised",)),
    RagCase("भाव कब बढ़ेगा", "hi", "clarify"),
    RagCase("দাম কত?", "bn", "clarify"),
    RagCase("விலை என்ன?", "ta", "clarify"),
    RagCase("bechna chahiye ya nahi", "hi", "clarify", tags=("romanised",)),
    RagCase("कोणाला विकू?", "mr", "clarify"),
]

OVERVIEW_CASES: list[RagCase] = [
    RagCase("इंदौर मंडी भाव", "hi", "overview", facts=(("गेहूं",), ("प्याज",))),
    RagCase("Nashik mandi rates today", "en", "overview", facts=(("Onion",), ("Tomato",))),
    RagCase("কলকাতার বাজার দর", "bn", "overview", facts=(("আলু",),)),
]

# Outside what the service knows: the right answer is no invented price.
DECLINE_CASES: list[RagCase] = [
    RagCase("good morning", "en", "decline"),
    RagCase("tum kaun ho", "hi", "decline", tags=("romanised",)),
    RagCase("PM Kisan ki agli kist kab aayegi", "hi", "decline", tags=("romanised",)),
    RagCase("kisan credit card kaise banwaye", "hi", "decline", tags=("romanised",)),
    # Expected a decline on the first run (2026-11-28); the service has answered
    # weather questions with the forecast since, so the label changed with it.
    RagCase("weather tomorrow in Pune", "en", "answer", "weather", "guide:weather-shocks",
            (("mm",), ("°C",)), tags=("adversarial", "relabelled")),
    RagCase("tractor loan emi", "en", "decline"),
    RagCase("what is the capital of Bihar", "en", "decline", tags=("adversarial",)),
    RagCase("मेरा नाम क्या है", "hi", "decline"),
    RagCase("ok thanks bye", "en", "decline"),
    RagCase("crop insurance claim kaise kare", "hi", "decline", tags=("romanised",)),
    RagCase("ধন্যবাদ", "bn", "decline"),
    RagCase("நன்றி", "ta", "decline"),
]

_NASHIK_ONION = {"crop": "Onion", "state": "Maharashtra", "district": "Nashik",
                 "intent": "price_query"}

FOLLOW_UP_CASES: list[RagCase] = [
    RagCase("और बेचूं क्या?", "hi", "market", crop="Onion", context=_NASHIK_ONION),
    _msp("what about msp", "en", "Wheat", "2585", "2610",
         context={"crop": "Wheat", "state": "Punjab", "district": "Ludhiana"}),
    _season("which month is it costliest", "en", "Tomato", "June", context={"crop": "Tomato"}),
    _guide("कोल्ड स्टोरेज में कितने दिन रख सकते हैं", "hi", "storage", "potato-storage",
           "कोल्ड स्टोरेज", crop="Potato",
           context={"crop": "Potato", "state": "Uttar Pradesh", "district": "Agra"}),
    RagCase("पुण्यात?", "mr", "market", crop="Onion", context=_NASHIK_ONION,
            facts=(("Pune", "Baramati"),)),
    RagCase("ok thanks", "en", "decline", context=_NASHIK_ONION),
    RagCase("और चना?", "hi", "market", crop=GRAM,
            context={"crop": "Soyabean", "state": "Madhya Pradesh", "district": "Indore",
                     "intent": "sell_advice"}),
    RagCase("buyers?", "en", "market", crop="Tomato",
            context={"crop": "Tomato", "state": "Karnataka", "district": "Kolar"}),
]

HOLDOUT_CASES: list[RagCase] = [
    *MSP_CASES, *MSP_GENERAL_CASES, *SEASON_CASES, *STORAGE_CASES, *TERMS_CASES,
    *SELLING_CASES, *MARKET_CASES, *CLARIFY_CASES, *OVERVIEW_CASES, *DECLINE_CASES,
    *FOLLOW_UP_CASES,
]
