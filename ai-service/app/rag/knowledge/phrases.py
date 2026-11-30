"""The words knowledge cards are written in, for each of the seven languages.

A seasonal pattern or a support price is stored as data — months, states,
rupee amounts — and only turned into a sentence here. That is the same rule
the price templates follow: numbers and proper nouns cross the language
boundary, prose does not, so a Tamil answer states exactly the fact the
English one does and nothing can be mistranslated into a different figure.
"""

from __future__ import annotations

LANGUAGES = ("en", "hi", "bho", "mai", "mr", "bn", "ta")

_HINDI_MONTHS = (
    "जनवरी", "फरवरी", "मार्च", "अप्रैल", "मई", "जून",
    "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर",
)

MONTHS: dict[str, tuple[str, ...]] = {
    "en": (
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ),
    "hi": _HINDI_MONTHS,
    "bho": _HINDI_MONTHS,
    "mai": _HINDI_MONTHS,
    "mr": (
        "जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून",
        "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर", "नोव्हेंबर", "डिसेंबर",
    ),
    "bn": (
        "জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন",
        "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর",
    ),
    "ta": (
        "ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்",
        "ஜூலை", "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்",
    ),
}

# How a span of months, and a list of spans, is written.
RANGE: dict[str, str] = {
    "en": "{start}–{end}",
    "hi": "{start} से {end}",
    "bho": "{start} से {end}",
    "mai": "{start} सँ {end}",
    "mr": "{start} ते {end}",
    "bn": "{start} থেকে {end}",
    "ta": "{start}–{end}",
}

AND: dict[str, str] = {
    "en": " and ", "hi": " और ", "bho": " आ ", "mai": " आ ",
    "mr": " आणि ", "bn": " এবং ", "ta": " மற்றும் ",
}

