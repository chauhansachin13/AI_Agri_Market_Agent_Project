"""RAG holdout v2: the unseen set for the December 2026 accuracy pass.

Written on 2026-12-01 before that pass changed any routing or retrieval code,
and before its author read the cue words, card keywords or the routing
tests: only the cards' facts (MSP figures, season months, helpline numbers)
were looked up, because a fact cannot be checked without them. It is unlike
`rag_holdout.py` on purpose — other crops, other cards (procurement, loans,
FPOs, mandi charges, retail prices), more Bhojpuri and Maithili, follow-ups
that change the place rather than the crop, and market questions that carry
a knowledge word ("MSP se upar", "storage wala aloo", "grade A onion").

Numbers are checked as written: every card states them in Latin digits in
all five answer languages. Month names are checked in the answer's own
language; a Latin-script Hindi question accepts the Hindi or English name.

Its first run measured the system before the pass, its second after it. Any
fix made against it afterwards turns it into development data.

First run, 2026-12-01, before the pass (totals only were read): answers
77/85 = 90.6%; answered in the language asked 79/85; answer mode right
70/85; topic right 69/85; answered from the right card 48/59; market
questions hijacked by a card 2/12.

Second run, after the pass, before anything was fixed against it: answers
77/85 = 90.6% (unchanged); answer mode 72/85; topic 70/85; right card
49/59; hijacked 2/12. It was fixed against after the second run, so it is
development data now.
"""

from __future__ import annotations

from eval.rag_cases import (
    GRAM, MASUR, NO_MSP, PADDY, TUR, URAD, RagCase, _guide, _msp, _season,
)

MSP_CASES: list[RagCase] = [
    _msp("jowar ka sarkari rate kitna hai", "hi", "Jowar(Sorghum)", "4023", "4073",
         tags=("romanised",)),
    _msp("रागी का समर्थन मूल्य", "hi", "Ragi (Finger Millet)", "5205"),
    _msp("What MSP will I get for urad this year?", "en", URAD, "8200"),
    _msp("सूरजमुखीचा हमीभाव किती आहे", "mr", "Sunflower", "8343"),
    _msp("সয়াবিনের সরকারি দাম কত", "bn", "Soyabean", "5708", tags=("hard",)),
    _msp("எள் ஆதரவு விலை", "ta", "Sesamum(Sesame,Gingelly,Til)", "10346"),
    _msp("barley msp", "en", "Barley (Jau)", "2150", "2286", tags=("terse",)),
    _msp("मसूर के सरकारी खरीद भाव केतना बा", "bho", MASUR, "7000", "7390"),
    _msp("नारियल गरी (कोपरा) का MSP", "hi", "Copra", "12027", "12500"),
    _msp("kapas ki msp kitni hai is saal", "hi", "Cotton", "8267", "8667",
         tags=("romanised",)),
    _msp("What is the support price for mustard in the coming rabi season?", "en",
         "Mustard", "6200", "6613"),
    _msp("மக்காச்சோளம் குறைந்தபட்ச ஆதரவு விலை என்ன?", "ta", "Maize", "2410"),
    _msp("गहूमक न्यूनतम समर्थन मूल्य कतेक अछि", "mai", "Wheat", "2585", "2610"),
    _msp("भुईमुगाला हमीभाव किती मिळतो?", "mr", "Groundnut", "7517"),
    RagCase("Is there any MSP for onion?", "en", "answer", "msp", "guide:msp-explained",
            ((NO_MSP["en"],),), crop="Onion"),
    RagCase("केले का सरकारी समर्थन मूल्य है क्या", "hi", "answer", "msp",
            "guide:msp-explained", ((NO_MSP["hi"],),), crop="Banana"),
    _guide("MSP kaun tay karta hai aur kab", "hi", "msp", "msp-explained", "22",
           tags=("romanised",)),
    _guide("sarkari kendra par gehu kaise beche", "hi", "procurement", "msp-procurement",
           tags=("romanised",)),
    _guide("Which documents do I need to sell paddy at the government purchase centre?",
           "en", "procurement", "msp-procurement", crop=PADDY),
]

