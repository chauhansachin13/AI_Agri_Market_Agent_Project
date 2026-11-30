"""Market guides: the questions a price cannot answer.

How to store onions, what the modal price is, how to register on eNAM, what
the mandi deducts from a sale. Each guide is a short passage written once in
English, Hindi, Marathi, Bengali and Tamil; Bhojpuri and Maithili readers get
the Hindi text (`FALLBACK`), which is the language their own government
material is published in and a safer choice than an unreviewed translation.

Three rules keep these from becoming a liability:

* a guide states practice that the named source recommends, and names it;
* a rupee figure appears only where it is listed in ``figures``, so the
  fact-checker can trace it — everything else is described without amounts;
* ``authority`` says how far to trust it: "official" for facts a government
  body publishes as such (a helpline number, a registration rule),
  "reference" for standard practice summarised here, "estimate" for this
  service's own approximation.
"""

from __future__ import annotations

from dataclasses import dataclass

from ...personalize.transport import FIXED_HANDLING_PER_QUINTAL, RATE_PER_QUINTAL_KM

GUIDE_LANGUAGES = ("en", "hi", "mr", "bn", "ta")
FALLBACK = {"bho": "hi", "mai": "hi"}


@dataclass(frozen=True)
class Guide:
    slug: str
    topic: str
    text: dict[str, str]
    source: str
    url: str | None = None
    authority: str = "reference"
    crops: tuple[str, ...] = ()      # commodities it is specifically about
    groups: tuple[str, ...] = ()     # crop groups it applies to
    keywords: str = ""               # further words a farmer may use for it
    figures: tuple[float, ...] = ()  # rupee amounts the text states

    def in_language(self, language: str) -> str:
        code = FALLBACK.get(language, language)
        return self.text.get(code) or self.text["en"]

    def covers(self, commodity: str | None, group: str | None) -> bool:
        """True for a general guide, or one written for this crop or its group."""
        if not self.crops and not self.groups:
            return True
        return commodity in self.crops or (group is not None and group in self.groups)


# The transport guide quotes the same constants the net-realisation model
# uses, so the explanation can never disagree with the calculation.
_FIXED = round(FIXED_HANDLING_PER_QUINTAL)
_PAISE = round(RATE_PER_QUINTAL_KM * 100)
_PER_100_KM = round(RATE_PER_QUINTAL_KM * 100 + FIXED_HANDLING_PER_QUINTAL)


def _transport(text: str) -> str:
    return text.format(per100=_PER_100_KM, fixed=_FIXED, paise=_PAISE)