# What moves a crop's price besides the calendar. The calendar names these by
# code; each language supplies the phrase.
DRIVERS: dict[str, dict[str, str]] = {
    "msp": {
        "en": "government buying at MSP",
        "hi": "एमएसपी पर सरकारी खरीद",
        "bho": "एमएसपी पर सरकारी खरीद",
        "mai": "एमएसपी पर सरकारी खरीद",
        "mr": "हमीभावाने होणारी सरकारी खरेदी",
        "bn": "এমএসপিতে সরকারি ক্রয়",
        "ta": "குறைந்தபட்ச ஆதரவு விலையில் அரசு கொள்முதல்",
    },
    "stocks": {
        "en": "how much stock is held in stores and cold storage",
        "hi": "गोदाम और कोल्ड स्टोरेज में रखा स्टॉक",
        "bho": "गोदाम आ कोल्ड स्टोरेज में रखल स्टॉक",
        "mai": "गोदाम आ कोल्ड स्टोरेज मे राखल स्टॉक",
        "mr": "गोदामात आणि शीतगृहात ठेवलेला साठा",
        "bn": "গুদাম ও হিমঘরে মজুত মাল",
        "ta": "கிடங்குகளிலும் குளிர்பதனக் கிடங்குகளிலும் உள்ள இருப்பு",
    },
    "export": {
        "en": "export demand and export rules",
        "hi": "निर्यात की माँग और निर्यात के नियम",
        "bho": "निर्यात के माँग आ निर्यात के नियम",
        "mai": "निर्यातक माँग आ निर्यातक नियम",
        "mr": "निर्यातीची मागणी आणि निर्यातीचे नियम",
        "bn": "রপ্তানির চাহিদা ও রপ্তানির নিয়ম",
        "ta": "ஏற்றுமதித் தேவையும் ஏற்றுமதி விதிகளும்",
    },
    "import": {
        "en": "imports and import duty",
        "hi": "आयात और आयात शुल्क",
        "bho": "आयात आ आयात शुल्क",
        "mai": "आयात आ आयात शुल्क",
        "mr": "आयात आणि आयात शुल्क",
        "bn": "আমদানি ও আমদানি শুল্ক",
        "ta": "இறக்குமதியும் இறக்குமதி வரியும்",
    },
    "weather": {
        "en": "the weather in the growing areas",
        "hi": "उत्पादक इलाकों का मौसम",
        "bho": "उत्पादक इलाका के मौसम",
        "mai": "उत्पादक इलाकाक मौसम",
        "mr": "उत्पादक भागातील हवामान",
        "bn": "উৎপাদক এলাকার আবহাওয়া",
        "ta": "விளையும் பகுதிகளின் வானிலை",
    },
    "festival": {
        "en": "festival and wedding-season demand",
        "hi": "त्योहार और शादी के सीजन की माँग",
        "bho": "तेवहार आ बियाह के सीजन के माँग",
        "mai": "पाबनि आ बियाहक सीजनक माँग",
        "mr": "सण आणि लग्नसराईतील मागणी",
        "bn": "উৎসব ও বিয়ের মরসুমের চাহিদা",
        "ta": "பண்டிகை, திருமண காலத் தேவை",
    },
    "oil": {
        "en": "edible-oil prices",
        "hi": "खाने के तेल के भाव",
        "bho": "खाए वाला तेल के भाव",
        "mai": "खाए बला तेलक भाव",
        "mr": "खाद्यतेलाचे भाव",
        "bn": "ভোজ্য তেলের দাম",
        "ta": "சமையல் எண்ணெய் விலை",
    },
    "feed": {
        "en": "demand from poultry-feed, starch and ethanol makers",
        "hi": "पोल्ट्री दाना, स्टार्च और एथेनॉल उद्योग की माँग",
        "bho": "पोल्ट्री दाना, स्टार्च आ एथेनॉल उद्योग के माँग",
        "mai": "पोल्ट्री दाना, स्टार्च आ एथेनॉल उद्योगक माँग",
        "mr": "पोल्ट्री खाद्य, स्टार्च आणि इथेनॉल उद्योगाची मागणी",
        "bn": "পোলট্রি খাদ্য, স্টার্চ ও ইথানল শিল্পের চাহিদা",
        "ta": "கோழித் தீவனம், ஸ்டார்ச், எத்தனால் தொழில்களின் தேவை",
    },
    "world": {
        "en": "international prices",
        "hi": "अंतरराष्ट्रीय भाव",
        "bho": "अंतरराष्ट्रीय भाव",
        "mai": "अंतरराष्ट्रीय भाव",
        "mr": "आंतरराष्ट्रीय भाव",
        "bn": "আন্তর্জাতিক দাম",
        "ta": "சர்வதேச விலை",
    },
    "crop_size": {
        "en": "the size of the year's crop",
        "hi": "उस साल की पैदावार",
        "bho": "ओह साल के पैदावार",
        "mai": "ओहि सालक पैदावार",
        "mr": "त्या वर्षीचे उत्पादन",
        "bn": "সেই বছরের ফলন",
        "ta": "அந்த ஆண்டின் விளைச்சல்",
    },
    "quality": {
        "en": "quality, variety and grade",
        "hi": "क्वालिटी, किस्म और ग्रेड",
        "bho": "क्वालिटी, किसिम आ ग्रेड",
        "mai": "क्वालिटी, किस्म आ ग्रेड",
        "mr": "दर्जा, वाण आणि ग्रेड",
        "bn": "মান, জাত ও গ্রেড",
        "ta": "தரம், ரகம், கிரேடு",
    },
    "perishable": {
        "en": "how quickly it spoils",
        "hi": "उपज का जल्दी खराब होना",
        "bho": "उपज के जल्दी खराब होखल",
        "mai": "उपजक जल्दी खराब होएब",
        "mr": "माल लवकर खराब होणे",
        "bn": "ফসল তাড়াতাড়ি নষ্ট হয়ে যাওয়া",
        "ta": "விரைவில் கெட்டுப்போகும் தன்மை",
    },
    "industry": {
        "en": "demand from mills and processors",
        "hi": "मिलों और प्रोसेसिंग उद्योग की माँग",
        "bho": "मिल आ प्रोसेसिंग उद्योग के माँग",
        "mai": "मिल आ प्रोसेसिंग उद्योगक माँग",
        "mr": "गिरण्या आणि प्रक्रिया उद्योगाची मागणी",
        "bn": "মিল ও প্রক্রিয়াকরণ শিল্পের চাহিদা",
        "ta": "ஆலைகள் மற்றும் பதப்படுத்தும் தொழிலின் தேவை",
    },
    "policy": {
        "en": "government stock limits and open-market sales",
        "hi": "सरकार की स्टॉक सीमा और खुले बाज़ार में बिक्री",
        "bho": "सरकार के स्टॉक सीमा आ खुला बाजार में बिक्री",
        "mai": "सरकारक स्टॉक सीमा आ खुला बाजार मे बिक्री",
        "mr": "सरकारची साठा मर्यादा आणि खुल्या बाजारातील विक्री",
        "bn": "সরকারের মজুত সীমা ও খোলা বাজারে বিক্রি",
        "ta": "அரசின் இருப்பு வரம்பும் வெளிச்சந்தை விற்பனையும்",
    },
}