SEASON_CASES: list[RagCase] = [
    _season("When does potato become cheapest?", "en", "Potato", "February", "March"),
    _season("प्याज सबसे महंगा कब होता है", "hi", "Onion", "सितंबर", "अक्टूबर", "नवंबर"),
    _season("tamatar kis mahine me sasta hota hai", "hi", "Tomato", "दिसंबर", "जनवरी",
            "फरवरी", "December", "January", "February", tags=("romanised",)),
    _season("तुरीचे भाव कोणत्या महिन्यात कमी असतात?", "mr", TUR, "जानेवारी", "फेब्रुवारी",
            "मार्च"),
    _season("ছোলা কোন মাসে বাজারে আসে", "bn", GRAM, "ফেব্রুয়ারি", "মার্চ", "এপ্রিল"),
    _season("பருத்தி வரத்து எப்போது அதிகம்?", "ta", "Cotton", "நவம்பர்", "டிசம்பர்",
            "ஜனவரி"),
    _season("When do garlic arrivals peak?", "en", "Garlic", "March", "April", "May"),
    _season("हल्दी कब सस्ती रहती है", "hi", "Turmeric", "फरवरी", "मार्च", "अप्रैल"),
    _season("kinnow season kab hota hai", "hi", "Kinnow", "दिसंबर", "जनवरी", "फरवरी",
            "December", "January", "February", tags=("romanised",)),
    _season("Which months is lemon the costliest?", "en", "Lemon", "March", "April", "May",
            "June"),
    _season("गोभी कवना महीना में सस्ता होला", "bho", "Cauliflower", "नवंबर", "दिसंबर",
            "जनवरी", "फरवरी"),
    _season("লিচু কখন ওঠে", "bn", "Litchi", "মে", "জুন"),
    _season("भिंडीला कधी जास्त भाव असतो?", "mr", "Bhindi(Ladies Finger)", "डिसेंबर",
            "जानेवारी", "फेब्रुवारी"),
    _season("सेब के भाव कब सबसे कम होते हैं", "hi", "Apple", "अगस्त", "सितंबर", "अक्टूबर"),
    _season("Best months to buy gur cheap?", "en", "Gur(Jaggery)", "November", "December",
            "January", "February", "March"),
]

GUIDE_CASES: list[RagCase] = [
    _guide("Is it worth paying for a cold store for my potatoes?", "en", "storage",
           "potato-storage", crop="Potato"),
    _guide("प्याज रखने से पहले कितने दिन सुखाना चाहिए", "hi", "storage", "onion-storage",
           "15", crop="Onion"),
    _guide("গম কিভাবে মজুত করলে পোকা লাগবে না", "bn", "storage", "grain-storage",
           crop="Wheat"),
    _guide("टोमॅटो लांबच्या बाजारात पाठवताना काय काळजी घ्यावी", "mr", "storage",
           "perishables", crop="Tomato"),
    _guide("நெல் ஈரப்பதம் எவ்வளவு இருக்க வேண்டும்?", "ta", "quality", "moisture", "17",
           crop=PADDY),
    _guide("dhan me kitni nami chalti hai sarkari kendra par", "hi", "quality", "moisture",
           "17", crop=PADDY, tags=("romanised",)),
    _guide("माल की छंटाई करके बेचने से फायदा होता है क्या", "hi", "quality", "grading"),
    _guide("Can I get a loan on my stored wheat instead of selling at a low price?", "en",
           "loan", "warehouse-receipt", crop="Wheat"),
    _guide("गोदाम रसीद पर कर्ज कैसे मिलता है", "hi", "loan", "warehouse-receipt"),
    _guide("kisan helpline number", "en", "helpline", "kisan-call-centre", "1800-180-1551",
           tags=("terse",)),
    _guide("गेहूं में दीमक लग गई है क्या दवा डालूं", "hi", "farming", "farming-advice",
           "1800-180-1551", crop="Wheat"),
    _guide("सोयाबीनला कोणते खत टाकू?", "mr", "farming", "farming-advice", "1800-180-1551",
           crop="Soyabean"),
    _guide("What is an FPO and how does it help me sell?", "en", "fpo", "fpo"),
    _guide("मंडी में आढ़त और तुलाई का कितना कटता है", "hi", "charges", "mandi-charges"),
    _guide("दूर की मंडी में ले जाना फायदेमंद है क्या, भाड़ा कितना लगेगा", "hi", "transport",
           "transport", "63"),
    _guide("eNAM pe registration kaise kare", "hi", "enam", "enam", "1800 270 0224",
           tags=("romanised",)),
    _guide("एक क्विंटल मे कतेक किलो होइत अछि", "mai", "units", "quintal", "100"),
    _guide("மாடல் விலை என்றால் என்ன?", "ta", "terms", "modal-price"),
    _guide("निर्यात पर रोक लगने से प्याज का भाव क्यों गिरता है", "hi", "policy",
           "export-policy", crop="Onion", tags=("hard",)),
    _guide("Why do mandi prices differ from the retail price in my town?", "en", "terms",
           "retail-gap"),
    _guide("आपके भाव किस सरकारी वेबसाइट से आते हैं", "hi", "data", "price-source"),
    _guide("आवक बढ़ने का मतलब क्या है", "hi", "terms", "arrivals"),
]