GUIDES: tuple[Guide, ...] = (
    # ------------------------------------------------------------------- terms
    Guide(
        "modal-price", "terms",
        {
            "en": (
                "The modal price is the rate at which most of the produce was sold in a "
                "mandi that day, so it is the best guide to what you will get. The maximum "
                "price is usually paid for a small lot of the best quality, and the minimum "
                "for the poorest."
            ),
            "hi": (
                "मॉडल भाव वह दर है जिस पर उस दिन मंडी में सबसे ज़्यादा माल बिका, इसलिए आपको क्या "
                "मिलेगा इसका सबसे सही अंदाज़ा इसी से लगता है। अधिकतम भाव आम तौर पर सबसे अच्छी "
                "क्वालिटी की छोटी ढेरी को मिलता है और न्यूनतम भाव सबसे कमज़ोर माल को।"
            ),
            "mr": (
                "मॉडल भाव म्हणजे त्या दिवशी मंडईत सर्वाधिक माल ज्या दराने विकला गेला तो दर; "
                "तुम्हाला काय मिळेल याचा सर्वात योग्य अंदाज यावरून येतो. कमाल भाव साधारणपणे उत्तम "
                "दर्जाच्या थोड्या मालाला मिळतो आणि किमान भाव हलक्या मालाला."
            ),
            "bn": (
                "মোডাল দাম হল সেই দর, যাতে ওই দিন মান্ডিতে সবচেয়ে বেশি মাল বিক্রি হয়েছে; তাই "
                "আপনি কত পাবেন তার সবচেয়ে ভালো আন্দাজ এটাই। সর্বোচ্চ দাম সাধারণত সেরা মানের "
                "অল্প মালের জন্য মেলে, আর সর্বনিম্ন দাম সবচেয়ে খারাপ মালের জন্য।"
            ),
            "ta": (
                "மோடல் விலை என்பது அன்று மண்டியில் அதிக அளவு விளைபொருள் விற்கப்பட்ட விலை; "
                "உங்களுக்கு என்ன கிடைக்கும் என்பதற்கு இதுவே சிறந்த வழிகாட்டி. அதிகபட்ச விலை "
                "பொதுவாக மிகச் சிறந்த தரமுள்ள சிறிய அளவுக்கும், குறைந்தபட்ச விலை தரம் குறைந்த "
                "பொருளுக்கும் கிடைக்கும்."
            ),
        },
        "Agmarknet, Directorate of Marketing and Inspection",
        "https://agmarknet.gov.in",
        authority="official",
        keywords=(
            "modal price meaning what does modal mean minimum maximum price difference "
            "min max model rate मॉडल भाव क्या है न्यूनतम अधिकतम भाव का मतलब model bhav kya hota "
            "hai मॉडल दर म्हणजे काय কোন দাম ধরব மோடல் விலை என்றால் என்ன"
        ),
    ),
    Guide(
        "quintal", "units",
        {
            "en": (
                "Mandi prices are quoted per quintal. One quintal is 100 kg and one tonne is "
                "10 quintals. To get the price per kg, divide the quintal price by 100."
            ),
            "hi": (
                "मंडी के भाव प्रति क्विंटल बताए जाते हैं। एक क्विंटल में 100 किलो होते हैं और एक "
                "टन में 10 क्विंटल। प्रति किलो भाव निकालने के लिए क्विंटल के भाव को 100 से भाग दें।"
            ),
            "mr": (
                "मंडईचे भाव प्रति क्विंटल सांगितले जातात. एक क्विंटल म्हणजे 100 किलो आणि एक टन "
                "म्हणजे 10 क्विंटल. किलोचा भाव काढण्यासाठी क्विंटलच्या भावाला 100 ने भागा."
            ),
            "bn": (
                "মান্ডির দাম প্রতি কুইন্টাল হিসাবে বলা হয়। এক কুইন্টাল মানে 100 কেজি, আর এক টন "
                "মানে 10 কুইন্টাল। কেজি প্রতি দাম বের করতে কুইন্টালের দামকে 100 দিয়ে ভাগ করুন।"
            ),
            "ta": (
                "மண்டி விலைகள் குவிண்டாலுக்குச் சொல்லப்படுகின்றன. ஒரு குவிண்டால் என்பது 100 "
                "கிலோ; ஒரு டன் என்பது 10 குவிண்டால். ஒரு கிலோ விலையை அறிய குவிண்டால் விலையை "
                "100 ஆல் வகுக்கவும்."
            ),
        },
        "Agmarknet, Directorate of Marketing and Inspection",
        "https://agmarknet.gov.in",
        authority="official",
        keywords=(
            "quintal kg kilo how many kilograms in one quintal ton tonne per kg price convert "
            "unit क्विंटल में कितने किलो एक क्विंटल कितना होता है kuntal kitna hota hai ek quintal "
            "me kitne kilo एक क्विंटल म्हणजे किती किलो এক কুইন্টালে কত কেজি ஒரு குவிண்டால் எத்தனை கிலோ"
        ),
    ),
    Guide(
        "arrivals", "terms",
        {
            "en": (
                "Arrivals are the quantity of a crop brought to the mandi that day. When "
                "arrivals jump, the price usually softens within days; when arrivals thin "
                "out, it firms up."
            ),
            "hi": (
                "आवक का मतलब है उस दिन मंडी में आई फसल की मात्रा। आवक अचानक बढ़ने पर भाव आम तौर "
                "पर कुछ ही दिनों में नरम पड़ जाता है, और आवक घटने पर भाव मज़बूत होता है।"
            ),
            "mr": (
                "आवक म्हणजे त्या दिवशी मंडईत आलेल्या मालाचे प्रमाण. आवक अचानक वाढली की भाव "
                "साधारणपणे काही दिवसांत नरमतो, आणि आवक घटली की भाव वधारतो."
            ),
            "bn": (
                "জোগান বা আমদানি মানে ওই দিন মান্ডিতে কতটা ফসল এসেছে। জোগান হঠাৎ বাড়লে দাম "
                "সাধারণত কয়েক দিনের মধ্যে নরম হয়, আর জোগান কমলে দাম চড়ে।"
            ),
            "ta": (
                "வரத்து என்பது அன்று மண்டிக்கு வந்த விளைபொருளின் அளவு. வரத்து திடீரென "
                "அதிகரித்தால் விலை பொதுவாக சில நாட்களில் குறையும்; வரத்து குறைந்தால் விலை உயரும்."
            ),
        },
        "Agmarknet, Directorate of Marketing and Inspection",
        "https://agmarknet.gov.in",
        authority="official",
        keywords=(
            "arrivals arrival meaning what is arrival supply quantity brought आवक क्या है आवक का "
            "मतलब aavak kya hai awak आवक म्हणजे काय জোগান মানে কী வரத்து என்றால் என்ன"
        ),
    ),
    Guide(
        "retail-gap", "terms",
        {
            "en": (
                "The mandi price is a wholesale price. The retail price in town is higher "
                "because it also covers transport, market charges, wastage and the margins "
                "of the wholesaler and the retailer."
            ),
            "hi": (
                "मंडी का भाव थोक भाव होता है। शहर का खुदरा भाव इससे ऊँचा होता है क्योंकि उसमें "
                "ढुलाई, मंडी के खर्चे, माल की बर्बादी और थोक व खुदरा व्यापारी का मुनाफ़ा भी जुड़ता है।"
            ),
            "mr": (
                "मंडईचा भाव हा घाऊक भाव असतो. शहरातील किरकोळ भाव त्यापेक्षा जास्त असतो कारण "
                "त्यात वाहतूक, बाजार खर्च, मालाची नासाडी आणि घाऊक व किरकोळ व्यापाऱ्यांचा नफा "
                "यांचाही समावेश असतो."
            ),
            "bn": (
                "মান্ডির দাম হল পাইকারি দাম। শহরের খুচরো দাম এর চেয়ে বেশি, কারণ তাতে পরিবহন, "
                "বাজারের খরচ, মাল নষ্ট হওয়া এবং পাইকার ও খুচরো বিক্রেতার লাভও যোগ হয়।"
            ),
            "ta": (
                "மண்டி விலை என்பது மொத்த விலை. நகரத்தில் சில்லறை விலை இதைவிட அதிகம்; ஏனெனில் "
                "அதில் போக்குவரத்து, சந்தைச் செலவுகள், வீணாகும் பொருள், மொத்த மற்றும் சில்லறை "
                "வியாபாரிகளின் லாபம் ஆகியவையும் சேரும்."
            ),
        },
        "General market practice",
        keywords=(
            "retail wholesale shop price higher than mandi why market price different consumer "
            "pays more customers pay so much less than what the customer pays farmer gets "
            "खुदरा थोक दुकान में महंगा मंडी में सस्ता क्यों बाजार में ज्यादा दाम dukan me "
            "mehenga किरकोळ घाऊक फरक খুচরো পাইকারি দামের তফাত சில்லறை மொத்த விலை வித்தியாசம்"
        ),
    ),
    Guide(
        "price-source", "data",
        {
            "en": (
                "The prices here come from Agmarknet, the Government of India's mandi price "
                "service, which reports each day's minimum, maximum and modal price for "
                "regulated markets. A price can be a day or two old in some states, so "
                "confirm at the mandi before a long trip."
            ),
            "hi": (
                "यहाँ के भाव एगमार्कनेट से आते हैं, जो भारत सरकार की मंडी भाव सेवा है और नियमित "
                "मंडियों का हर दिन का न्यूनतम, अधिकतम और मॉडल भाव बताती है। कुछ राज्यों में भाव "
                "एक-दो दिन पुराना हो सकता है, इसलिए दूर जाने से पहले मंडी में पक्का कर लें।"
            ),
            "mr": (
                "इथले भाव अॅगमार्कनेटवरून येतात; ही भारत सरकारची मंडई भाव सेवा असून ती नियंत्रित "
                "बाजारांचा दररोजचा किमान, कमाल आणि मॉडल भाव देते. काही राज्यांत भाव एक-दोन दिवस "
                "जुना असू शकतो, म्हणून लांब जाण्यापूर्वी मंडईत खात्री करून घ्या."
            ),
            "bn": (
                "এখানকার দাম আসে অ্যাগমার্কনেট থেকে, যা ভারত সরকারের মান্ডি-দর পরিষেবা এবং "
                "নিয়ন্ত্রিত বাজারগুলির প্রতিদিনের সর্বনিম্ন, সর্বোচ্চ ও মোডাল দাম জানায়। কিছু রাজ্যে "
                "দাম এক-দু দিনের পুরোনো হতে পারে, তাই দূরে যাওয়ার আগে মান্ডিতে জেনে নিন।"
            ),
            "ta": (
                "இங்குள்ள விலைகள் அக்மார்க்நெட்டிலிருந்து வருகின்றன; இது இந்திய அரசின் மண்டி "
                "விலைச் சேவை. ஒழுங்குமுறைச் சந்தைகளின் அன்றாட குறைந்தபட்ச, அதிகபட்ச, மோடல் "
                "விலைகளை இது தெரிவிக்கிறது. சில மாநிலங்களில் விலை ஓரிரு நாள் பழையதாக "
                "இருக்கலாம்; எனவே தொலைவு செல்லும் முன் மண்டியில் உறுதி செய்யுங்கள்."
            ),
        },
        "Agmarknet, Directorate of Marketing and Inspection",
        "https://agmarknet.gov.in",
        authority="official",
        keywords=(
            "where do these prices come from source of price is this price correct real "
            "reliable trust agmarknet data old updated how often ये भाव कहाँ से आते हैं भाव सही है "
            "क्या किसका डेटा भरोसा yeh bhav kahan se aata hai sahi hai kya हे भाव कुठून येतात "
            "এই দাম কোথা থেকে আসে இந்த விலை எங்கிருந்து வருகிறது"
        ),
    ),
    # ----------------------------------------------------- support price, selling
    Guide(
        "msp-explained", "msp",
        {
            "en": (
                "The Minimum Support Price (MSP) is the price at which government agencies "
                "buy a crop. It is announced every year for 22 crops, along with a Fair and "
                "Remunerative Price for sugarcane. It is not a guaranteed mandi rate: where "
                "government buying is thin, the mandi price can fall below the MSP."
            ),
            "hi": (
                "न्यूनतम समर्थन मूल्य (MSP) वह भाव है जिस पर सरकारी एजेंसियाँ फसल खरीदती हैं। यह "
                "हर साल 22 फसलों के लिए घोषित होता है, और गन्ने के लिए उचित एवं लाभकारी मूल्य "
                "(FRP) तय होता है। यह मंडी भाव की गारंटी नहीं है: जहाँ सरकारी खरीद कम होती है, "
                "वहाँ मंडी भाव MSP से नीचे जा सकता है।"
            ),
            "mr": (
                "किमान आधारभूत भाव (हमीभाव, MSP) म्हणजे ज्या भावाने सरकारी संस्था पीक खरेदी "
                "करतात तो भाव. तो दरवर्षी 22 पिकांसाठी जाहीर होतो, आणि उसासाठी रास्त आणि "
                "किफायतशीर दर (FRP) ठरतो. ही मंडई भावाची हमी नाही: जिथे सरकारी खरेदी कमी असते "
                "तिथे मंडई भाव हमीभावापेक्षा खाली जाऊ शकतो."
            ),
            "bn": (
                "ন্যূনতম সহায়ক মূল্য (MSP) হল সেই দাম, যাতে সরকারি সংস্থা ফসল কেনে। প্রতি বছর "
                "22টি ফসলের জন্য এটি ঘোষণা করা হয়, আর আখের জন্য ঠিক হয় ন্যায্য ও লাভজনক মূল্য "
                "(FRP)। এটি মান্ডি দরের নিশ্চয়তা নয়: যেখানে সরকারি ক্রয় কম, সেখানে মান্ডির দাম "
                "MSP-র নিচে নামতে পারে।"
            ),
            "ta": (
                "குறைந்தபட்ச ஆதரவு விலை (MSP) என்பது அரசு நிறுவனங்கள் பயிரை வாங்கும் விலை. இது "
                "ஒவ்வொரு ஆண்டும் 22 பயிர்களுக்கு அறிவிக்கப்படுகிறது; கரும்புக்கு நியாயமான மற்றும் "
                "ஆதாய விலை (FRP) நிர்ணயிக்கப்படுகிறது. இது மண்டி விலைக்கான உத்தரவாதம் அல்ல: "
                "அரசு கொள்முதல் குறைவாக உள்ள இடங்களில் மண்டி விலை MSP-க்குக் கீழே போகலாம்."
            ),
        },
        "Commission for Agricultural Costs and Prices, Government of India",
        authority="official",
        keywords=(
            "what is msp minimum support price meaning explained which crops have msp is msp "
            "guaranteed government rate sarkari rate एमएसपी क्या है न्यूनतम समर्थन मूल्य क्या होता है "
            "सरकारी भाव किन फसलों का msp kya hota hai samarthan mulya हमीभाव म्हणजे काय आधारभूत "
            "किंमत এমএসপি কী সহায়ক মূল্য কাকে বলে ஆதரவு விலை என்றால் என்ன"
        ),
    ),
    Guide(
        "msp-procurement", "procurement",
        {
            "en": (
                "To sell at MSP, register before the season on your state's procurement "
                "portal or at the purchase centre, with your Aadhaar, land record and bank "
                "passbook. Bring clean, dry produce of fair average quality on the day you "
                "are called; the payment comes into your bank account."
            ),
            "hi": (
                "MSP पर बेचने के लिए सीजन से पहले अपने राज्य के खरीद पोर्टल पर या खरीद केंद्र पर "
                "पंजीकरण कराएँ; आधार, ज़मीन के कागज़ और बैंक पासबुक साथ रखें। बुलाए गए दिन साफ़, "
                "सूखी और औसत अच्छी क्वालिटी (FAQ) की उपज लेकर जाएँ; पैसा सीधे आपके बैंक खाते में "
                "आता है।"
            ),
            "mr": (
                "हमीभावाने विकण्यासाठी हंगामापूर्वी तुमच्या राज्याच्या खरेदी पोर्टलवर किंवा खरेदी "
                "केंद्रावर नोंदणी करा; आधार, सातबारा उतारा आणि बँक पासबुक सोबत ठेवा. बोलावलेल्या "
                "दिवशी स्वच्छ, वाळलेला आणि सरासरी चांगल्या दर्जाचा (FAQ) माल घेऊन जा; पैसे थेट "
                "तुमच्या बँक खात्यात जमा होतात."
            ),
            "bn": (
                "MSP-তে বিক্রি করতে মরসুমের আগে আপনার রাজ্যের ক্রয় পোর্টালে বা ক্রয়কেন্দ্রে নাম "
                "নথিভুক্ত করুন; আধার, জমির কাগজ ও ব্যাঙ্কের পাসবই সঙ্গে রাখুন। যেদিন ডাকা হবে "
                "সেদিন পরিষ্কার, শুকনো ও গড় ভালো মানের (FAQ) ফসল নিয়ে যান; টাকা সরাসরি আপনার "
                "ব্যাঙ্ক অ্যাকাউন্টে আসে।"
            ),
            "ta": (
                "MSP-யில் விற்க, பருவத்திற்கு முன்பே உங்கள் மாநில கொள்முதல் இணையதளத்திலோ "
                "கொள்முதல் நிலையத்திலோ பதிவு செய்யுங்கள்; ஆதார், நில ஆவணம், வங்கி பாஸ்புக் "
                "ஆகியவற்றை எடுத்துச் செல்லுங்கள். அழைக்கப்படும் நாளில் சுத்தமான, உலர்ந்த, சராசரி "
                "நல்ல தரமுள்ள (FAQ) விளைபொருளைக் கொண்டு செல்லுங்கள்; பணம் நேரடியாக உங்கள் "
                "வங்கிக் கணக்கில் வரும்."
            ),
        },
        "Department of Food and Public Distribution and state procurement agencies",
        keywords=(
            "how to sell at msp register registration procurement government purchase centre "
            "documents needed token sarkari kharid MSP पर कैसे बेचें सरकारी खरीद पंजीकरण रजिस्ट्रेशन "
            "कौन से कागज़ चाहिए खरीद केंद्र msp par kaise beche registration kaise kare हमीभावाने "
            "विक्री नोंदणी कशी करावी এমএসপিতে বিক্রি নথিভুক্তি কীভাবে அரசு கொள்முதல் பதிவு எப்படி"
        ),
    ),
    Guide(
        "enam", "enam",
        {
            "en": (
                "eNAM (National Agriculture Market) is the government's online mandi. Traders "
                "from other markets can bid for your lot, and the payment comes into your "
                "bank account. Registration is free — at your eNAM mandi or on enam.gov.in — "
                "with an identity proof and your bank passbook. Helpline: 1800 270 0224."
            ),
            "hi": (
                "ई-नाम (राष्ट्रीय कृषि बाज़ार) सरकार की ऑनलाइन मंडी है। दूसरी मंडियों के व्यापारी भी "
                "आपकी ढेरी पर बोली लगा सकते हैं, और भुगतान सीधे आपके बैंक खाते में आता है। "
                "पंजीकरण मुफ़्त है — अपनी ई-नाम मंडी में या enam.gov.in पर — पहचान पत्र और बैंक "
                "पासबुक के साथ। हेल्पलाइन: 1800 270 0224।"
            ),
            "mr": (
                "ई-नाम (राष्ट्रीय कृषी बाजार) ही सरकारची ऑनलाइन मंडई आहे. इतर बाजारांतील "
                "व्यापारीही तुमच्या मालावर बोली लावू शकतात, आणि पैसे थेट तुमच्या बँक खात्यात येतात. "
                "नोंदणी मोफत आहे — तुमच्या ई-नाम मंडईत किंवा enam.gov.in वर — ओळखपत्र आणि बँक "
                "पासबुक घेऊन. हेल्पलाइन: 1800 270 0224."
            ),
            "bn": (
                "ই-ন্যাম (জাতীয় কৃষি বাজার) হল সরকারের অনলাইন মান্ডি। অন্য বাজারের ব্যবসায়ীরাও "
                "আপনার মালের জন্য দর হাঁকতে পারেন, আর টাকা সরাসরি আপনার ব্যাঙ্ক অ্যাকাউন্টে আসে। "
                "নথিভুক্তি বিনামূল্যে — আপনার ই-ন্যাম মান্ডিতে বা enam.gov.in-এ — পরিচয়পত্র ও "
                "ব্যাঙ্কের পাসবই দিয়ে। হেল্পলাইন: 1800 270 0224।"
            ),
            "ta": (
                "இ-நாம் (தேசிய வேளாண் சந்தை) என்பது அரசின் இணையவழி மண்டி. பிற சந்தைகளின் "
                "வியாபாரிகளும் உங்கள் விளைபொருளுக்கு ஏலம் கேட்கலாம்; பணம் நேரடியாக உங்கள் "
                "வங்கிக் கணக்கில் வரும். பதிவு இலவசம் — உங்கள் இ-நாம் மண்டியிலோ enam.gov.in "
                "தளத்திலோ — அடையாளச் சான்று, வங்கி பாஸ்புக் கொண்டு பதிவு செய்யலாம். உதவி எண்: "
                "1800 270 0224."
            ),
        },
        "eNAM, Ministry of Agriculture and Farmers Welfare",
        "https://enam.gov.in",
        authority="official",
        keywords=(
            "enam e-nam national agriculture market online mandi sell online bidding how to "
            "register on enam app ई-नाम क्या है ई नाम पर रजिस्ट्रेशन ऑनलाइन मंडी ऑनलाइन बेचना enam "
            "kya hai online kaise beche ई-नाम नोंदणी ऑनलाइन विक्री ই-ন্যাম কী অনলাইনে বিক্রি "
            "இ-நாம் என்றால் என்ன ஆன்லைன் விற்பனை"
        ),
    ),
    Guide(
        "mandi-charges", "charges",
        {
            "en": (
                "What you take home is the sale price minus the mandi charges: the market "
                "fee, commission where it applies, and labour for unloading, weighing and "
                "bagging. The rates differ from state to state, so ask for a sale slip that "
                "shows the weight, the rate and every deduction."
            ),
            "hi": (
                "आपके हाथ में बिक्री के भाव में से मंडी के खर्चे घटाकर पैसा आता है: मंडी शुल्क, जहाँ "
                "लागू हो वहाँ आढ़त (कमीशन), और उतराई, तुलाई व भराई की मज़दूरी। ये दरें हर राज्य में "
                "अलग हैं, इसलिए बिक्री की पर्ची ज़रूर लें जिसमें वज़न, भाव और हर कटौती लिखी हो।"
            ),
            "mr": (
                "विक्रीच्या भावातून मंडईचे खर्च वजा होऊन पैसे हातात येतात: बाजार फी, जिथे लागू असेल "
                "तिथे अडत (कमिशन), आणि हमाली, तोलाई व भराईची मजुरी. हे दर प्रत्येक राज्यात वेगळे "
                "असतात, म्हणून वजन, भाव आणि प्रत्येक कपात लिहिलेली विक्री पट्टी नक्की घ्या."
            ),
            "bn": (
                "বিক্রির দাম থেকে মান্ডির খরচ বাদ দিয়ে যা থাকে সেটাই আপনার হাতে আসে: বাজার ফি, "
                "যেখানে প্রযোজ্য সেখানে কমিশন (আড়তদারি), আর মাল নামানো, ওজন ও বস্তাবন্দির "
                "মজুরি। এই হার রাজ্যভেদে আলাদা, তাই ওজন, দর ও প্রতিটি কাটছাঁট লেখা বিক্রির রসিদ "
                "অবশ্যই নিন।"
            ),
            "ta": (
                "விற்பனை விலையிலிருந்து மண்டிச் செலவுகளைக் கழித்ததே உங்கள் கைக்கு வரும்: சந்தைக் "
                "கட்டணம், பொருந்தும் இடங்களில் தரகு (கமிஷன்), இறக்குதல், எடை போடுதல், மூட்டை "
                "கட்டுதலுக்கான கூலி. இந்த விகிதங்கள் மாநிலத்துக்கு மாநிலம் மாறும்; எனவே எடை, விலை, "
                "ஒவ்வொரு பிடித்தமும் எழுதப்பட்ட விற்பனைச் சீட்டைக் கேட்டு வாங்குங்கள்."
            ),
        },
        "State APMC Acts and market committee rules",
        keywords=(
            "mandi fee market fee commission deductions charges cut tax arhat dalali hamali "
            "tolai weighing labour how much is deducted sale slip receipt मंडी शुल्क आढ़त कमीशन "
            "कटौती दलाली हमाली तुलाई कितना कटता है पर्ची mandi me kitna katta hai commission "
            "kitna बाजार फी अडत हमाली तोलाई कपात মান্ডির খরচ কমিশন কাটা যায় சந்தைக் கட்டணம் தரகு "
            "கமிஷன் பிடித்தம்"
        ),
    ),
    Guide(
        "transport", "transport",
        {
            "en": _transport(
                "A distant mandi pays only if its price is higher by more than the cost of "
                "getting there. Our estimate for a shared truck is about Rs {per100} per "
                "quintal for 100 km (Rs {fixed} for loading and unloading, plus {paise} "
                "paise for every km)."
            ),
            "hi": _transport(
                "दूर की मंडी तभी फ़ायदेमंद है जब वहाँ का भाव पहुँचाने के खर्च से ज़्यादा ऊँचा हो। साझा "
                "ट्रक के लिए हमारा अनुमान है: 100 किमी के लिए लगभग {per100} रुपये प्रति क्विंटल "
                "({fixed} रुपये लदाई-उतराई के, और हर किमी के {paise} पैसे)।"
            ),
            "mr": _transport(
                "दूरची मंडई तेव्हाच फायद्याची ठरते जेव्हा तिथला भाव वाहतूक खर्चापेक्षा जास्त फरकाने "
                "चढा असतो. सामायिक ट्रकसाठी आमचा अंदाज: 100 किमीसाठी प्रति क्विंटल सुमारे {per100} "
                "रुपये ({fixed} रुपये चढ-उतारासाठी, आणि प्रत्येक किमीला {paise} पैसे)."
            ),
            "bn": _transport(
                "দূরের মান্ডি তখনই লাভজনক, যখন সেখানকার দাম পৌঁছানোর খরচের চেয়েও বেশি তফাতে "
                "উঁচু থাকে। ভাগের ট্রকের জন্য আমাদের আনুমানিক হিসাব: 100 কিমির জন্য প্রতি কুইন্টাল "
                "প্রায় {per100} টাকা (মাল ওঠানো-নামানোর {fixed} টাকা, আর প্রতি কিমিতে {paise} "
                "পয়সা)।"
            ),
            "ta": _transport(
                "தொலைவிலுள்ள மண்டியில் விலை, அங்கு கொண்டு செல்லும் செலவை விட அதிகமாக "
                "உயர்ந்திருந்தால் மட்டுமே லாபம். பகிர்வு லாரிக்கான எங்கள் மதிப்பீடு: 100 கி.மீ.க்கு "
                "குவிண்டாலுக்கு சுமார் {per100} ரூபாய் (ஏற்றி இறக்க {fixed} ரூபாய், ஒவ்வொரு "
                "கி.மீ.க்கும் {paise} பைசா)."
            ),
        },
        "This service's transport-cost estimate",
        authority="estimate",
        figures=(float(_PER_100_KM), float(_FIXED)),
        keywords=(
            "transport cost freight truck fare is it worth going to another far mandi distance "
            "km away take my crop travel bhada kiraya भाड़ा किराया ढुलाई दूर की मंडी ले जाना ठीक है "
            "दूसरी मंडी जाऊं कितना खर्चा bhada kitna lagega dusri mandi le jau वाहतूक खर्च भाडे "
            "दुसऱ्या मंडईत পরিবহন খরচ গাড়ি ভাড়া দূরের মান্ডি போக்குவரத்து செலவு வாடகை தொலைவு"
        ),
    ),
    # ---------------------------------------------------------------- storage
    Guide(
        "potato-storage", "storage",
        {
            "en": (
                "Before storing potatoes, let them dry and their skin harden in shade for "
                "about two weeks, and take out cut or diseased tubers. Keep them in the "
                "dark — light turns them green. To hold them for more than a few weeks use a "
                "cold store (2 to 4°C), and compare its rent and the weight lost with the "
                "price rise you expect."
            ),
            "hi": (
                "आलू रखने से पहले उसे लगभग दो हफ़्ते छाँव में सूखने दें ताकि छिलका पक्का हो जाए, और "
                "कटे या रोगी आलू निकाल दें। आलू को अँधेरे में रखें — रोशनी से वह हरा पड़ जाता है। कुछ "
                "हफ़्तों से ज़्यादा रखना हो तो कोल्ड स्टोरेज (2 से 4°C) में रखें, और उसके किराए व वज़न "
                "की घटत की तुलना भाव में अपेक्षित बढ़त से कर लें।"
            ),
            "mr": (
                "बटाटे साठवण्यापूर्वी साल घट्ट होण्यासाठी त्यांना साधारण दोन आठवडे सावलीत वाळू द्या, "
                "आणि कापलेले किंवा रोगट बटाटे वेगळे काढा. बटाटे अंधारात ठेवा — उजेडाने ते हिरवे "
                "पडतात. काही आठवड्यांपेक्षा जास्त ठेवायचे असल्यास शीतगृहात (2 ते 4°C) ठेवा, आणि "
                "त्याचे भाडे व वजनातील घट यांची तुलना अपेक्षित भाववाढीशी करा."
            ),
            "bn": (
                "আলু মজুত করার আগে খোসা শক্ত হওয়ার জন্য প্রায় দু সপ্তাহ ছায়ায় শুকোতে দিন, আর "
                "কাটা বা রোগধরা আলু বেছে ফেলুন। আলু অন্ধকারে রাখুন — আলো পেলে সবুজ হয়ে যায়। "
                "কয়েক সপ্তাহের বেশি রাখতে হলে হিমঘরে (2 থেকে 4°C) রাখুন, আর তার ভাড়া ও ওজন "
                "কমার সঙ্গে প্রত্যাশিত দাম বৃদ্ধির তুলনা করে নিন।"
            ),
            "ta": (
                "உருளைக்கிழங்கை சேமிக்கும் முன், தோல் உறுதியாக சுமார் இரண்டு வாரம் நிழலில் உலர "
                "விடுங்கள்; வெட்டுப்பட்ட அல்லது நோயுற்ற கிழங்குகளை நீக்குங்கள். இருட்டில் வையுங்கள் — "
                "வெளிச்சம் பட்டால் பச்சையாகிவிடும். சில வாரங்களுக்கு மேல் வைக்க குளிர்பதனக் கிடங்கை "
                "(2 முதல் 4°C) பயன்படுத்துங்கள்; அதன் வாடகையையும் எடை இழப்பையும் எதிர்பார்க்கும் "
                "விலை உயர்வோடு ஒப்பிட்டுப் பாருங்கள்."
            ),
        },
        "Based on ICAR-Central Potato Research Institute storage guidance",
        crops=("Potato",),
        keywords=(
            "how to store potato keep potatoes cold storage rent how long sprouting green rot "
            "spoil आलू कैसे रखें भंडारण कोल्ड स्टोरेज में कितने दिन सड़ना अंकुर हरा aloo kaise rakhe "
            "cold storage me rakhu बटाटा साठवण शीतगृह আলু মজুত হিমঘর সংরক্ষণ உருளைக்கிழங்கு "
            "சேமிப்பு குளிர்பதனக் கிடங்கு"
        ),
    ),
    Guide(
        "onion-storage", "storage",
        {
            "en": (
                "Dry onions in the field for 3 to 5 days and then in shade for about 10 to 15 "
                "days. Cut the tops leaving a 2 to 3 cm neck, and remove damaged or "
                "thick-necked bulbs. Store them in a well-ventilated shed, raised off the "
                "ground and not piled deep. Summer-harvested (rabi) onions keep for months; "
                "rainy-season (kharif) onions do not, so sell those soon."
            ),
            "hi": (
                "प्याज को खेत में 3 से 5 दिन और फिर छाँव में लगभग 10 से 15 दिन सुखाएँ। पत्तियाँ "
                "काटते समय 2 से 3 सेमी गर्दन छोड़ें, और कटे-फटे या मोटी गर्दन वाले कंद अलग कर दें। "
                "इसे हवादार शेड में, ज़मीन से ऊपर और कम ऊँचाई के ढेर में रखें। गर्मी में निकला (रबी) "
                "प्याज महीनों टिकता है; बरसात का (खरीफ) प्याज नहीं टिकता, इसलिए उसे जल्दी बेच दें।"
            ),
            "mr": (
                "कांदा शेतात 3 ते 5 दिवस आणि नंतर सावलीत साधारण 10 ते 15 दिवस वाळवा. पात "
                "कापताना 2 ते 3 सेंमी मान ठेवा, आणि खराब किंवा जाड मानेचे कांदे वेगळे काढा. तो "
                "हवेशीर चाळीत, जमिनीपासून उंचावर आणि कमी उंचीच्या थरात साठवा. उन्हाळ (रब्बी) "
                "कांदा अनेक महिने टिकतो; खरीप कांदा टिकत नाही, म्हणून तो लवकर विका."
            ),
            "bn": (
                "পেঁয়াজ মাঠে 3 থেকে 5 দিন, তারপর ছায়ায় প্রায় 10 থেকে 15 দিন শুকিয়ে নিন। ডগা "
                "কাটার সময় 2 থেকে 3 সেমি গলা রাখুন, আর ক্ষতিগ্রস্ত বা মোটা-গলা পেঁয়াজ বেছে "
                "ফেলুন। হাওয়া চলাচল করে এমন ঘরে, মাটি থেকে উঁচুতে এবং পাতলা স্তরে রাখুন। গরমে "
                "তোলা (রবি) পেঁয়াজ কয়েক মাস থাকে; বর্ষার (খরিফ) পেঁয়াজ থাকে না, তাই সেটা "
                "তাড়াতাড়ি বিক্রি করুন।"
            ),
            "ta": (
                "வெங்காயத்தை வயலில் 3 முதல் 5 நாட்களும், பின்னர் நிழலில் சுமார் 10 முதல் 15 "
                "நாட்களும் உலர்த்துங்கள். தாள்களை வெட்டும்போது 2 முதல் 3 செ.மீ. கழுத்து விடுங்கள்; "
                "சேதமடைந்த அல்லது தடித்த கழுத்துள்ள வெங்காயங்களை நீக்குங்கள். காற்றோட்டமுள்ள "
                "கொட்டகையில், தரையிலிருந்து உயரத்தில், அதிக உயரம் குவிக்காமல் சேமியுங்கள். கோடையில் "
                "அறுவடையாகும் (ரபி) வெங்காயம் பல மாதங்கள் தாங்கும்; மழைக்கால (காரிஃப்) வெங்காயம் "
                "தாங்காது, எனவே அதை விரைவில் விற்றுவிடுங்கள்."
            ),
        },
        "Based on ICAR-Directorate of Onion and Garlic Research and NHRDF guidance",
        crops=("Onion", "Garlic"),
        keywords=(
            "how to store onion keep onions from rotting curing drying storage shed chawl how "
            "long sprouting spoil प्याज कैसे रखें भंडारण सड़ना खराब न हो सुखाना कितने दिन टिकता है "
            "pyaj kaise rakhe pyaz sad raha hai kharab ho raha kanda sathvan कांदा साठवण चाळ "
            "सडतो পেঁয়াজ মজুত পচে যাচ্ছে সংরক্ষণ வெங்காயம் சேமிப்பு அழுகல் உலர்த்துதல்"
        ),
    ),
    Guide(
        "grain-storage", "storage",
        {
            "en": (
                "Dry grain thoroughly in the sun before storing — a grain should crack, not "
                "dent, when you bite it. Use clean, dry bags or a metal bin, keep the bags on "
                "wooden planks away from the walls, and check every few weeks for insects. "
                "Airtight (hermetic) bags protect grain and pulses without chemicals."
            ),
            "hi": (
                "अनाज को रखने से पहले धूप में अच्छी तरह सुखाएँ — दाँत से दबाने पर दाना कट की आवाज़ "
                "के साथ टूटे, दबे नहीं। साफ़, सूखी बोरियाँ या धातु की कोठी इस्तेमाल करें, बोरियों को "
                "दीवार से हटाकर लकड़ी के तख़्तों पर रखें, और हर कुछ हफ़्ते में कीड़ों की जाँच करें। "
                "हवाबंद (हर्मेटिक) बोरियाँ बिना दवा के अनाज और दालों को बचाती हैं।"
            ),
            "mr": (
                "धान्य साठवण्यापूर्वी उन्हात चांगले वाळवा — दाताखाली दाणा कडकन फुटला पाहिजे, दबता "
                "कामा नये. स्वच्छ, कोरडी पोती किंवा धातूची कोठी वापरा, पोती भिंतीपासून दूर लाकडी "
                "फळ्यांवर ठेवा, आणि दर काही आठवड्यांनी किडीची तपासणी करा. हवाबंद (हर्मेटिक) पिशव्या "
                "रसायनांशिवाय धान्य आणि कडधान्यांचे रक्षण करतात."
            ),
            "bn": (
                "শস্য মজুত করার আগে রোদে ভালো করে শুকিয়ে নিন — দাঁতে চাপ দিলে দানা যেন কট করে "
                "ভাঙে, চেপ্টে না যায়। পরিষ্কার, শুকনো বস্তা বা ধাতুর পাত্র ব্যবহার করুন, বস্তা দেয়াল "
                "থেকে সরিয়ে কাঠের তক্তার ওপর রাখুন, আর কয়েক সপ্তাহ অন্তর পোকা লেগেছে কি না "
                "দেখুন। বায়ুরোধী (হারমেটিক) ব্যাগ রাসায়নিক ছাড়াই শস্য ও ডাল রক্ষা করে।"
            ),
            "ta": (
                "தானியத்தை சேமிக்கும் முன் வெயிலில் நன்றாக உலர்த்துங்கள் — கடித்தால் மணி நசுங்காமல் "
                "உடைய வேண்டும். சுத்தமான, உலர்ந்த சாக்குகள் அல்லது உலோகக் கலன்களைப் "
                "பயன்படுத்துங்கள்; சாக்குகளை சுவரிலிருந்து தள்ளி மரப்பலகைகள் மீது வையுங்கள்; சில "
                "வாரங்களுக்கு ஒருமுறை பூச்சி உள்ளதா எனப் பாருங்கள். காற்றுப்புகாத (ஹெர்மெடிக்) "
                "பைகள் இரசாயனம் இல்லாமல் தானியங்களையும் பருப்புகளையும் பாதுகாக்கும்."
            ),
        },
        "Based on Indian Grain Storage Management and Research Institute guidance",
        groups=("cereal", "pulse", "oilseed"),
        keywords=(
            "how to store grain wheat paddy pulses at home insects weevil bags bin godown "
            "drying keep safe अनाज कैसे रखें भंडारण घुन कीड़े बोरी कोठी सुखाना गेहूं धान दाल रखना "
            "anaj kaise rakhe ghun lag gaya धान्य साठवण कीड पोती শস্য মজুত পোকা বস্তা "
            "தானிய சேமிப்பு பூச்சி சாக்கு"
        ),
    ),
    Guide(
        "perishables", "storage",
        {
            "en": (
                "Vegetables and fruit lose value by the hour. Harvest in the cool of the "
                "morning or evening, keep the produce in shade, pack it in crates rather "
                "than sacks, and sell within a day or two. For a distant market, pick "
                "tomatoes when they have just begun to turn colour."
            ),
            "hi": (
                "सब्ज़ी और फल की कीमत हर घंटे घटती है। तुड़ाई सुबह या शाम की ठंडक में करें, माल को "
                "छाँव में रखें, बोरियों की जगह क्रेट में भरें, और एक-दो दिन के अंदर बेच दें। दूर की "
                "मंडी के लिए टमाटर तब तोड़ें जब उसका रंग बदलना शुरू ही हुआ हो।"
            ),
            "mr": (
                "भाजीपाला आणि फळांची किंमत तासागणिक घटते. तोडणी सकाळच्या किंवा संध्याकाळच्या "
                "गारव्यात करा, माल सावलीत ठेवा, पोत्यांऐवजी क्रेटमध्ये भरा, आणि एक-दोन दिवसांत "
                "विका. दूरच्या बाजारासाठी टोमॅटो रंग बदलायला नुकती सुरुवात झाल्यावर तोडा."
            ),
            "bn": (
                "সবজি ও ফলের দাম ঘণ্টায় ঘণ্টায় কমে। সকাল বা সন্ধ্যার ঠান্ডায় তুলুন, মাল ছায়ায় রাখুন, "
                "বস্তার বদলে ক্রেটে ভরুন, আর এক-দু দিনের মধ্যে বিক্রি করুন। দূরের বাজারের জন্য "
                "টমেটো তুলুন যখন রং সবে বদলাতে শুরু করেছে।"
            ),
            "ta": (
                "காய்கறி, பழங்களின் மதிப்பு மணிக்கு மணி குறையும். காலை அல்லது மாலை குளிர்ச்சியில் "
                "அறுவடை செய்யுங்கள், விளைபொருளை நிழலில் வையுங்கள், சாக்குகளுக்குப் பதிலாக "
                "கிரேட்டுகளில் அடுக்குங்கள், ஓரிரு நாட்களுக்குள் விற்றுவிடுங்கள். தொலைதூரச் சந்தைக்கு, "
                "தக்காளியை நிறம் மாறத் தொடங்கியவுடனே பறியுங்கள்."
            ),
        },
        "Based on National Horticulture Board post-harvest guidance",
        groups=("vegetable", "fruit"),
        keywords=(
            "how to keep vegetables fruit fresh tomato storage spoil rot shelf life how long "
            "packing crates harvest time सब्ज़ी कैसे रखें टमाटर खराब न हो कितने दिन टिकता है ताज़ा "
            "तुड़ाई पैकिंग sabji kaise rakhe tamatar kharab ho jata hai भाजीपाला टिकवणे टोमॅटो "
            "খারাপ না হয় সবজি তাজা காய்கறி கெடாமல் தக்காளி சேமிப்பு"
        ),
    ),
    # ----------------------------------------------------------------- quality
    Guide(
        "grading", "quality",
        {
            "en": (
                "Clean, sorted and well-dried produce earns a better price. Remove damaged "
                "and undersized pieces, sell each grade as a separate lot, and do not mix "
                "old stock with new."
            ),
            "hi": (
                "साफ़, छँटी हुई और अच्छी तरह सूखी उपज का भाव बेहतर मिलता है। खराब और छोटे दाने या "
                "फल निकाल दें, हर ग्रेड की अलग ढेरी बनाकर बेचें, और पुराने माल को नए में न मिलाएँ।"
            ),
            "mr": (
                "स्वच्छ, प्रतवारी केलेल्या आणि चांगल्या वाळलेल्या मालाला चांगला भाव मिळतो. खराब आणि "
                "लहान माल वेगळा काढा, प्रत्येक प्रतीचा वेगळा ढीग करून विका, आणि जुना माल नव्यात "
                "मिसळू नका."
            ),
            "bn": (
                "পরিষ্কার, বাছাই করা ও ভালোভাবে শুকোনো ফসলের দাম বেশি মেলে। নষ্ট ও ছোট মাল "
                "বেছে ফেলুন, প্রতিটি গ্রেড আলাদা করে বিক্রি করুন, আর পুরোনো মাল নতুনের সঙ্গে "
                "মেশাবেন না।"
            ),
            "ta": (
                "சுத்தமான, தரம் பிரித்த, நன்கு உலர்ந்த விளைபொருளுக்கு நல்ல விலை கிடைக்கும். "
                "சேதமடைந்த, சிறிய பொருட்களை நீக்குங்கள்; ஒவ்வொரு தரத்தையும் தனித்தனியாக "
                "விற்பனை செய்யுங்கள்; பழைய இருப்பை புதியதுடன் கலக்காதீர்கள்."
            ),
        },
        "Based on Directorate of Marketing and Inspection (Agmark) grading guidance",
        keywords=(
            "grading sorting quality how to get a better price higher rate cleaning grade lot "
            "ग्रेडिंग छँटाई क्वालिटी अच्छा भाव कैसे मिले ज्यादा दाम सफाई achha bhav kaise mile "
            "grading kaise kare प्रतवारी दर्जा चांगला भाव বাছাই গ্রেড ভালো দাম কীভাবে தரம் பிரித்தல் "
            "நல்ல விலை பெற"
        ),
    ),
    Guide(
        "moisture", "quality",
        {
            "en": (
                "Damp grain is paid less or turned away. Government centres set a moisture "
                "limit each season — for paddy it is usually 17 percent — so dry your grain "
                "well before you bring it."
            ),
            "hi": (
                "नम अनाज का भाव कम मिलता है या उसे लौटा दिया जाता है। सरकारी केंद्र हर सीजन नमी "
                "की सीमा तय करते हैं — धान के लिए यह आम तौर पर 17 प्रतिशत होती है — इसलिए अनाज "
                "को अच्छी तरह सुखाकर ही लाएँ।"
            ),
            "mr": (
                "ओलसर धान्याला कमी भाव मिळतो किंवा ते परत पाठवले जाते. सरकारी केंद्रे दर हंगामात "
                "ओलाव्याची मर्यादा ठरवतात — भातासाठी ती साधारणपणे 17 टक्के असते — म्हणून धान्य "
                "चांगले वाळवूनच आणा."
            ),
            "bn": (
                "ভেজা শস্যের দাম কম মেলে বা ফিরিয়ে দেওয়া হয়। সরকারি কেন্দ্র প্রতি মরসুমে আর্দ্রতার "
                "সীমা ঠিক করে — ধানের ক্ষেত্রে তা সাধারণত 17 শতাংশ — তাই শস্য ভালো করে শুকিয়ে "
                "তবেই আনুন।"
            ),
            "ta": (
                "ஈரமான தானியத்துக்கு விலை குறையும் அல்லது அது திருப்பி அனுப்பப்படும். அரசு "
                "நிலையங்கள் ஒவ்வொரு பருவத்திலும் ஈரப்பத வரம்பை நிர்ணயிக்கின்றன — நெல்லுக்கு இது "
                "பொதுவாக 17 சதவீதம் — எனவே தானியத்தை நன்றாக உலர்த்திய பிறகே கொண்டு வாருங்கள்."
            ),
        },
        "Based on Department of Food and Public Distribution uniform specifications",
        groups=("cereal", "pulse", "oilseed"),
        keywords=(
            "moisture wet damp grain rejected price cut how dry should paddy be moisture limit "
            "percent नमी गीला अनाज रिजेक्ट भाव कट नमी कितनी होनी चाहिए सुखाना nami kitni honi "
            "chahiye dhan gila hai ओलावा ओलसर धान्य আর্দ্রতা ভেজা ধান ஈரப்பதம் ஈரமான நெல்"
        ),
    ),
    # ------------------------------------------------------- finance and help
    Guide(
        "warehouse-receipt", "loan",
        {
            "en": (
                "If the price is low at harvest, you need not sell in distress. Store the "
                "grain in a registered (WDRA) warehouse and take a bank loan against the "
                "electronic warehouse receipt (e-NWR); sell when the price improves and repay "
                "the loan."
            ),
            "hi": (
                "कटाई के समय भाव कम हो तो मजबूरी में बेचना ज़रूरी नहीं है। अनाज को पंजीकृत (WDRA) "
                "गोदाम में रखें और इलेक्ट्रॉनिक गोदाम रसीद (e-NWR) पर बैंक से कर्ज़ ले लें; भाव "
                "सुधरने पर बेचें और कर्ज़ चुका दें।"
            ),
            "mr": (
                "काढणीच्या वेळी भाव कमी असेल तर अडचणीत विकण्याची गरज नाही. धान्य नोंदणीकृत "
                "(WDRA) गोदामात ठेवा आणि इलेक्ट्रॉनिक गोदाम पावतीवर (e-NWR) बँकेकडून कर्ज घ्या; "
                "भाव सुधारल्यावर विका आणि कर्ज फेडा."
            ),
            "bn": (
                "ফসল তোলার সময় দাম কম থাকলে বাধ্য হয়ে বিক্রি করার দরকার নেই। শস্য নথিভুক্ত "
                "(WDRA) গুদামে রাখুন এবং ইলেকট্রনিক গুদাম রসিদের (e-NWR) বদলে ব্যাঙ্ক থেকে ঋণ "
                "নিন; দাম বাড়লে বিক্রি করে ঋণ শোধ করুন।"
            ),
            "ta": (
                "அறுவடை நேரத்தில் விலை குறைவாக இருந்தால் நெருக்கடியில் விற்க வேண்டியதில்லை. "
                "தானியத்தை பதிவுபெற்ற (WDRA) கிடங்கில் வைத்து, மின்னணு கிடங்கு ரசீதின் (e-NWR) "
                "மீது வங்கியில் கடன் பெறுங்கள்; விலை உயர்ந்ததும் விற்று கடனை அடையுங்கள்."
            ),
        },
        "Warehousing Development and Regulatory Authority (WDRA)",
        "https://wdra.gov.in",
        authority="official",
        groups=("cereal", "pulse", "oilseed", "fibre", "spice"),
        keywords=(
            "warehouse receipt loan against crop pledge loan e-nwr wdra need money now but "
            "price is low distress sale godown loan गोदाम रसीद पर लोन फसल पर कर्ज़ पैसे की ज़रूरत "
            "है भाव कम है मजबूरी में बेचना godam rasid loan fasal par karz paise chahiye गोदाम "
            "पावती कर्ज তারণ কর্জ গুদাম রসিদ ঋণ கிடங்கு ரசீது கடன்"
        ),
    ),
    Guide(
        "kisan-call-centre", "helpline",
        {
            "en": (
                "Kisan Call Centre: call 1800-180-1551, toll-free, between 6 am and 10 pm for "
                "farming advice in your own language."
            ),
            "hi": (
                "किसान कॉल सेंटर: खेती की सलाह अपनी भाषा में पाने के लिए सुबह 6 बजे से रात 10 बजे "
                "के बीच 1800-180-1551 पर मुफ़्त कॉल करें।"
            ),
            "mr": (
                "किसान कॉल सेंटर: तुमच्या भाषेत शेतीचा सल्ला मिळवण्यासाठी सकाळी 6 ते रात्री 10 या "
                "वेळेत 1800-180-1551 या टोल-फ्री क्रमांकावर फोन करा."
            ),
            "bn": (
                "কিষান কল সেন্টার: নিজের ভাষায় চাষের পরামর্শ পেতে সকাল 6টা থেকে রাত 10টার মধ্যে "
                "1800-180-1551 নম্বরে বিনামূল্যে ফোন করুন।"
            ),
            "ta": (
                "கிசான் கால் சென்டர்: உங்கள் மொழியிலேயே விவசாய ஆலோசனை பெற, காலை 6 மணி முதல் "
                "இரவு 10 மணி வரை 1800-180-1551 என்ற கட்டணமில்லா எண்ணை அழையுங்கள்."
            ),
        },
        "Kisan Call Centre, Department of Agriculture and Farmers Welfare",
        "https://mkisan.gov.in",
        authority="official",
        keywords=(
            "helpline phone number toll free call centre who can i call for advice kisan call "
            "center expert हेल्पलाइन नंबर किसान कॉल सेंटर किससे बात करूँ फोन नंबर सलाह के लिए "
            "helpline number kya hai kisko call karu हेल्पलाइन क्रमांक शेतकरी হেল্পলাইন নম্বর কাকে "
            "ফোন করব உதவி எண் யாரை அழைப்பது"
        ),
    ),
    Guide(
        "farming-advice", "farming",
        {
            "en": (
                "This service covers the market side of farming — prices, selling, MSP and "
                "storage — not how to grow a crop. For advice on seed, fertiliser, pests, "
                "disease or irrigation, call the Kisan Call Centre on 1800-180-1551 "
                "(toll-free, 6 am to 10 pm) or ask your nearest Krishi Vigyan Kendra."
            ),
            "hi": (
                "यह सेवा खेती के बाज़ार वाले पक्ष की जानकारी देती है — भाव, बिक्री, एमएसपी और "
                "भंडारण — फसल उगाने की नहीं। बीज, खाद, कीट, रोग या सिंचाई की सलाह के लिए किसान "
                "कॉल सेंटर को 1800-180-1551 पर फ़ोन करें (मुफ़्त, सुबह 6 से रात 10 बजे तक) या अपने "
                "नज़दीकी कृषि विज्ञान केंद्र से पूछें।"
            ),
            "mr": (
                "ही सेवा शेतीच्या बाजाराशी संबंधित माहिती देते — भाव, विक्री, हमीभाव आणि साठवण — "
                "पीक कसे घ्यावे याची नाही. बियाणे, खत, कीड, रोग किंवा सिंचनाच्या सल्ल्यासाठी किसान "
                "कॉल सेंटरला 1800-180-1551 वर फोन करा (टोल-फ्री, सकाळी 6 ते रात्री 10) किंवा "
                "जवळच्या कृषी विज्ञान केंद्राला विचारा."
            ),
            "bn": (
                "এই পরিষেবা চাষের বাজার-সংক্রান্ত তথ্য দেয় — দাম, বিক্রি, এমএসপি ও মজুত — ফসল "
                "ফলানোর পদ্ধতি নয়। বীজ, সার, পোকা, রোগ বা সেচের পরামর্শের জন্য কিষান কল সেন্টারে "
                "1800-180-1551 নম্বরে ফোন করুন (বিনামূল্যে, সকাল 6টা থেকে রাত 10টা) অথবা কাছের "
                "কৃষি বিজ্ঞান কেন্দ্রে জিজ্ঞাসা করুন।"
            ),
            "ta": (
                "இந்தச் சேவை விவசாயத்தின் சந்தைப் பகுதியைப் பற்றியது — விலை, விற்பனை, MSP, "
                "சேமிப்பு — பயிர் வளர்ப்பு முறை பற்றியது அல்ல. விதை, உரம், பூச்சி, நோய், பாசனம் "
                "குறித்த ஆலோசனைக்கு கிசான் கால் சென்டரை 1800-180-1551 என்ற எண்ணில் அழையுங்கள் "
                "(கட்டணமில்லை, காலை 6 முதல் இரவு 10 வரை) அல்லது அருகிலுள்ள வேளாண் அறிவியல் "
                "மையத்தைக் கேளுங்கள்."
            ),
        },
        "Kisan Call Centre, Department of Agriculture and Farmers Welfare",
        "https://mkisan.gov.in",
        authority="official",
        keywords=(
            "fertiliser fertilizer urea dap pesticide spray disease pest seed variety sowing "
            "how to grow cultivation irrigation yield खाद उर्वरक कीटनाशक दवा रोग बीज बुवाई खेती "
            "कैसे करें सिंचाई पैदावार khad dawai beej kheti kaise kare खत बियाणे फवारणी लागवड "
            "সার বীজ কীটনাশক চাষ উரம் விதை பூச்சிக்கொல்லி சாகுபடி"
        ),
    ),
    Guide(
        "fpo", "fpo",
        {
            "en": (
                "A Farmer Producer Organisation (FPO) pools its members' produce, so it can "
                "grade, store and sell in bulk and bargain for a better price than one "
                "farmer selling alone."
            ),
            "hi": (
                "किसान उत्पादक संगठन (FPO) अपने सदस्यों की उपज इकट्ठा करता है, इसलिए वह छँटाई, "
                "भंडारण और थोक बिक्री कर पाता है और अकेले किसान की तुलना में बेहतर भाव पर मोलभाव "
                "कर सकता है।"
            ),
            "mr": (
                "शेतकरी उत्पादक कंपनी (FPO) आपल्या सभासदांचा माल एकत्र करते, त्यामुळे ती प्रतवारी, "
                "साठवण आणि घाऊक विक्री करू शकते आणि एकट्या शेतकऱ्यापेक्षा चांगल्या भावासाठी "
                "वाटाघाटी करू शकते."
            ),
            "bn": (
                "কৃষক উৎপাদক সংগঠন (FPO) সদস্যদের ফসল একসঙ্গে জড়ো করে, তাই সে বাছাই, মজুত ও "
                "পাইকারি বিক্রি করতে পারে এবং একা একজন চাষির চেয়ে ভালো দামের জন্য দরদাম করতে "
                "পারে।"
            ),
            "ta": (
                "உழவர் உற்பத்தியாளர் அமைப்பு (FPO) தன் உறுப்பினர்களின் விளைபொருளை ஒன்று "
                "சேர்க்கிறது; அதனால் தரம் பிரித்து, சேமித்து, மொத்தமாக விற்று, தனி விவசாயியை விட "
                "நல்ல விலைக்குப் பேரம் பேச முடிகிறது."
            ),
        },
        "Small Farmers' Agribusiness Consortium (SFAC)",
        keywords=(
            "fpo farmer producer organisation company group selling together cooperative "
            "benefit of joining एफपीओ किसान उत्पादक संगठन क्या है समूह में बेचना फायदा fpo kya hai "
            "शेतकरी उत्पादक कंपनी গোষ্ঠী করে বিক্রি কৃষক উৎপাদক সংগঠন உழவர் உற்பத்தியாளர் நிறுவனம்"
        ),
    ),
    # ------------------------------------------------------- what moves prices
    Guide(
        "export-policy", "policy",
        {
            "en": (
                "Government decisions move prices fast. An export ban or a minimum export "
                "price pulls the mandi price down; stock limits and sales from government "
                "stock cool a rising market. This matters most for onion, wheat, rice, sugar "
                "and pulses."
            ),
            "hi": (
                "सरकार के फ़ैसले भाव को तेज़ी से बदलते हैं। निर्यात पर रोक या न्यूनतम निर्यात मूल्य से "
                "मंडी भाव नीचे आता है; स्टॉक सीमा और सरकारी भंडार से बिक्री बढ़ते भाव को ठंडा करती "
                "है। इसका सबसे ज़्यादा असर प्याज, गेहूं, चावल, चीनी और दालों पर पड़ता है।"
            ),
            "mr": (
                "सरकारचे निर्णय भाव झपाट्याने बदलतात. निर्यातबंदी किंवा किमान निर्यात मूल्यामुळे मंडई "
                "भाव खाली येतो; साठा मर्यादा आणि सरकारी साठ्यातील विक्री वाढता भाव थंड करते. याचा "
                "सर्वाधिक परिणाम कांदा, गहू, तांदूळ, साखर आणि डाळींवर होतो."
            ),
            "bn": (
                "সরকারের সিদ্ধান্তে দাম দ্রুত বদলায়। রপ্তানি নিষেধাজ্ঞা বা ন্যূনতম রপ্তানি মূল্য মান্ডির "
                "দাম নামিয়ে দেয়; মজুত সীমা ও সরকারি ভাণ্ডার থেকে বিক্রি চড়া বাজারকে ঠান্ডা করে। "
                "এর প্রভাব সবচেয়ে বেশি পড়ে পেঁয়াজ, গম, চাল, চিনি ও ডালের ওপর।"
            ),
            "ta": (
                "அரசின் முடிவுகள் விலையை விரைவாக மாற்றும். ஏற்றுமதித் தடை அல்லது குறைந்தபட்ச "
                "ஏற்றுமதி விலை மண்டி விலையைக் குறைக்கும்; இருப்பு வரம்புகளும் அரசு கையிருப்பிலிருந்து "
                "விற்பனையும் உயரும் சந்தையைத் தணிக்கும். வெங்காயம், கோதுமை, அரிசி, சர்க்கரை, "
                "பருப்பு வகைகளில் இதன் தாக்கம் அதிகம்."
            ),
        },
        "Based on Directorate General of Foreign Trade and Department of Consumer Affairs orders",
        keywords=(
            "export ban minimum export price stock limit government policy effect on price "
            "import duty open market sale निर्यात बंदी निर्यात पर रोक स्टॉक सीमा सरकार के फैसले का "
            "भाव पर असर niryat band export ban se kya hoga निर्यातबंदी परिणाम রপ্তানি বন্ধ হলে "
            "দাম ஏற்றுமதித் தடை விலை பாதிப்பு"
        ),
    ),
    Guide(
        "weather-shocks", "weather",
        {
            "en": (
                "Heavy rain or a heat wave in a growing area can push up vegetable prices "
                "within days by disrupting harvest and transport; fine weather and a big "
                "crop pull them down."
            ),
            "hi": (
                "उत्पादक इलाके में तेज़ बारिश या लू से तुड़ाई और ढुलाई रुकती है और सब्ज़ियों के भाव "
                "कुछ ही दिनों में चढ़ सकते हैं; अच्छा मौसम और भरपूर फसल भाव को नीचे लाती है।"
            ),
            "mr": (
                "उत्पादक भागात मुसळधार पाऊस किंवा उष्णतेची लाट आल्यास तोडणी आणि वाहतूक खोळंबते "
                "आणि भाजीपाल्याचे भाव काही दिवसांतच चढू शकतात; चांगले हवामान आणि भरघोस पीक भाव "
                "खाली आणते."
            ),
            "bn": (
                "উৎপাদক এলাকায় ভারী বৃষ্টি বা তাপপ্রবাহ হলে ফসল তোলা ও পরিবহন ব্যাহত হয়, আর "
                "সবজির দাম কয়েক দিনেই চড়তে পারে; ভালো আবহাওয়া ও প্রচুর ফলন দাম নামিয়ে আনে।"
            ),
            "ta": (
                "விளையும் பகுதியில் கனமழை அல்லது வெப்ப அலை ஏற்பட்டால் அறுவடையும் "
                "போக்குவரத்தும் தடைபட்டு, காய்கறி விலை சில நாட்களிலேயே உயரலாம்; நல்ல வானிலையும் "
                "அதிக விளைச்சலும் விலையைக் குறைக்கும்."
            ),
        },
        "General market practice",
        keywords=(
            "rain flood heat wave effect on price weather damage crop supply does rain raise "
            "prices बारिश से भाव बढ़ेगा क्या बाढ़ लू मौसम का असर फसल खराब barish se bhav badhega "
            "kya पावसामुळे भाव वाढतो का বৃষ্টিতে দাম বাড়ে কি மழையால் விலை உயருமா"
        ),
    ),
)

GUIDE_BY_SLUG: dict[str, Guide] = {guide.slug: guide for guide in GUIDES}