# --------------------------------------------------------------------------- #
# Seasonal cards
# --------------------------------------------------------------------------- #
SEASON: dict[str, dict[str, str]] = {
    "en": {
        "year_round": "{crop} arrives in the mandis through the year.",
        "season": "{crop} is in season during {months}.",
        "peak": "{crop} arrivals are heaviest during {months}, and prices are usually lowest then.",
        "high": "Prices are usually highest during {months}.",
        "administered": (
            "Sugarcane is crushed during {months}. Its price is fixed by the government, "
            "not by the mandi."
        ),
        "states": "Main producing states: {states}.",
        "drivers": "The price also moves with {drivers}.",
        "now_low": "It is {month} now — normally the low-price season.",
        "now_high": "It is {month} now — normally the high-price season.",
    },
    "hi": {
        "year_round": "{crop} की आवक मंडियों में साल भर रहती है।",
        "season": "{crop} का सीजन {months} के दौरान रहता है।",
        "peak": (
            "{crop} की सबसे ज़्यादा आवक {months} के दौरान होती है, और तब भाव आम तौर पर "
            "सबसे कम रहता है।"
        ),
        "high": "भाव आम तौर पर {months} के दौरान सबसे ऊँचा रहता है।",
        "administered": (
            "गन्ने की पेराई {months} के दौरान होती है। इसका भाव मंडी नहीं, सरकार तय करती है।"
        ),
        "states": "मुख्य उत्पादक राज्य: {states}।",
        "drivers": "भाव पर इनका भी असर पड़ता है: {drivers}।",
        "now_low": "अभी {month} है — आम तौर पर यह कम भाव का समय होता है।",
        "now_high": "अभी {month} है — आम तौर पर यह ऊँचे भाव का समय होता है।",
    },
    "bho": {
        "year_round": "{crop} के आवक मंडी में साल भर रहेला।",
        "season": "{crop} के सीजन {months} के दौरान रहेला।",
        "peak": (
            "{crop} के सबसे जादे आवक {months} के दौरान होला, आ तब भाव आमतौर पर सबसे कम रहेला।"
        ),
        "high": "भाव आमतौर पर {months} के दौरान सबसे ऊँच रहेला।",
        "administered": (
            "ऊख के पेराई {months} के दौरान होला। एकर भाव मंडी ना, सरकार तय करेले।"
        ),
        "states": "मुख्य उत्पादक राज्य: {states}।",
        "drivers": "भाव पर एहू सब के असर पड़ेला: {drivers}।",
        "now_low": "अभी {month} बा — आमतौर पर ई कम भाव के समय होला।",
        "now_high": "अभी {month} बा — आमतौर पर ई ऊँच भाव के समय होला।",
    },
    "mai": {
        "year_round": "{crop} के आवक मंडी मे साल भरि रहैत अछि।",
        "season": "{crop} के सीजन {months} के दौरान रहैत अछि।",
        "peak": (
            "{crop} के सबसँ बेसी आवक {months} के दौरान होइत अछि, आ तखन भाव आम तौर पर "
            "सबसँ कम रहैत अछि।"
        ),
        "high": "भाव आम तौर पर {months} के दौरान सबसँ ऊँच रहैत अछि।",
        "administered": (
            "ऊख के पेराई {months} के दौरान होइत अछि। एकर भाव मंडी नहि, सरकार तय करैत अछि।"
        ),
        "states": "मुख्य उत्पादक राज्य: {states}।",
        "drivers": "भाव पर एकरो सभक असर पड़ैत अछि: {drivers}।",
        "now_low": "एखन {month} अछि — आम तौर पर ई कम भावक समय होइत अछि।",
        "now_high": "एखन {month} अछि — आम तौर पर ई ऊँच भावक समय होइत अछि।",
    },
    # Marathi needs the oblique form of a noun before a case ending (कांदा ->
    # कांद्याची) and the crop table stores citation forms, so no Marathi
    # sentence puts an ending straight after the crop name: the card names the
    # crop once, as a heading ("lead"), and the sentences follow.
    "mr": {
        "lead": "{crop}: ",
        "year_round": "मंडईत वर्षभर आवक सुरू असते.",
        "season": "हंगाम {months} दरम्यान असतो.",
        "peak": (
            "सर्वाधिक आवक {months} दरम्यान असते आणि तेव्हा भाव साधारणपणे सर्वात कमी असतो."
        ),
        "high": "भाव साधारणपणे {months} दरम्यान सर्वात जास्त असतो.",
        "administered": (
            "उसाचे गाळप {months} दरम्यान होते. त्याचा भाव मंडईत ठरत नाही; तो सरकार ठरवते."
        ),
        "states": "मुख्य उत्पादक राज्ये: {states}.",
        "drivers": "भावावर यांचाही परिणाम होतो: {drivers}.",
        "now_low": "सध्या {month} आहे — साधारणपणे हा कमी भावाचा काळ असतो.",
        "now_high": "सध्या {month} आहे — साधारणपणे हा जास्त भावाचा काळ असतो.",
    },
    "bn": {
        "year_round": "{crop} সারা বছরই বাজারে আসে।",
        "season": "{crop} এর মরসুম এই সময়ে: {months}।",
        "peak": (
            "{crop} বাজারে সবচেয়ে বেশি আসে এই সময়ে: {months}। তখন দাম সাধারণত সবচেয়ে "
            "কম থাকে।"
        ),
        "high": "দাম সাধারণত সবচেয়ে বেশি থাকে এই সময়ে: {months}।",
        "administered": (
            "আখ মাড়াই হয় এই সময়ে: {months}। এর দাম মান্ডি নয়, সরকার ঠিক করে।"
        ),
        "states": "প্রধান উৎপাদক রাজ্য: {states}।",
        "drivers": "দামের ওপর এগুলোরও প্রভাব পড়ে: {drivers}।",
        "now_low": "এখন {month} মাস — সাধারণত এটা কম দামের সময়।",
        "now_high": "এখন {month} মাস — সাধারণত এটা বেশি দামের সময়।",
    },
    "ta": {
        "year_round": "{crop} ஆண்டு முழுவதும் சந்தைக்கு வருகிறது.",
        "season": "{crop} பருவம்: {months}.",
        "peak": (
            "{crop} வரத்து {months} காலத்தில் அதிகமாக இருக்கும்; அப்போது விலை பொதுவாகக் "
            "குறைவாக இருக்கும்."
        ),
        "high": "விலை பொதுவாக {months} காலத்தில் அதிகமாக இருக்கும்.",
        "administered": (
            "கரும்பு அரவை {months} காலத்தில் நடக்கும். இதன் விலையை மண்டி அல்ல, அரசு "
            "நிர்ணயிக்கிறது."
        ),
        "states": "முக்கிய உற்பத்தி மாநிலங்கள்: {states}.",
        "drivers": "விலையை இவையும் பாதிக்கும்: {drivers}.",
        "now_low": "இப்போது {month} மாதம் — பொதுவாக இது விலை குறைவாக இருக்கும் காலம்.",
        "now_high": "இப்போது {month} மாதம் — பொதுவாக இது விலை அதிகமாக இருக்கும் காலம்.",
    },
}