# Market questions; several carry a word that belongs to a knowledge card.
MARKET_CASES: list[RagCase] = [
    RagCase("MSP se upar kis mandi me gehu bik raha hai", "hi", "market", crop="Wheat",
            tags=("adversarial", "romanised")),
    RagCase("storage wala aloo kis rate bik raha hai kanpur me", "hi", "market",
            crop="Potato", tags=("adversarial", "romanised")),
    RagCase("Grade A onion rate in Pune today", "en", "market", crop="Onion",
            tags=("adversarial",)),
    RagCase("কোল্ড স্টোরেজের আলুর আজকের দাম", "bn", "market", crop="Potato",
            tags=("adversarial",)),
    RagCase("नवीन सोयाबीनचा आजचा भाव", "mr", "market", crop="Soyabean"),
    RagCase("தக்காளி இன்று என்ன விலை?", "ta", "market", crop="Tomato"),
    RagCase("धान के भाव आज का बा", "bho", "market", crop=PADDY),
    RagCase("should I sell mustard now or store it", "en", "market", crop="Mustard",
            tags=("adversarial",)),
    RagCase("transport kharcha nikal ke kaunsi mandi me pyaz bechna sahi rahega", "hi",
            "market", crop="Onion", tags=("adversarial", "hard", "romanised")),
    RagCase("मक्का खरीदने वाले व्यापारी पूर्णिया", "hi", "market", crop="Maize"),
]

CLARIFY_CASES: list[RagCase] = [
    RagCase("aaj ka rate kya hai", "hi", "clarify", tags=("romanised",)),
    RagCase("What's the price today?", "en", "clarify"),
    RagCase("दर किती आहे?", "mr", "clarify"),
    RagCase("এখন বেচব?", "bn", "clarify"),
    RagCase("भाव बढ़ी का", "bho", "clarify"),
]

OVERVIEW_CASES: list[RagCase] = [
    RagCase("Lasalgaon mandi rates", "en", "overview", facts=(("Onion",),),
            tags=("market-town",)),
    RagCase("गया मंडी में आज क्या क्या भाव है", "hi", "overview",
            facts=(("आलू", "प्याज", "टमाटर", "गेहूं"),)),
]

DECLINE_CASES: list[RagCase] = [
    RagCase("namaste", "hi", "decline", tags=("romanised",)),
    RagCase("PM Kisan ka paisa kab aayega", "hi", "decline", tags=("romanised",)),
    RagCase("How do I apply for a solar pump subsidy?", "en", "decline"),
    RagCase("আজকের খবর কি", "bn", "decline"),
    RagCase("who won the cricket match", "en", "decline"),
    RagCase("bank loan kaise milega tractor ke liye", "hi", "decline", tags=("romanised",)),
]

FOLLOW_UP_CASES: list[RagCase] = [
    RagCase("और इंदौर में?", "hi", "market", crop="Soyabean",
            context={"crop": "Soyabean", "state": "Madhya Pradesh", "district": "Ujjain",
                     "intent": "price_query"},
            facts=(("Indore", "इंदौर"),)),
    _msp("msp kitna hai iska", "hi", "Mustard", "6200", "6613",
         context={"crop": "Mustard", "state": "Rajasthan", "district": "Bharatpur"},
         tags=("romanised",)),
    _season("कब सस्ता होगा?", "hi", "Potato", "फरवरी", "मार्च",
            context={"crop": "Potato", "state": "Uttar Pradesh", "district": "Agra"},
            tags=("hard",)),
    RagCase("and tomato?", "en", "market", crop="Tomato",
            context={"crop": "Onion", "state": "Karnataka", "district": "Kolar",
                     "intent": "price_query"}),
    RagCase("धन्यवाद", "mr", "decline",
            context={"crop": "Onion", "state": "Maharashtra", "district": "Nashik"}),
    _guide("इसे कैसे स्टोर करूं?", "hi", "storage", "onion-storage", crop="Onion",
           context={"crop": "Onion", "state": "Maharashtra", "district": "Nashik"}),
]

HOLDOUT_V2_CASES: list[RagCase] = [
    *MSP_CASES, *SEASON_CASES, *GUIDE_CASES, *MARKET_CASES, *CLARIFY_CASES,
    *OVERVIEW_CASES, *DECLINE_CASES, *FOLLOW_UP_CASES,
]
