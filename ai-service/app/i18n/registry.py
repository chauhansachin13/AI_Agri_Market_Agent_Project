"""Language registry (Section 6.3, "Regional Language Expansion").

The report ships Hindi and English and identifies the gap plainly: over 60% of
target farmers speak Bhojpuri, Maithili, Bengali, Marathi or Tamil, and an
interface in formal Hindi alone excludes them.

Each language carries everything the pipeline needs to serve it end to end —
the script it is written in, the dialect markers that separate it from its
Devanagari neighbours, intent trigger words, and answer templates. Crop names
come from the commodity table (`app.nlp.crops`), which holds every crop's name
in every language in one row. Adding an eighth language means adding one
entry here and one column there.

Bhojpuri, Maithili, Marathi and Hindi all use Devanagari, so script detection
alone cannot separate them. That is what `markers` is for: high-frequency
function words that are diagnostic of one language and rare in the others.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..nlp.crops import labels_for

# Unicode block boundaries for the scripts in scope.
SCRIPT_RANGES: dict[str, tuple[str, str]] = {
    "devanagari": ("ऀ", "ॿ"),
    "bengali": ("ঀ", "৿"),
    "tamil": ("஀", "௿"),
    "latin": ("A", "z"),
}


@dataclass(frozen=True)
class LanguageSpec:
    code: str
    name: str            # endonym, shown in the language picker
    english_name: str
    script: str
    speech_tag: str      # BCP-47 tag for Web Speech recognition/synthesis
    markers: tuple[str, ...] = ()
    # Morphological signals as regexes, for languages whose diagnostic feature
    # is an inflection rather than a word. Bhojpuri's imperative ends in -ईं
    # (बेचीं, रुकीं, बताईं); enumerating every verb would be endless, and
    # missing them means a Bhojpuri farmer is silently answered in Hindi.
    marker_patterns: tuple[str, ...] = ()
    crop_names: dict[str, str] = field(default_factory=dict)
    intent_triggers: dict[str, tuple[str, ...]] = field(default_factory=dict)
    templates: dict[str, str] = field(default_factory=dict)
    # Set when the language has no dedicated answer templates and must borrow
    # another's — a documented, visible fallback rather than a silent one.
    template_fallback: str | None = None


# --------------------------------------------------------------------------- #
# English
# --------------------------------------------------------------------------- #
ENGLISH = LanguageSpec(
    code="en",
    name="English",
    english_name="English",
    script="latin",
    speech_tag="en-IN",
    markers=("what", "the", "price", "is", "how", "should"),
    intent_triggers={
        "price_query": ("price", "rate", "cost", "value"),
        "buyer_search": ("buyer", "buying", "purchase", "trader", "who is buying"),
        "sell_advice": ("should i sell", "sell now", "sell or wait", "hold"),
        "trend_analysis": ("trend", "rising", "falling", "last week", "forecast"),
    },
    templates={
        "price": (
            "{crop} is selling at about Rs {price} per quintal at {market} mandi in "
            "{district}, the best rate near {where} on {date}."
        ),
        "others": "Other nearby mandis: {listed}.",
        "sell": "Our advice is to sell now — {reason} (confidence {confidence} percent).",
        "wait": "Our advice is to wait — {reason} (confidence {confidence} percent).",
        "trend": (
            "The price has been {direction} over the past few weeks "
            "(7-day average Rs {ema7} against 30-day average Rs {ema30})."
        ),
        "forecast": (
            "Our model expects about Rs {value} per quintal in {horizon} days "
            "({change} percent), likely between Rs {lower} and Rs {upper}."
        ),
        "weather": "Weather note: {weather}",
        "buyers": "Buyers you can contact near {where}: {names}.",
        "none": "No mandi price was reported for {crop} near {where} for the latest arrival day.",
        "degraded": (
            "Note: the live government feed was not reachable, so these figures come from "
            "the offline reference dataset and should be confirmed at the mandi."
        ),
        # --- answers built from the knowledge base, and what to ask next.
        # A follow-up is "label|question": the label goes on a button, the
        # question is what tapping it sends.
        "msp_below": (
            "The best mandi rate near {where} is Rs {price} at {market}, which is Rs {gap} "
            "below the MSP."
        ),
        "msp_above": (
            "The best mandi rate near {where} is Rs {price} at {market}, which is Rs {gap} "
            "above the MSP."
        ),
        "msp_equal": (
            "The best mandi rate near {where} is Rs {price} at {market}, about the same as "
            "the MSP."
        ),
        "msp_where": (
            "MSP is paid at government purchase centres; private traders are not bound to "
            "pay it."
        ),
        "overview": "Best mandi rates near {where} today, per quintal: {listed}.",
        "clarify_crop": "Which crop do you want to know about? Name it, or pick one below.",
        "clarify_place": (
            "Which district are you in? Tell me and I will list the mandis and buyers near "
            "you."
        ),
        "help": (
            "I can tell you mandi prices, whether to sell or wait, price trends, buyers, "
            "MSP and how to store your crop. Try asking: “onion price in Nashik”."
        ),
        "fu_price": "Today's price|What is the price today?",
        "fu_sell": "Sell or wait?|Should I sell now or wait?",
        "fu_trend": "Price trend|What is the price trend?",
        "fu_buyers": "Who buys it?|Who is buying nearby?",
        "fu_msp": "MSP|What is the MSP?",
        "fu_season": "Best month to sell|Which month is the price highest?",
        "fu_storage": "How to store|How do I store it?",
        "weather_outlook": "Weather for {where}, next {days} days ({source}): rain likely on {wet} days, about {rain} mm in all; {low} to {high} °C.",
        "weather_dry": "Weather for {where}, next {days} days ({source}): little or no rain; {low} to {high} °C.",
        "weather_tomorrow": "Tomorrow: {rain} mm of rain, {low} to {high} °C.",
        "weather_heavy": "Heavy rain is likely on {heavy} of these days, which can hold up harvesting and transport and cut mandi arrivals.",
        "weather_wet": "Rain on {wet} days, about {rain} mm in all, can hold up harvesting and transport.",
        "weather_heat": "{hot} days may cross {limit} °C, when fruit and vegetables ripen and spoil faster.",
        "weather_live": "live forecast, Open-Meteo",
        "weather_typical": "usual weather for the season, not a live forecast",
        "fu_weather": "Weather this week|What will the weather be this week?",
        "rising": "rising",
        "falling": "falling",
        "steady": "steady",
    },
)

# --------------------------------------------------------------------------- #
# Hindi
# --------------------------------------------------------------------------- #
HINDI = LanguageSpec(
    code="hi",
    name="हिंदी",
    english_name="Hindi",
    script="devanagari",
    speech_tag="hi-IN",
    markers=("है", "क्या", "कितना", "मुझे", "मेरा", "कौन", "चाहिए", "रहा"),
    crop_names=labels_for("hi"),
    intent_triggers={
        "price_query": ("भाव", "रेट", "कीमत", "दाम", "मूल्य"),
        "buyer_search": ("खरीद", "खरीदार", "व्यापारी", "कौन खरीद"),
        "sell_advice": ("बेच", "बेचना", "बेचूं", "रुकूं", "सलाह"),
        "trend_analysis": ("बढ़ा", "घटा", "रुझान", "पिछले", "तेजी", "मंदी"),
    },
    templates={
        "price": (
            "{where} के पास {market} मंडी में {crop} का भाव लगभग {price} रुपये प्रति "
            "क्विंटल है। यह {date} का सबसे अच्छा रेट है।"
        ),
        "others": "आसपास की दूसरी मंडियाँ: {listed}।",
        "sell": "हमारी सलाह है कि अभी बेच दें। भरोसा {confidence} प्रतिशत।",
        "wait": "हमारी सलाह है कि अभी रुक जाएँ। भरोसा {confidence} प्रतिशत।",
        "trend": (
            "पिछले कुछ हफ़्तों में भाव {direction} (7 दिन का औसत {ema7} रुपये, "
            "30 दिन का औसत {ema30} रुपये)।"
        ),
        "forecast": (
            "हमारे अनुमान से {horizon} दिन में भाव लगभग {value} रुपये प्रति क्विंटल "
            "हो सकता है ({change} प्रतिशत), और यह {lower} से {upper} रुपये के बीच रहने "
            "की संभावना है।"
        ),
        "weather": "मौसम की बात: {weather}",
        "buyers": "{where} के पास खरीदार: {names}।",
        "none": "{where} के पास {crop} का कोई ताज़ा मंडी भाव नहीं मिला।",
        "degraded": (
            "ध्यान दें: सरकारी लाइव आँकड़े अभी नहीं मिल पाए, इसलिए ये भाव संदर्भ डेटा से हैं। "
            "मंडी जाकर एक बार पक्का कर लें।"
        ),
        "msp_below": (
            "{where} के पास सबसे अच्छा मंडी भाव {market} में {price} रुपये है, जो MSP से "
            "{gap} रुपये कम है।"
        ),
        "msp_above": (
            "{where} के पास सबसे अच्छा मंडी भाव {market} में {price} रुपये है, जो MSP से "
            "{gap} रुपये ज़्यादा है।"
        ),
        "msp_equal": (
            "{where} के पास सबसे अच्छा मंडी भाव {market} में {price} रुपये है, जो लगभग MSP "
            "के बराबर है।"
        ),
        "msp_where": (
            "MSP सरकारी खरीद केंद्रों पर मिलता है; निजी व्यापारी इसे देने को बाध्य नहीं "
            "हैं।"
        ),
        "overview": "{where} के पास आज के सबसे अच्छे मंडी भाव, प्रति क्विंटल: {listed}।",
        "clarify_crop": (
            "आप किस फसल के बारे में जानना चाहते हैं? फसल का नाम बताइए या नीचे से चुनिए।"
        ),
        "clarify_place": (
            "आप किस ज़िले में हैं? बताइए, तो मैं आपके पास की मंडियाँ और खरीदार बता दूँगा।"
        ),
        "help": (
            "मैं मंडी भाव, बेचें या रुकें, भाव का रुझान, खरीदार, एमएसपी और फसल रखने का "
            "तरीका बता सकता हूँ। जैसे पूछिए: “नासिक में प्याज का भाव”।"
        ),
        "fu_price": "आज का भाव|आज का भाव क्या है?",
        "fu_sell": "बेचूं या रुकूं?|अभी बेचूं या रुकूं?",
        "fu_trend": "भाव का रुझान|भाव का रुझान क्या है?",
        "fu_buyers": "खरीदार कौन?|आसपास कौन खरीद रहा है?",
        "fu_msp": "एमएसपी|एमएसपी क्या है?",
        "fu_season": "किस महीने ऊँचा भाव?|किस महीने भाव सबसे ज्यादा रहता है?",
        "fu_storage": "कैसे रखें?|इसे कैसे रखें?",
        "weather_outlook": "{where} में अगले {days} दिन का मौसम ({source}): {wet} दिन बारिश की संभावना, कुल लगभग {rain} मिमी; तापमान {low} से {high} डिग्री।",
        "weather_dry": "{where} में अगले {days} दिन का मौसम ({source}): बारिश बहुत कम या नहीं; तापमान {low} से {high} डिग्री।",
        "weather_tomorrow": "कल: {rain} मिमी बारिश, तापमान {low} से {high} डिग्री।",
        "weather_heavy": "इनमें से {heavy} दिन भारी बारिश हो सकती है, जिससे कटाई और ढुलाई रुक सकती है और मंडी में आवक घट सकती है।",
        "weather_wet": "{wet} दिन बारिश, कुल लगभग {rain} मिमी, कटाई और ढुलाई रोक सकती है।",
        "weather_heat": "{hot} दिन तापमान {limit} डिग्री से ऊपर जा सकता है; ऐसे में फल-सब्ज़ी जल्दी पकती और खराब होती हैं।",
        "weather_live": "लाइव पूर्वानुमान, Open-Meteo",
        "weather_typical": "इस मौसम का सामान्य हाल, लाइव पूर्वानुमान नहीं",
        "fu_weather": "इस हफ्ते का मौसम|इस हफ्ते मौसम कैसा रहेगा?",
        "rising": "बढ़ रहा है", "falling": "घट रहा है", "steady": "एक जैसा है",
    },
)

# --------------------------------------------------------------------------- #
# Bhojpuri
# --------------------------------------------------------------------------- #
BHOJPURI = LanguageSpec(
    code="bho",
    name="भोजपुरी",
    english_name="Bhojpuri",
    script="devanagari",
    # "बा"/"बाटे" (is), "रउआ" (you), "केतना" (how much) are the classic
    # Bhojpuri copula and pronouns; none of them occur in standard Hindi.
    speech_tag="hi-IN",
    markers=("बा", "बाटे", "बाड़", "रउआ", "केतना", "कवन", "हमनी", "देब", "करीं", "बानी",
             "हमार", "हमरा", "तोहार", "रउरा", "होई", "जाई", "चलत", "भइल", "गइल", "कइसे",
             "काहे", "नइखे", "बिया",
             # The habitual -ेला verb (रहेला "stays", बिकेला "sells"), listed
             # rather than matched: Hindi मेला, केला, अकेला and करेला end alike.
             "रहेला", "रहेली", "होला", "होखेला", "मिलेला", "बिकेला", "लागेला", "आवेला", "जाला",
             "चलेला", "बढ़ेला", "घटेला", "गिरेला", "चढ़ेला", "ऊँच", "जादे",
             # The question tag "…कि ना?" ("or not?"); Hindi says "कि नहीं".
             # Also अउरी ("more"), केहू ("anyone") and the -ीं of चाहीं.
             "कि ना", "अउरी", "केहू", "चाहीं", "अबहीं", "रउवा"),
    # The -ईं imperative (बेचीं, रुकीं, बताईं) and the -त बा progressive, both
    # absent from standard Hindi. `\b` is unreliable straight after a Devanagari
    # combining mark, so the word end is asserted explicitly. The negative
    # lookbehind on ह keeps the very common Hindi नहीं / कहीं / यहीं out.
    # The imperative ending is spelled with either the matra (बेचीं, रुकीं)
    # or the independent vowel (बताईं, आईं); matching only the first missed
    # a whole class of ordinary Bhojpuri requests.
    # बाड़ / बाड़न / बाड़े are forms of the Bhojpuri copula, which whole-word
    # marker matching would otherwise only see in the bare form.
    marker_patterns=(r"(?<!ह)[ीई]ं(?=[\s?।,.]|$)", r"त\s+ब[ाइ]",
                     r"(?:^|\s)बाड़(?:न|े|ी|ू)?(?=[\s?,.।!]|$)"),
    crop_names=labels_for("bho"),
    intent_triggers={
        "price_query": ("भाव", "रेट", "दाम", "केतना"),
        "buyer_search": ("खरीद", "कीनत", "बेपारी", "कवन कीन"),
        "sell_advice": ("बेच", "बेचीं", "रुकीं", "सलाह"),
        "trend_analysis": ("बढ़ल", "घटल", "पिछला", "तेजी"),
    },
    templates={
        "price": (
            "{where} के लगे {market} मंडी में {crop} के भाव करीब {price} रुपिया प्रति "
            "क्विंटल बा। ई {date} के सबसे बढ़िया रेट बा।"
        ),
        "others": "आसपास के दूसर मंडी: {listed}।",
        "sell": "हमनी के सलाह बा कि अभहीं बेच दीं। भरोसा {confidence} प्रतिशत।",
        "wait": "हमनी के सलाह बा कि अभहीं रुक जाईं। भरोसा {confidence} प्रतिशत।",
        "trend": (
            "पिछला कुछ हफ्ता में भाव {direction} (7 दिन के औसत {ema7} रुपिया, "
            "30 दिन के औसत {ema30} रुपिया)।"
        ),
        "forecast": (
            "हमनी के अनुमान बा कि {horizon} दिन में भाव करीब {value} रुपिया प्रति "
            "क्विंटल हो सकेला ({change} प्रतिशत)।"
        ),
        "weather": "मौसम के बात: {weather}",
        "buyers": "{where} के लगे खरीददार: {names}।",
        "none": "{where} के लगे {crop} के कवनो ताजा भाव ना मिलल।",
        "degraded": (
            "ध्यान दीं: सरकारी लाइव आँकड़ा अभहीं ना मिल पावल, त ई भाव संदर्भ डेटा से बा। "
            "मंडी जाके एक बेर पक्का कर लीं।"
        ),
        "msp_below": (
            "{where} के लगे सबसे बढ़िया मंडी भाव {market} में {price} रुपिया बा, जवन MSP से "
            "{gap} रुपिया कम बा।"
        ),
        "msp_above": (
            "{where} के लगे सबसे बढ़िया मंडी भाव {market} में {price} रुपिया बा, जवन MSP से "
            "{gap} रुपिया जादे बा।"
        ),
        "msp_equal": (
            "{where} के लगे सबसे बढ़िया मंडी भाव {market} में {price} रुपिया बा, जवन लगभग "
            "MSP के बराबर बा।"
        ),
        "msp_where": (
            "MSP सरकारी खरीद केंद्र पर मिलेला; निजी व्यापारी एकरा के देवे खातिर बाध्य नइखन।"
        ),
        "overview": "{where} के लगे आज के सबसे बढ़िया मंडी भाव, प्रति क्विंटल: {listed}।",
        "clarify_crop": (
            "रउआ कवन फसल के बारे में जानल चाहत बानी? फसल के नाम बताईं भा नीचे से चुनीं।"
        ),
        "clarify_place": "रउआ कवन जिला में बानी? बताईं, त हम रउआ लगे के मंडी आ खरीददार बता देब।",
        "help": (
            "हम मंडी भाव, बेचीं कि रुकीं, भाव के रुझान, खरीददार, एमएसपी आ फसल रखे के तरीका "
            "बता सकीले। जइसे पूछीं: “पटना में आलू के भाव”।"
        ),
        "fu_price": "आज के भाव|आज के भाव का बा?",
        "fu_sell": "बेचीं कि रुकीं?|अभी बेचीं कि रुकीं?",
        "fu_trend": "भाव के रुझान|भाव के रुझान का बा?",
        "fu_buyers": "के खरीदी?|आसपास के खरीदत बा?",
        "fu_msp": "एमएसपी|एमएसपी केतना बा?",
        "fu_season": "कवन महीना ऊँच भाव?|कवन महीना में भाव सबसे जादे रहेला?",
        "fu_storage": "कइसे रखीं?|एकरा के कइसे रखीं कि खराब ना होखे?",
        "weather_outlook": "{where} में अगिला {days} दिन के मौसम ({source}): {wet} दिन बरखा के आसार बा, कुल करीब {rain} मिमी; तापमान {low} से {high} डिग्री।",
        "weather_dry": "{where} में अगिला {days} दिन के मौसम ({source}): बरखा बहुत कम भा ना; तापमान {low} से {high} डिग्री।",
        "weather_tomorrow": "काल्ह: {rain} मिमी बरखा, तापमान {low} से {high} डिग्री।",
        "weather_heavy": "एह में {heavy} दिन भारी बरखा हो सकेला, जवना से कटाई आ ढुलाई रुक सकेला आ मंडी में आवक घट सकेला।",
        "weather_wet": "{wet} दिन बरखा, कुल करीब {rain} मिमी, कटाई आ ढुलाई रोक सकेला।",
        "weather_heat": "{hot} दिन तापमान {limit} डिग्री से ऊपर जा सकेला; अइसन में फल-सब्जी जल्दी पाकेला आ खराब होला।",
        "weather_live": "लाइव पूर्वानुमान, Open-Meteo",
        "weather_typical": "एह मौसम के सामान्य हाल, लाइव पूर्वानुमान ना",
        "fu_weather": "एह हफ्ता के मौसम|एह हफ्ता मौसम कइसन रही?",
        "rising": "बढ़त बा", "falling": "घटत बा", "steady": "एके नियर बा",
    },
)

# --------------------------------------------------------------------------- #
# Maithili
# --------------------------------------------------------------------------- #
MAITHILI = LanguageSpec(
    code="mai",
    name="मैथिली",
    english_name="Maithili",
    script="devanagari",
    speech_tag="hi-IN",
    markers=(
        "अछि", "छैक", "कतेक", "अहाँ", "हमर", "कोना", "गेल", "रहल अछि", "भेटल",
        # The -ब verbal form (बेचब "will sell", रुकब "will wait") is distinctly
        # Maithili. These are listed rather than matched by a `-ब$` regex,
        # because common Hindi words end the same way — खराब, जवाब, मतलब —
        # and a broad pattern would misread ordinary Hindi as Maithili.
        "बेचब", "रुकब", "करब", "देब", "कहब", "लेब", "रखब", "बुझब", "जायब", "आयब",
        # The honorific copula and the -ू subjunctive (बेचू, रुकू).
        "छथि", "छै", "छी", "बेचू", "रुकू", "कतय", "कियो", "किनत",
        # Maithili negation and "now": नहि and एखन, where Hindi has नहीं and अभी.
        "नहि", "एखन", "रोकब",
    ),
    marker_patterns=(r"\S+ैत\s+अछि", r"\bक[ऽ]\s",),
    crop_names=labels_for("mai"),
    intent_triggers={
        "price_query": ("भाव", "रेट", "दाम", "कतेक"),
        "buyer_search": ("किनैत", "खरीद", "बेपारी"),
        "sell_advice": ("बेच", "बेचब", "रुकब", "सलाह"),
        "trend_analysis": ("बढ़ल", "घटल", "पछिला"),
    },
    templates={
        "price": (
            "{where} लग {market} मंडी मे {crop} के भाव लगभग {price} टाका प्रति क्विंटल "
            "अछि। ई {date} के सभ सँ नीक रेट अछि।"
        ),
        "others": "आसपास के दोसर मंडी: {listed}।",
        "sell": "हमर सलाह अछि जे आब बेच दिअ। भरोसा {confidence} प्रतिशत।",
        "wait": "हमर सलाह अछि जे आब रुकि जाउ। भरोसा {confidence} प्रतिशत।",
        "trend": (
            "पछिला किछु सप्ताह मे भाव {direction} (7 दिन के औसत {ema7}, "
            "30 दिन के औसत {ema30})।"
        ),
        "forecast": (
            "हमर अनुमान अछि जे {horizon} दिन मे भाव लगभग {value} टाका प्रति क्विंटल "
            "भऽ सकैत अछि ({change} प्रतिशत)।"
        ),
        "weather": "मौसम के बात: {weather}",
        "buyers": "{where} लग किनैत बला: {names}।",
        "none": "{where} लग {crop} के कोनो ताजा भाव नहि भेटल।",
        "degraded": (
            "ध्यान दिअ: सरकारी लाइव आँकड़ा नहि भेटल, तेँ ई भाव संदर्भ डेटा सँ अछि। "
            "मंडी जा कऽ एक बेर पक्का कऽ लिअ।"
        ),
        "msp_below": (
            "{where} लग सभ सँ नीक मंडी भाव {market} मे {price} टाका अछि, जे MSP सँ {gap} "
            "टाका कम अछि।"
        ),
        "msp_above": (
            "{where} लग सभ सँ नीक मंडी भाव {market} मे {price} टाका अछि, जे MSP सँ {gap} "
            "टाका बेसी अछि।"
        ),
        "msp_equal": (
            "{where} लग सभ सँ नीक मंडी भाव {market} मे {price} टाका अछि, जे लगभग MSP के "
            "बराबर अछि।"
        ),
        "msp_where": (
            "MSP सरकारी खरीद केंद्र पर भेटैत अछि; निजी व्यापारी एकरा देबाक लेल बाध्य नहि "
            "छथि।"
        ),
        "overview": "{where} लग आइ के सभ सँ नीक मंडी भाव, प्रति क्विंटल: {listed}।",
        "clarify_crop": "अहाँ कोन फसलक बारे मे जानऽ चाहैत छी? फसलक नाम बताउ वा नीचाँ सँ चुनू।",
        "clarify_place": "अहाँ कोन जिला मे छी? बताउ, त हम अहाँक लग के मंडी आ किनैत बला बता देब।",
        "help": (
            "हम मंडी भाव, बेचू कि रुकू, भावक रुझान, किनैत बला, एमएसपी आ फसल राखबाक तरीका "
            "बता सकैत छी। जेना पुछू: “दरभंगा मे धान के भाव”।"
        ),
        "fu_price": "आइ के भाव|आइ के भाव की अछि?",
        "fu_sell": "बेचू कि रुकू?|एखन बेचू कि रुकू?",
        "fu_trend": "भावक रुझान|भावक रुझान की अछि?",
        "fu_buyers": "के किनत?|आसपास के किनैत अछि?",
        "fu_msp": "एमएसपी|एमएसपी कतेक अछि?",
        "fu_season": "कोन महीना ऊँच भाव?|कोन महीना मे भाव सबसँ बेसी रहैत अछि?",
        "fu_storage": "कोना राखी?|एकरा कोना राखी जे खराब नहि हो?",
        "weather_outlook": "{where} मे अगिला {days} दिनक मौसम ({source}): {wet} दिन बरखाक संभावना, कुल लगभग {rain} मिमी; तापमान {low} सँ {high} डिग्री।",
        "weather_dry": "{where} मे अगिला {days} दिनक मौसम ({source}): बरखा बहुत कम वा नहि; तापमान {low} सँ {high} डिग्री।",
        "weather_tomorrow": "काल्हि: {rain} मिमी बरखा, तापमान {low} सँ {high} डिग्री।",
        "weather_heavy": "एहि मे {heavy} दिन भारी बरखा भ' सकैत अछि, जाहि सँ कटनी आ ढुलाई रुकि सकैत अछि आ मंडी मे आवक घटि सकैत अछि।",
        "weather_wet": "{wet} दिन बरखा, कुल लगभग {rain} मिमी, कटनी आ ढुलाई रोकि सकैत अछि।",
        "weather_heat": "{hot} दिन तापमान {limit} डिग्री सँ ऊपर जा सकैत अछि; एहन मे फल-तरकारी जल्दी पकैत आ खराब होइत अछि।",
        "weather_live": "लाइव पूर्वानुमान, Open-Meteo",
        "weather_typical": "एहि मौसमक सामान्य हाल, लाइव पूर्वानुमान नहि",
        "fu_weather": "एहि सप्ताहक मौसम|एहि सप्ताह मौसम केहन रहत?",
        "rising": "बढ़ि रहल अछि", "falling": "घटि रहल अछि", "steady": "एक्के रंग अछि",
    },
)

# --------------------------------------------------------------------------- #
# Marathi
# --------------------------------------------------------------------------- #
MARATHI = LanguageSpec(
    code="mr",
    name="मराठी",
    english_name="Marathi",
    script="devanagari",
    speech_tag="mr-IN",
    markers=(
        "आहे", "आहेत", "आणि", "मध्ये", "नाही", "किती", "कसा", "मला", "पाहिजे",
        # Imperatives, past tense and the genitive endings that carry most
        # Marathi questions; "आहे" alone misses "किंमत सांगा" and "भाव वाढला का".
        "सांगा", "किंमत", "करावी", "वाढला", "घसरला", "मागील", "आता", "मी",
        "विकू", "थांबू", "विक्री", "खरेदी", "चा भाव", "ची किंमत", "कुठे",
        "काय", "कोण", "झाले", "झाला", "झाली", "मिळतो", "मिळतोय", "मिळेल", "घेतो",
        "घेतात", "करतो", "विकायचा", "ठेवू", "साठवून", "चालू", "कधी", "वाढणार",
        "पडले", "विकावा", "थांबावे", "कशी", "कसे", "जास्त",
        # Crop names Hindi does not use: "अहमदनगरला कांदा भाव" has no Marathi
        # function word, but कांदा (onion) and the fused -ला settle it.
        "कांदा", "कांद्या", "गहू", "गव्हा", "हरभरा", "हरभऱ्या", "बटाटा", "बटाट्या", "वांगी",
        "कापूस", "कापसा", "भुईमूग", "डाळिंब", "द्राक्षे", "मिरची", "कोथिंबीर", "शेवगा",
        "मका", "मक्या", "ज्वारी", "भेंडी", "पडवळ", "कारली", "काकडी", "टरबूज",
    ),
    # Case endings fused to the noun, which Hindi does not have: the genitive
    # -चा/-ची/-चे (कांद्याचा, डाळिंबाचा), the dative plural -ांना (द्राक्षांना),
    # the locative -्यात/-ात (पुण्यात, नागपुरात) and a fused -मध्ये. The letter
    # ळ is everyday Marathi and almost absent from Hindi.
    marker_patterns=(
        # At least two letters before the ending, so Hindi नीचे, ऊंचे and बेचे
        # (one letter plus a vowel sign) are not read as Marathi genitives.
        r"\S{2,}[ािीुूेैोौंन]च(?:ा|ी|े|्या)(?=[\s?,.।!]|$)",
        r"ांना(?=[\s?,.।!]|$)",
        r"(?:्या|ुरा)त(?=[\s?,.।!]|$)",
        r"\S+मध्ये(?=[\s?,.।!]|$)",
        r"ळ",
        # "should be done" (करायची, टिकवायचे), "for" (विकण्यासाठी), and the
        # Marathi word for the support price.
        r"\S+ायच(?:ा|ी|े)(?=[\s?,.।!]|$)",
        r"\S+साठी(?=[\s?,.।!]|$)",
        r"हमीभाव",
    ),
    crop_names=labels_for("mr"),
    intent_triggers={
        "price_query": ("भाव", "दर", "किंमत", "किती"),
        "buyer_search": ("खरेदी", "खरेदीदार", "व्यापारी", "कोण घेत"),
        "sell_advice": ("विकू", "विक्री", "थांबू", "सल्ला"),
        "trend_analysis": ("वाढला", "घसरला", "मागील", "कल"),
    },
    templates={
        # Phrased with a dash rather than "{crop} चा", because Marathi would
        # require the oblique form of the crop name there (कांदा -> कांद्याचा)
        # and the registry stores citation forms.
        "price": (
            "{where} जवळ {market} मंडईत {crop} — भाव अंदाजे {price} रुपये प्रति "
            "क्विंटल आहे. हा {date} चा सर्वोत्तम दर आहे."
        ),
        "others": "जवळच्या इतर मंडया: {listed}.",
        "sell": "आमचा सल्ला आहे की आत्ता विकून टाका. खात्री {confidence} टक्के.",
        "wait": "आमचा सल्ला आहे की आत्ता थांबा. खात्री {confidence} टक्के.",
        "trend": (
            "गेल्या काही आठवड्यांत भाव {direction} (7 दिवसांची सरासरी {ema7} रुपये, "
            "30 दिवसांची सरासरी {ema30} रुपये)."
        ),
        "forecast": (
            "आमच्या अंदाजानुसार {horizon} दिवसांत भाव सुमारे {value} रुपये प्रति "
            "क्विंटल होऊ शकतो ({change} टक्के)."
        ),
        "weather": "हवामानाची नोंद: {weather}",
        "buyers": "{where} जवळचे खरेदीदार: {names}.",
        "none": "{where} जवळ {crop} चा ताजा मंडई भाव मिळाला नाही.",
        "degraded": (
            "लक्षात घ्या: सरकारी थेट आकडेवारी मिळाली नाही, त्यामुळे हे दर संदर्भ "
            "डेटावरून आहेत. मंडईत जाऊन एकदा खात्री करून घ्या."
        ),
        "msp_below": (
            "{where} जवळ सर्वात चांगला मंडई भाव {market} येथे {price} रुपये आहे, जो "
            "हमीभावापेक्षा {gap} रुपयांनी कमी आहे."
        ),
        "msp_above": (
            "{where} जवळ सर्वात चांगला मंडई भाव {market} येथे {price} रुपये आहे, जो "
            "हमीभावापेक्षा {gap} रुपयांनी जास्त आहे."
        ),
        "msp_equal": (
            "{where} जवळ सर्वात चांगला मंडई भाव {market} येथे {price} रुपये आहे, जो जवळपास "
            "हमीभावाइतकाच आहे."
        ),
        "msp_where": (
            "हमीभाव सरकारी खरेदी केंद्रांवर मिळतो; खासगी व्यापाऱ्यांवर तो देण्याचे बंधन "
            "नाही."
        ),
        "overview": "{where} जवळ आजचे सर्वोत्तम मंडई भाव, प्रति क्विंटल: {listed}.",
        "clarify_crop": (
            "तुम्हाला कोणत्या पिकाची माहिती हवी आहे? पिकाचे नाव सांगा किंवा खालीलपैकी "
            "निवडा."
        ),
        "clarify_place": (
            "तुम्ही कोणत्या जिल्ह्यात आहात? सांगा, म्हणजे मी तुमच्या जवळच्या मंडया आणि "
            "खरेदीदार सांगेन."
        ),
        "help": (
            "मी मंडई भाव, विकावे की थांबावे, भावाचा कल, खरेदीदार, हमीभाव आणि पीक साठवण्याची "
            "पद्धत सांगू शकतो. उदाहरणार्थ विचारा: “नाशिकमध्ये कांद्याचा भाव”."
        ),
        "fu_price": "आजचा भाव|आजचा भाव काय आहे?",
        "fu_sell": "विकू की थांबू?|आता विकू की थांबू?",
        "fu_trend": "भावाचा कल|भाव वाढत आहे की कमी होत आहे?",
        "fu_buyers": "खरेदीदार कोण?|जवळपास कोण खरेदी करत आहे?",
        "fu_msp": "हमीभाव|हमीभाव किती आहे?",
        "fu_season": "कोणत्या महिन्यात जास्त भाव?|कोणत्या महिन्यात भाव सर्वात जास्त असतो?",
        "fu_storage": "कसे साठवावे?|हे कसे साठवावे?",
        "weather_outlook": "{where} येथे पुढील {days} दिवसांचे हवामान ({source}): {wet} दिवस पावसाची शक्यता, एकूण सुमारे {rain} मिमी; तापमान {low} ते {high} अंश.",
        "weather_dry": "{where} येथे पुढील {days} दिवसांचे हवामान ({source}): पाऊस फारसा नाही; तापमान {low} ते {high} अंश.",
        "weather_tomorrow": "उद्या: {rain} मिमी पाऊस, तापमान {low} ते {high} अंश.",
        "weather_heavy": "यापैकी {heavy} दिवस मुसळधार पाऊस होऊ शकतो, त्यामुळे काढणी व वाहतूक अडू शकते आणि बाजारातील आवक घटू शकते.",
        "weather_wet": "{wet} दिवस पाऊस, एकूण सुमारे {rain} मिमी, काढणी व वाहतूक अडवू शकतो.",
        "weather_heat": "{hot} दिवस तापमान {limit} अंशांच्या वर जाऊ शकते; अशा वेळी फळे-भाज्या लवकर पिकतात आणि खराब होतात.",
        "weather_live": "थेट अंदाज, Open-Meteo",
        "weather_typical": "या हंगामातील नेहमीचे हवामान, थेट अंदाज नाही",
        "fu_weather": "या आठवड्याचे हवामान|या आठवड्यात हवामान कसे राहील?",
        "rising": "वाढत आहे", "falling": "घसरत आहे", "steady": "स्थिर आहे",
    },
)

# --------------------------------------------------------------------------- #
# Bengali
# --------------------------------------------------------------------------- #
BENGALI = LanguageSpec(
    code="bn",
    name="বাংলা",
    english_name="Bengali",
    script="bengali",
    speech_tag="bn-IN",
    markers=("কত", "কি", "আছে", "আমার", "কে", "উচিত", "দাম"),
    crop_names=labels_for("bn"),
    intent_triggers={
        "price_query": ("দাম", "দর", "মূল্য", "কত"),
        "buyer_search": ("ক্রেতা", "কিনছে", "ব্যবসায়ী"),
        "sell_advice": ("বিক্রি", "বেচব", "অপেক্ষা", "পরামর্শ"),
        "trend_analysis": ("বেড়েছে", "কমেছে", "গত সপ্তাহে", "প্রবণতা"),
    },
    templates={
        "price": (
            "{where} এর কাছে {market} মান্ডিতে {crop} এর দাম প্রায় {price} টাকা প্রতি "
            "কুইন্টাল। এটি {date} তারিখের সেরা দর।"
        ),
        "others": "কাছাকাছি অন্যান্য মান্ডি: {listed}।",
        "sell": "আমাদের পরামর্শ এখনই বিক্রি করে দিন। আস্থা {confidence} শতাংশ।",
        "wait": "আমাদের পরামর্শ এখন অপেক্ষা করুন। আস্থা {confidence} শতাংশ।",
        "trend": (
            "গত কয়েক সপ্তাহে দাম {direction} (৭ দিনের গড় {ema7} টাকা, "
            "৩০ দিনের গড় {ema30} টাকা)।"
        ),
        "forecast": (
            "আমাদের অনুমান অনুযায়ী {horizon} দিনে দাম প্রায় {value} টাকা প্রতি "
            "কুইন্টাল হতে পারে ({change} শতাংশ)।"
        ),
        "weather": "আবহাওয়ার কথা: {weather}",
        "buyers": "{where} এর কাছে ক্রেতা: {names}।",
        "none": "{where} এর কাছে {crop} এর কোনো সাম্প্রতিক দাম পাওয়া যায়নি।",
        "degraded": (
            "লক্ষ্য করুন: সরকারি সরাসরি তথ্য পাওয়া যায়নি, তাই এই দরগুলি রেফারেন্স "
            "ডেটা থেকে। মান্ডিতে গিয়ে একবার যাচাই করে নিন।"
        ),
        "msp_below": (
            "{where} এর কাছে সবচেয়ে ভালো মান্ডি দর {market}-এ {price} টাকা, যা MSP-র চেয়ে "
            "{gap} টাকা কম।"
        ),
        "msp_above": (
            "{where} এর কাছে সবচেয়ে ভালো মান্ডি দর {market}-এ {price} টাকা, যা MSP-র চেয়ে "
            "{gap} টাকা বেশি।"
        ),
        "msp_equal": (
            "{where} এর কাছে সবচেয়ে ভালো মান্ডি দর {market}-এ {price} টাকা, যা প্রায় "
            "MSP-র সমান।"
        ),
        "msp_where": "MSP পাওয়া যায় সরকারি ক্রয়কেন্দ্রে; বেসরকারি ব্যবসায়ীরা তা দিতে বাধ্য নন।",
        "overview": "{where} এর কাছে আজকের সেরা মান্ডি দর, প্রতি কুইন্টাল: {listed}।",
        "clarify_crop": "আপনি কোন ফসলের কথা জানতে চান? ফসলের নাম বলুন বা নিচ থেকে বেছে নিন।",
        "clarify_place": "আপনি কোন জেলায় আছেন? জানালে আপনার কাছের মান্ডি ও ক্রেতাদের কথা বলে দেব।",
        "help": (
            "আমি মান্ডির দাম, বিক্রি করবেন না অপেক্ষা করবেন, দামের প্রবণতা, ক্রেতা, এমএসপি "
            "আর ফসল মজুতের উপায় জানাতে পারি। যেমন জিজ্ঞাসা করুন: “কলকাতায় আলুর দাম”।"
        ),
        "fu_price": "আজকের দাম|আজকের দাম কত?",
        "fu_sell": "বেচব না রাখব?|এখন বিক্রি করব না রেখে দেব?",
        "fu_trend": "দামের প্রবণতা|দামের প্রবণতা কী?",
        "fu_buyers": "কে কিনবে?|কাছাকাছি কে কিনছে?",
        "fu_msp": "এমএসপি|এমএসপি কত?",
        "fu_season": "কোন মাসে দাম বেশি?|কোন মাসে দাম সবচেয়ে বেশি থাকে?",
        "fu_storage": "কীভাবে রাখব?|এটা কীভাবে রাখব?",
        "weather_outlook": "{where}-এ আগামী {days} দিনের আবহাওয়া ({source}): {wet} দিন বৃষ্টির সম্ভাবনা, মোট প্রায় {rain} মিমি; তাপমাত্রা {low} থেকে {high} ডিগ্রি।",
        "weather_dry": "{where}-এ আগামী {days} দিনের আবহাওয়া ({source}): বৃষ্টি খুব কম বা নেই; তাপমাত্রা {low} থেকে {high} ডিগ্রি।",
        "weather_tomorrow": "আগামীকাল: {rain} মিমি বৃষ্টি, তাপমাত্রা {low} থেকে {high} ডিগ্রি।",
        "weather_heavy": "এর মধ্যে {heavy} দিন ভারী বৃষ্টি হতে পারে, তাতে ফসল কাটা ও পরিবহন আটকে যেতে পারে এবং মান্ডিতে জোগান কমতে পারে।",
        "weather_wet": "{wet} দিন বৃষ্টি, মোট প্রায় {rain} মিমি, ফসল কাটা ও পরিবহন আটকাতে পারে।",
        "weather_heat": "{hot} দিন তাপমাত্রা {limit} ডিগ্রির উপরে যেতে পারে; তখন ফল-সবজি তাড়াতাড়ি পাকে ও নষ্ট হয়।",
        "weather_live": "সরাসরি পূর্বাভাস, Open-Meteo",
        "weather_typical": "এই মরসুমের সাধারণ আবহাওয়া, সরাসরি পূর্বাভাস নয়",
        "fu_weather": "এই সপ্তাহের আবহাওয়া|এই সপ্তাহে আবহাওয়া কেমন থাকবে?",
        "rising": "বাড়ছে", "falling": "কমছে", "steady": "একই রকম",
    },
)

# --------------------------------------------------------------------------- #
# Tamil
# --------------------------------------------------------------------------- #
TAMIL = LanguageSpec(
    code="ta",
    name="தமிழ்",
    english_name="Tamil",
    script="tamil",
    speech_tag="ta-IN",
    markers=("என்ன", "எவ்வளவு", "விலை", "நான்", "யார்", "வேண்டும்"),
    crop_names=labels_for("ta"),
    intent_triggers={
        "price_query": ("விலை", "ரேட்", "எவ்வளவு"),
        "buyer_search": ("வாங்குபவர்", "வாங்குகிறார்", "வியாபாரி"),
        "sell_advice": ("விற்க", "விற்பனை", "காத்திரு", "ஆலோசனை"),
        "trend_analysis": ("உயர்ந்த", "குறைந்த", "கடந்த வாரம்", "போக்கு"),
    },
    templates={
        "price": (
            "{where} அருகே {market} மண்டியில் {crop} விலை ஒரு குவிண்டாலுக்கு சுமார் "
            "{price} ரூபாய். இது {date} அன்றைய சிறந்த விலை."
        ),
        "others": "அருகிலுள்ள மற்ற மண்டிகள்: {listed}.",
        "sell": "எங்கள் ஆலோசனை: இப்போதே விற்றுவிடுங்கள். நம்பிக்கை {confidence} சதவீதம்.",
        "wait": "எங்கள் ஆலோசனை: இப்போது காத்திருங்கள். நம்பிக்கை {confidence} சதவீதம்.",
        "trend": (
            "கடந்த சில வாரங்களில் விலை {direction} (7 நாள் சராசரி {ema7} ரூபாய், "
            "30 நாள் சராசரி {ema30} ரூபாய்)."
        ),
        "forecast": (
            "எங்கள் மதிப்பீட்டின்படி {horizon} நாட்களில் விலை சுமார் {value} ரூபாய் "
            "ஆகலாம் ({change} சதவீதம்)."
        ),
        "weather": "வானிலை குறிப்பு: {weather}",
        "buyers": "{where} அருகே வாங்குபவர்கள்: {names}.",
        "none": "{where} அருகே {crop} விலை எதுவும் கிடைக்கவில்லை.",
        "degraded": (
            "கவனிக்கவும்: அரசு நேரடி தரவு கிடைக்கவில்லை, எனவே இந்த விலைகள் குறிப்பு "
            "தரவிலிருந்து. மண்டிக்குச் சென்று ஒருமுறை உறுதி செய்யுங்கள்."
        ),
        "msp_below": (
            "{where} அருகே சிறந்த மண்டி விலை {market} மண்டியில் {price} ரூபாய்; இது MSP-ஐ "
            "விட {gap} ரூபாய் குறைவு."
        ),
        "msp_above": (
            "{where} அருகே சிறந்த மண்டி விலை {market} மண்டியில் {price} ரூபாய்; இது MSP-ஐ "
            "விட {gap} ரூபாய் அதிகம்."
        ),
        "msp_equal": (
            "{where} அருகே சிறந்த மண்டி விலை {market} மண்டியில் {price} ரூபாய்; இது "
            "ஏறக்குறைய MSP-க்கு சமம்."
        ),
        "msp_where": (
            "MSP அரசு கொள்முதல் நிலையங்களில் கிடைக்கும்; தனியார் வியாபாரிகள் அதைத் தர "
            "வேண்டிய கட்டாயம் இல்லை."
        ),
        "overview": "{where} அருகே இன்றைய சிறந்த மண்டி விலைகள், குவிண்டாலுக்கு: {listed}.",
        "clarify_crop": (
            "எந்தப் பயிரைப் பற்றி அறிய விரும்புகிறீர்கள்? பயிரின் பெயரைச் சொல்லுங்கள் "
            "அல்லது கீழே தேர்ந்தெடுங்கள்."
        ),
        "clarify_place": (
            "நீங்கள் எந்த மாவட்டத்தில் இருக்கிறீர்கள்? சொன்னால் உங்கள் அருகிலுள்ள "
            "மண்டிகளையும் வாங்குபவர்களையும் சொல்கிறேன்."
        ),
        "help": (
            "மண்டி விலை, விற்கலாமா காத்திருக்கலாமா, விலைப் போக்கு, வாங்குபவர்கள், MSP, "
            "பயிரைச் சேமிக்கும் முறை ஆகியவற்றைச் சொல்ல முடியும். உதாரணமாகக் கேளுங்கள்: "
            "“சென்னையில் தக்காளி விலை”."
        ),
        "fu_price": "இன்றைய விலை|இன்றைய விலை என்ன?",
        "fu_sell": "விற்கலாமா?|இப்போது விற்கலாமா, காத்திருக்கலாமா?",
        "fu_trend": "விலைப் போக்கு|விலைப் போக்கு என்ன?",
        "fu_buyers": "யார் வாங்குவார்?|அருகில் யார் வாங்குகிறார்கள்?",
        "fu_msp": "ஆதரவு விலை|குறைந்தபட்ச ஆதரவு விலை என்ன?",
        "fu_season": "எந்த மாதம் அதிக விலை?|எந்த மாதத்தில் விலை அதிகமாக இருக்கும்?",
        "fu_storage": "எப்படி சேமிப்பது?|இதை எப்படி சேமிப்பது?",
        "weather_outlook": "{where} — அடுத்த {days} நாள் வானிலை ({source}): {wet} நாள் மழை வாய்ப்பு, மொத்தம் சுமார் {rain} மி.மீ.; வெப்பநிலை {low} முதல் {high} டிகிரி.",
        "weather_dry": "{where} — அடுத்த {days} நாள் வானிலை ({source}): மழை மிகக் குறைவு அல்லது இல்லை; வெப்பநிலை {low} முதல் {high} டிகிரி.",
        "weather_tomorrow": "நாளை: {rain} மி.மீ. மழை, வெப்பநிலை {low} முதல் {high} டிகிரி.",
        "weather_heavy": "இவற்றில் {heavy} நாள் கனமழை பெய்யலாம்; அறுவடையும் போக்குவரத்தும் தடைபடலாம், மண்டி வரத்து குறையலாம்.",
        "weather_wet": "{wet} நாள் மழை, மொத்தம் சுமார் {rain} மி.மீ., அறுவடையையும் போக்குவரத்தையும் தடுக்கலாம்.",
        "weather_heat": "{hot} நாள் வெப்பநிலை {limit} டிகிரியைத் தாண்டலாம்; அப்போது பழங்களும் காய்கறிகளும் விரைவில் பழுத்து கெட்டுப்போகும்.",
        "weather_live": "நேரடி முன்னறிவிப்பு, Open-Meteo",
        "weather_typical": "இந்தப் பருவத்தின் வழக்கமான வானிலை, நேரடி முன்னறிவிப்பு அல்ல",
        "fu_weather": "இந்த வார வானிலை|இந்த வாரம் வானிலை எப்படி இருக்கும்?",
        "rising": "உயர்ந்து வருகிறது", "falling": "குறைந்து வருகிறது", "steady": "நிலையாக உள்ளது",
    },
)


LANGUAGES: dict[str, LanguageSpec] = {
    spec.code: spec
    for spec in (ENGLISH, HINDI, BHOJPURI, MAITHILI, MARATHI, BENGALI, TAMIL)
}

SUPPORTED_CODES = tuple(LANGUAGES)
DEFAULT_CODE = "hi"

# Languages sharing Devanagari, checked against each other by marker frequency.
DEVANAGARI_LANGUAGES = tuple(
    code for code, spec in LANGUAGES.items() if spec.script == "devanagari"
)


def get_language(code: str | None) -> LanguageSpec:
    """Return a language spec, falling back to Hindi for anything unknown."""
    if not code:
        return LANGUAGES[DEFAULT_CODE]
    return LANGUAGES.get(code, LANGUAGES[DEFAULT_CODE])


def template(code: str, key: str) -> str:
    """A template string, following the declared fallback chain if needed."""
    spec = get_language(code)
    if key in spec.templates:
        return spec.templates[key]
    if spec.template_fallback:
        return template(spec.template_fallback, key)
    return LANGUAGES[DEFAULT_CODE].templates.get(key, "")


def crop_label(code: str, commodity: str | None) -> str:
    """Crop name in the requested language, falling back to the English name."""
    if not commodity:
        return get_language(code).crop_names.get("__generic__", "crop")
    spec = get_language(code)
    return spec.crop_names.get(commodity, commodity)