# --------------------------------------------------------------------------- #
# Support-price cards
# --------------------------------------------------------------------------- #
MSP: dict[str, dict[str, str]] = {
    "en": {
        "msp": (
            "The Minimum Support Price (MSP) of {crop} for the {season} {kind} marketing "
            "season is Rs {value} per quintal."
        ),
        "msp_plain": (
            "The Minimum Support Price (MSP) of {crop} for the {season} season is "
            "Rs {value} per quintal."
        ),
        "msp_next": "For the {season} season it has been set at Rs {value}.",
        "msp_grade": "{grade}: Rs {value}.",
        "frp": (
            "Sugarcane has no MSP; sugar mills must pay the Fair and Remunerative Price (FRP), "
            "which is Rs {value} per quintal for the {season} sugar season. Some states "
            "announce a higher State Advised Price."
        ),
        "msp_based_on": "For {asked}, the support price is the one fixed for {crop}.",
        "no_msp": (
            "There is no Minimum Support Price for {crop}. The central government "
            "announces MSP for 22 crops — cereals, pulses, oilseeds, cotton, jute and "
            "copra — and a Fair and Remunerative Price for sugarcane."
        ),
        "msp_stale": (
            "This is the latest rate we have on record; check whether a newer one has "
            "been announced."
        ),
    },
    "hi": {
        "msp": (
            "{season} के {kind} विपणन सीजन के लिए {crop} का न्यूनतम समर्थन मूल्य (MSP) "
            "{value} रुपये प्रति क्विंटल है।"
        ),
        "msp_plain": (
            "{season} सीजन के लिए {crop} का न्यूनतम समर्थन मूल्य (MSP) {value} रुपये प्रति "
            "क्विंटल है।"
        ),
        "msp_next": "{season} सीजन के लिए यह {value} रुपये तय किया गया है।",
        "msp_grade": "{grade}: {value} रुपये।",
        "frp": (
            "गन्ने का MSP नहीं होता; चीनी मिलों को उचित एवं लाभकारी मूल्य (FRP) देना होता "
            "है, जो {season} चीनी सीजन के लिए {value} रुपये प्रति क्विंटल है। कुछ राज्य इससे "
            "ऊँचा राज्य परामर्शित मूल्य (SAP) घोषित करते हैं।"
        ),
        "msp_based_on": "{asked} के लिए वही समर्थन मूल्य लागू है जो {crop} का तय है।",
        "no_msp": (
            "{crop} का कोई न्यूनतम समर्थन मूल्य (MSP) नहीं है। केंद्र सरकार 22 फसलों — अनाज, "
            "दालें, तिलहन, कपास, जूट और खोपरा — का MSP और गन्ने का FRP घोषित करती है।"
        ),
        "msp_stale": (
            "यह हमारे रिकॉर्ड का सबसे नया रेट है; देख लें कि कहीं नया रेट घोषित तो नहीं हुआ।"
        ),
    },
    "bho": {
        "msp": (
            "{season} के {kind} विपणन सीजन खातिर {crop} के न्यूनतम समर्थन मूल्य (MSP) "
            "{value} रुपिया प्रति क्विंटल बा।"
        ),
        "msp_plain": (
            "{season} सीजन खातिर {crop} के न्यूनतम समर्थन मूल्य (MSP) {value} रुपिया प्रति "
            "क्विंटल बा।"
        ),
        "msp_next": "{season} सीजन खातिर ई {value} रुपिया तय भइल बा।",
        "msp_grade": "{grade}: {value} रुपिया।",
        "frp": (
            "ऊख के MSP ना होला; चीनी मिल के उचित आ लाभकारी मूल्य (FRP) देवे के पड़ेला, "
            "जवन {season} चीनी सीजन खातिर {value} रुपिया प्रति क्विंटल बा। कुछ राज्य एकरा से "
            "ऊँच राज्य परामर्शित मूल्य (SAP) घोषित करेला।"
        ),
        "msp_based_on": "{asked} खातिर उहे समर्थन मूल्य लागू बा जवन {crop} के तय बा।",
        "no_msp": (
            "{crop} के कवनो न्यूनतम समर्थन मूल्य (MSP) नइखे। केंद्र सरकार 22 फसल — अनाज, "
            "दाल, तिलहन, कपास, जूट आ खोपरा — के MSP आ ऊख के FRP घोषित करेले।"
        ),
        "msp_stale": (
            "ई हमनी के रिकॉर्ड के सबसे नया रेट बा; देख लीं कि कहीं नया रेट घोषित त नइखे भइल।"
        ),
    },
    "mai": {
        "msp": (
            "{season} के {kind} विपणन सीजन लेल {crop} के न्यूनतम समर्थन मूल्य (MSP) "
            "{value} टाका प्रति क्विंटल अछि।"
        ),
        "msp_plain": (
            "{season} सीजन लेल {crop} के न्यूनतम समर्थन मूल्य (MSP) {value} टाका प्रति "
            "क्विंटल अछि।"
        ),
        "msp_next": "{season} सीजन लेल ई {value} टाका तय भेल अछि।",
        "msp_grade": "{grade}: {value} टाका।",
        "frp": (
            "ऊख के MSP नहि होइत अछि; चीनी मिल केँ उचित आ लाभकारी मूल्य (FRP) देबऽ पड़ैत "
            "अछि, जे {season} चीनी सीजन लेल {value} टाका प्रति क्विंटल अछि। किछु राज्य एहि सँ "
            "ऊँच राज्य परामर्शित मूल्य (SAP) घोषित करैत अछि।"
        ),
        "msp_based_on": "{asked} लेल वैह समर्थन मूल्य लागू अछि जे {crop} के तय अछि।",
        "no_msp": (
            "{crop} के कोनो न्यूनतम समर्थन मूल्य (MSP) नहि अछि। केंद्र सरकार 22 फसल — अनाज, "
            "दालि, तिलहन, कपास, जूट आ खोपरा — के MSP आ ऊख के FRP घोषित करैत अछि।"
        ),
        "msp_stale": (
            "ई हमर रिकॉर्डक सभ सँ नव रेट अछि; देखि लिअ जे कतहु नव रेट घोषित त नहि भेल।"
        ),
    },
    "mr": {
        "msp": (
            "{crop}: {season} च्या {kind} विपणन हंगामासाठी किमान आधारभूत भाव (हमीभाव, MSP) "
            "प्रति क्विंटल {value} रुपये आहे."
        ),
        "msp_plain": (
            "{crop}: {season} हंगामासाठी किमान आधारभूत भाव (हमीभाव, MSP) प्रति क्विंटल "
            "{value} रुपये आहे."
        ),
        "msp_next": "{season} हंगामासाठी तो {value} रुपये ठरवला आहे.",
        "msp_grade": "{grade}: {value} रुपये.",
        "frp": (
            "उसाला हमीभाव (MSP) नसतो; साखर कारखान्यांना रास्त आणि किफायतशीर दर (FRP) "
            "द्यावा लागतो, जो {season} गळीत हंगामासाठी प्रति क्विंटल {value} रुपये आहे. काही "
            "राज्ये यापेक्षा जास्त राज्य सल्ला दर (SAP) जाहीर करतात."
        ),
        "msp_based_on": "{asked}: यासाठी {crop} या पिकाचा हमीभावच लागू होतो.",
        "no_msp": (
            "{crop}: या पिकाला किमान आधारभूत भाव (हमीभाव, MSP) नाही. केंद्र सरकार 22 पिकांचा — "
            "तृणधान्ये, कडधान्ये, तेलबिया, कापूस, ताग आणि खोबरे — हमीभाव आणि उसाचा FRP "
            "जाहीर करते."
        ),
        "msp_stale": (
            "हा आमच्या नोंदीतील सर्वात नवीन दर आहे; नवीन दर जाहीर झाला आहे का ते तपासा."
        ),
    },
    "bn": {
        "msp": (
            "{season} {kind} বিপণন মরসুমের জন্য {crop} এর ন্যূনতম সহায়ক মূল্য (MSP) প্রতি "
            "কুইন্টাল {value} টাকা।"
        ),
        "msp_plain": (
            "{season} মরসুমের জন্য {crop} এর ন্যূনতম সহায়ক মূল্য (MSP) প্রতি কুইন্টাল "
            "{value} টাকা।"
        ),
        "msp_next": "{season} মরসুমের জন্য এটি {value} টাকা ঠিক করা হয়েছে।",
        "msp_grade": "{grade}: {value} টাকা।",
        "frp": (
            "আখের MSP নেই; চিনিকলগুলিকে ন্যায্য ও লাভজনক মূল্য (FRP) দিতে হয়, যা "
            "{season} চিনি মরসুমের জন্য প্রতি কুইন্টাল {value} টাকা। কিছু রাজ্য এর চেয়ে বেশি "
            "রাজ্য পরামর্শ মূল্য (SAP) ঘোষণা করে।"
        ),
        "msp_based_on": "{asked} এর জন্য {crop} এর নির্ধারিত সহায়ক মূল্যই প্রযোজ্য।",
        "no_msp": (
            "{crop} এর কোনো ন্যূনতম সহায়ক মূল্য (MSP) নেই। কেন্দ্রীয় সরকার 22টি ফসলের — "
            "দানাশস্য, ডাল, তৈলবীজ, তুলা, পাট ও কোপরা — MSP এবং আখের FRP ঘোষণা করে।"
        ),
        "msp_stale": (
            "এটি আমাদের নথির সবচেয়ে নতুন দর; নতুন দর ঘোষণা হয়েছে কি না দেখে নিন।"
        ),
    },
    "ta": {
        "msp": (
            "{season} {kind} சந்தைப் பருவத்திற்கான {crop} குறைந்தபட்ச ஆதரவு விலை (MSP) "
            "குவிண்டாலுக்கு {value} ரூபாய்."
        ),
        "msp_plain": (
            "{season} பருவத்திற்கான {crop} குறைந்தபட்ச ஆதரவு விலை (MSP) குவிண்டாலுக்கு "
            "{value} ரூபாய்."
        ),
        "msp_next": "{season} பருவத்திற்கு இது {value} ரூபாய் என நிர்ணயிக்கப்பட்டுள்ளது.",
        "msp_grade": "{grade}: {value} ரூபாய்.",
        "frp": (
            "கரும்புக்கு MSP இல்லை; சர்க்கரை ஆலைகள் நியாயமான மற்றும் ஆதாய விலையை (FRP) "
            "வழங்க வேண்டும். {season} சர்க்கரைப் பருவத்திற்கு அது குவிண்டாலுக்கு {value} "
            "ரூபாய். சில மாநிலங்கள் இதைவிட அதிகமான மாநில பரிந்துரை விலையை (SAP) அறிவிக்கின்றன."
        ),
        "msp_based_on": "{asked}: இதற்கு {crop} பயிரின் ஆதரவு விலையே பொருந்தும்.",
        "no_msp": (
            "{crop} பயிருக்கு குறைந்தபட்ச ஆதரவு விலை (MSP) இல்லை. மத்திய அரசு 22 பயிர்களுக்கு — "
            "தானியங்கள், பருப்பு வகைகள், எண்ணெய் வித்துக்கள், பருத்தி, சணல், கொப்பரை — "
            "MSP-யும், கரும்புக்கு FRP-யும் அறிவிக்கிறது."
        ),
        "msp_stale": (
            "இது எங்கள் பதிவில் உள்ள சமீபத்திய விலை; புதிய விலை அறிவிக்கப்பட்டுள்ளதா என்று "
            "பார்த்துக்கொள்ளுங்கள்."
        ),
    },
}

# The marketing season a support price belongs to.
SEASON_KIND: dict[str, dict[str, str]] = {
    "kharif": {
        "en": "kharif", "hi": "खरीफ", "bho": "खरीफ", "mai": "खरीफ",
        "mr": "खरीप", "bn": "খরিফ", "ta": "காரிஃப்",
    },
    "rabi": {
        "en": "rabi", "hi": "रबी", "bho": "रबी", "mai": "रबी",
        "mr": "रब्बी", "bn": "রবি", "ta": "ரபி",
    },
}

# The second grade a support price is announced for, where there is one.
GRADES: dict[str, dict[str, str]] = {
    "grade_a": {
        "en": "Grade A", "hi": "ग्रेड ए", "bho": "ग्रेड ए", "mai": "ग्रेड ए",
        "mr": "ग्रेड ए", "bn": "গ্রেড এ", "ta": "ஏ கிரேடு",
    },
    "maldandi": {
        "en": "Maldandi", "hi": "मालदांडी", "bho": "मालदांडी", "mai": "मालदांडी",
        "mr": "मालदांडी", "bn": "মালদান্ডি", "ta": "மால்தண்டி",
    },
    "long_staple": {
        "en": "Long staple", "hi": "लंबा रेशा", "bho": "लमहर रेशा", "mai": "नमहर रेशा",
        "mr": "लांब धागा", "bn": "লম্বা আঁশ", "ta": "நீண்ட இழை",
    },
    "ball_copra": {
        "en": "Ball copra", "hi": "गोला खोपरा", "bho": "गोला खोपरा", "mai": "गोला खोपरा",
        "mr": "गोटा खोबरे", "bn": "বল কোপরা", "ta": "பந்து கொப்பரை",
    },
}

# What each kind of card is called where its source is listed.
TITLES: dict[str, dict[str, str]] = {
    "msp": {
        "en": "Minimum Support Price", "hi": "न्यूनतम समर्थन मूल्य", "bho": "न्यूनतम समर्थन मूल्य",
        "mai": "न्यूनतम समर्थन मूल्य", "mr": "हमीभाव (MSP)", "bn": "ন্যূনতম সহায়ক মূল্য",
        "ta": "குறைந்தபட்ச ஆதரவு விலை",
    },
    "season": {
        "en": "Seasonal pattern", "hi": "मौसमी रुझान", "bho": "मौसमी रुझान",
        "mai": "मौसमी रुझान", "mr": "हंगामी कल", "bn": "মরসুমি ধারা",
        "ta": "பருவகாலப் போக்கு",
    },
    "guide": {
        "en": "Market guide", "hi": "मंडी मार्गदर्शिका", "bho": "मंडी मार्गदर्शिका",
        "mai": "मंडी मार्गदर्शिका", "mr": "बाजार मार्गदर्शक", "bn": "বাজার নির্দেশিকা",
        "ta": "சந்தை வழிகாட்டி",
    },
    "price": {
        "en": "Mandi prices", "hi": "मंडी भाव", "bho": "मंडी भाव", "mai": "मंडी भाव",
        "mr": "मंडई भाव", "bn": "মান্ডির দাম", "ta": "மண்டி விலை",
    },
    "weather": {
        "en": "Weather forecast", "hi": "मौसम का पूर्वानुमान", "bho": "मौसम के पूर्वानुमान",
        "mai": "मौसमक पूर्वानुमान", "mr": "हवामान अंदाज", "bn": "আবহাওয়ার পূর্বাভাস",
        "ta": "வானிலை முன்னறிவிப்பு",
    },
}


def month_name(language: str, month: int) -> str:
    return MONTHS.get(language, MONTHS["hi"])[(month - 1) % 12]


def month_span(language: str, window: tuple[int, int]) -> str:
    """A window of months as it is written: "March–May", or "मई" for one month."""
    start, end = window
    if start == end:
        return month_name(language, start)
    return RANGE.get(language, RANGE["hi"]).format(
        start=month_name(language, start), end=month_name(language, end)
    )


def month_spans(language: str, windows: tuple[tuple[int, int], ...]) -> str:
    return AND.get(language, AND["hi"]).join(month_span(language, w) for w in windows)


def driver_list(language: str, codes: tuple[str, ...]) -> str:
    # Semicolons, because several phrases contain "and" themselves.
    return "; ".join(DRIVERS[code].get(language) or DRIVERS[code]["hi"] for code in codes)
