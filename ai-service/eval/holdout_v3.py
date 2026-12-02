"""Holdout v3: the unseen set for the December 2026 accuracy pass.

Written on 2026-12-01, before any of that pass's parser changes and before the
lexicon was opened in that session, from how farmers ask rather than from
what the vocabulary holds. Compared with v2 it leans harder on what real
questions carry and the dev sets rarely do:

- the mandi town instead of the district (Lasalgaon, Pollachi, Unjha, Azadpur)
- old or short place names (Gurgaon, Allahabad, Mysore, Burdwan, Trichy, Kovai)
- PIN codes, romanised Hindi, spelling slips, and state-only questions
- crops outside the 73 the catalog covered when it was written
  (tagged ``uncovered-crop``)

Labels use the catalog's district names and Agmarknet commodity names. Its
first run measured the system before the pass; the second, after it, without
the pass having looked at this file. Fixing anything against it afterwards
turns it into development data, like `holdout.py` and `holdout_v1.py`.

Written by the same developer who then made the fixes, which no protocol can
fully undo: treat it as a careful estimate, not an independent test.

First run, 2026-12-01, before the pass (totals only were read):
whole query 101/125 = 80.8%; intent 89.6%, language 96.8%, crop 94.4%,
location 97.4% (76 with a place).

Second run, after the pass, before anything was fixed against it: whole query
117/125 = 93.6%; intent 96.8%, language 98.4%, crop 98.4%, location 100%.
During the pass one of its sentences was spot-checked by hand once, with no
change following from it. It was fixed against after the second run, so it
is development data now.
"""

from __future__ import annotations

from eval.dataset import Case

HINDI: list[Case] = [
    Case("सीतापुर मंडी में आज लहसुन किस भाव बिका?", "hi", "price_query", "Garlic",
         "Uttar Pradesh", "Sitapur"),
    Case("धान का रेट अभी और गिरेगा या संभलेगा?", "hi", "trend_analysis", "Paddy(Dhan)(Common)"),
    Case("मेरे पास 30 क्विंटल सरसों है, अभी बेच दूं या होली तक रुकूं?", "hi", "sell_advice",
         "Mustard", tags=("quantity",)),
    Case("इंदौर में सोयाबीन के व्यापारी कौन-कौन हैं", "hi", "buyer_search", "Soyabean",
         "Madhya Pradesh", "Indore"),
    Case("बहराइच में मक्के का भाव", "hi", "price_query", "Maize", "Uttar Pradesh", "Bahraich"),
    Case("मटर का भाव इस हफ्ते ऊपर जाएगा क्या", "hi", "trend_analysis", "Peas Wet"),
    Case("लौकी कौन खरीदेगा वाराणसी में", "hi", "buyer_search", "Bottle gourd", "Uttar Pradesh",
         "Varanasi"),
    Case("गेहूं की कीमत में तेजी कब आएगी", "hi", "trend_analysis", "Wheat"),
    Case("अरहर बेचने का सही समय है क्या अभी", "hi", "sell_advice",
         "Arhar (Tur/Red Gram)(Whole)"),
    Case("अलीगढ़ में आलू कितने रुपये क्विंटल चल रहा", "hi", "price_query", "Potato",
         "Uttar Pradesh", "Aligarh"),
    Case("प्रयागराज में अमरूद का रेट क्या है", "hi", "price_query", "Guava", "Uttar Pradesh",
         "Prayagraj"),
    Case("इलाहाबाद मंडी में मटर का भाव", "hi", "price_query", "Peas Wet", "Uttar Pradesh",
         "Prayagraj", tags=("old-name",)),
    Case("होशंगाबाद में चना कौन खरीद रहा है", "hi", "buyer_search", "Bengal Gram (Gram)(Whole)",
         "Madhya Pradesh", "Narmadapuram", tags=("old-name",)),
    Case("जीरा का भाव क्यों गिर गया", "hi", "trend_analysis", "Cumin Seed(Jeera)"),
    Case("फूलगोभी का दाम बताओ भाई", "hi", "price_query", "Cauliflower"),
    Case("समस्तीपुर में हल्दी बेचनी है, खरीदार बताइए", "hi", "buyer_search", "Turmeric", "Bihar",
         "Samastipur"),
    Case("बाजरा रोक के रखूं तो फायदा होगा?", "hi", "sell_advice", "Bajra(Pearl Millet/Cumbu)"),
    Case("उज्जैन में आज प्याज़ के भाव क्या चल रहे हैं", "hi", "price_query", "Onion",
         "Madhya Pradesh", "Ujjain"),
    Case("भागलपुर में केले का भाव क्या है", "hi", "price_query", "Banana", "Bihar", "Bhagalpur"),
    Case("मूंगफली का बाजार ऊपर जा रहा है या नीचे?", "hi", "trend_analysis", "Groundnut"),
    Case("हापुड़ में गुड़ का रेट", "hi", "price_query", "Gur(Jaggery)", "Uttar Pradesh", "Hapur"),
    Case("किन्नू अभी बेचूं कि नहीं, भाव ठीक है?", "hi", "sell_advice", "Kinnow"),
    Case("शिमला में सेब का रेट कितना चल रहा है", "hi", "price_query", "Apple",
         "Himachal Pradesh", "Shimla"),
    Case("कुल्थी का भाव", "hi", "price_query", "Kulthi(Horse Gram)", tags=("uncovered-crop",)),
    Case("लाल मिर्च का भाव गुंटूर में", "hi", "price_query", "Dry Chillies", "Andhra Pradesh",
         "Guntur"),
    Case("पिनकोड 845401 में गेहूं का भाव", "hi", "price_query", "Wheat", "Bihar",
         "East Champaran", tags=("pincode",)),
    Case("राजस्थान में बाजरे का भाव क्या चल रहा है", "hi", "price_query",
         "Bajra(Pearl Millet/Cumbu)", "Rajasthan"),
    Case("अजवाइन का भाव नीमच मंडी", "hi", "price_query", "Ajwan", "Madhya Pradesh", "Neemuch",
         tags=("uncovered-crop",)),
    Case("चीकू का भाव", "hi", "price_query", "Chikoos(Sapota)", tags=("uncovered-crop",)),
]

ROMANISED_HINDI: list[Case] = [
    Case("bhai sahab lasalgaon me pyaj ka rate kya hai", "hi", "price_query", "Onion",
         "Maharashtra", "Nashik", tags=("romanised", "market-town")),
    Case("gehu abhi bechu ya ruku", "hi", "sell_advice", "Wheat", tags=("romanised",)),
    Case("sarso ka bhav badhega kya", "hi", "trend_analysis", "Mustard", tags=("romanised",)),
    Case("tamatar kitne ka bik raha hai azadpur mandi me", "hi", "price_query", "Tomato",
         "Delhi", "Delhi", tags=("romanised", "market-town")),
    Case("soyabin ka rate dewas", "hi", "price_query", "Soyabean", "Madhya Pradesh", "Dewas",
         tags=("romanised", "typo")),
    Case("chana kharidne wale vyapari bikaner me", "hi", "buyer_search",
         "Bengal Gram (Gram)(Whole)", "Rajasthan", "Bikaner", tags=("romanised",)),
    Case("aloo ka daam gir kyu raha hai", "hi", "trend_analysis", "Potato", tags=("romanised",)),
    Case("dhan bechna hai kaha bechu", "hi", "buyer_search", "Paddy(Dhan)(Common)", hard=True,
         tags=("romanised",)),
    Case("moong ka bhav kya chal raha hai jaipur me", "hi", "price_query",
         "Green Gram (Moong)(Whole)", "Rajasthan", "Jaipur", tags=("romanised",)),
    Case("pyaaz rakhu ya bechu abhi?", "hi", "sell_advice", "Onion", tags=("romanised",)),
    Case("kela ka rate hajipur", "hi", "price_query", "Banana", "Bihar", "Vaishali",
         tags=("romanised", "market-town")),
    Case("bhindi ka mandi bhav batao", "hi", "price_query", "Bhindi(Ladies Finger)",
         tags=("romanised",)),
    Case("unjha mandi me jeera ka bhav kya hai", "hi", "price_query", "Cumin Seed(Jeera)",
         "Gujarat", "Mehsana", tags=("romanised", "market-town")),
]

ENGLISH: list[Case] = [
    Case("What is the onion price in Pimpalgaon today?", "en", "price_query", "Onion",
         "Maharashtra", "Nashik", tags=("market-town",)),
    Case("Should I hold my cotton for a better price?", "en", "sell_advice", "Cotton"),
    Case("Are tomato prices likely to go up next week?", "en", "trend_analysis", "Tomato"),
    Case("Turmeric buyers near Nizamabad", "en", "buyer_search", "Turmeric", "Telangana",
         "Nizamabad"),
    Case("Current rate of wheat in Gurgaon mandi", "en", "price_query", "Wheat", "Haryana",
         "Gurugram", tags=("old-name",)),
    Case("groundnut rate rajkot", "en", "price_query", "Groundnut", "Gujarat", "Rajkot",
         tags=("terse",)),
    Case("Is this a good time to sell my soybean?", "en", "sell_advice", "Soyabean"),
    Case("Why have potato prices dropped so much?", "en", "trend_analysis", "Potato"),
    Case("Need buyers for 20 quintals of maize near Davangere", "en", "buyer_search", "Maize",
         "Karnataka", "Davanagere", tags=("quantity", "spelling")),
    Case("price of pomegranate in Solapur", "en", "price_query", "Pomegranate", "Maharashtra",
         "Solapur"),
    Case("Mysore tomato rates today", "en", "price_query", "Tomato", "Karnataka", "Mysuru",
         tags=("old-name",)),
    Case("Bellary onion price", "en", "price_query", "Onion", "Karnataka", "Ballari",
         tags=("old-name",)),
    Case("How are cardamom prices trending in Idukki?", "en", "trend_analysis", "Cardamoms",
         "Kerala", "Idukki"),
    Case("Who are the coconut traders in Pollachi?", "en", "buyer_search", "Coconut",
         "Tamil Nadu", "Coimbatore", tags=("market-town",)),
    Case("Will garlic prices fall after the new crop arrives?", "en", "trend_analysis",
         "Garlic"),
    Case("Banana rate at Jalgaon", "en", "price_query", "Banana", "Maharashtra", "Jalgaon"),
    Case("Sell paddy now or wait for MSP procurement?", "en", "sell_advice",
         "Paddy(Dhan)(Common)"),
    Case("apple price in Sopore", "en", "price_query", "Apple", "Jammu and Kashmir",
         "Baramulla", tags=("market-town",)),
    Case("mustard rate in Bharatpur", "en", "price_query", "Mustard", "Rajasthan", "Bharatpur"),
    Case("pincode 302001 bajra price", "en", "price_query", "Bajra(Pearl Millet/Cumbu)",
         "Rajasthan", "Jaipur", tags=("pincode",)),
    Case("Karnataka ragi price", "en", "price_query", "Ragi (Finger Millet)", "Karnataka"),
    Case("cashew rate in Kollam", "en", "price_query", "Cashewnuts", "Kerala", "Kollam",
         tags=("uncovered-crop",)),
]

MARATHI: list[Case] = [
    Case("लासलगावला कांद्याला आज काय भाव मिळाला?", "mr", "price_query", "Onion", "Maharashtra",
         "Nashik", tags=("market-town",)),
    Case("सोयाबीन आता विकावं की थांबावं?", "mr", "sell_advice", "Soyabean"),
    Case("कापसाचे भाव वाढतील का?", "mr", "trend_analysis", "Cotton"),
    Case("जळगावमध्ये केळी कोण घेतो?", "mr", "buyer_search", "Banana", "Maharashtra", "Jalgaon"),
    Case("पुण्यात टोमॅटोचा भाव किती आहे", "mr", "price_query", "Tomato", "Maharashtra", "Pune"),
    Case("हरभरा दर का पडले?", "mr", "trend_analysis", "Bengal Gram (Gram)(Whole)"),
    Case("तुरीला सध्या काय दर चालू आहे?", "mr", "price_query", "Arhar (Tur/Red Gram)(Whole)"),
    Case("सांगलीत हळदीचा भाव", "mr", "price_query", "Turmeric", "Maharashtra", "Sangli"),
    Case("लातूरमध्ये सोयाबीन खरेदीदार", "mr", "buyer_search", "Soyabean", "Maharashtra",
         "Latur"),
    Case("औरंगाबादला मक्याचा भाव काय आहे", "mr", "price_query", "Maize", "Maharashtra",
         "Chhatrapati Sambhajinagar", tags=("old-name",)),
    Case("डाळिंब आत्ता विकू का?", "mr", "sell_advice", "Pomegranate"),
    Case("नाशिकमध्ये द्राक्षाचे दर वाढत आहेत का", "mr", "trend_analysis", "Grapes",
         "Maharashtra", "Nashik"),
    Case("अहमदनगरला कांदा भाव", "mr", "price_query", "Onion", "Maharashtra", "Ahilyanagar",
         tags=("old-name",)),
    Case("कोल्हापूर गूळ दर", "mr", "price_query", "Gur(Jaggery)", "Maharashtra", "Kolhapur",
         tags=("terse",)),
    Case("बाजरीला चांगला भाव कधी मिळेल?", "mr", "trend_analysis", "Bajra(Pearl Millet/Cumbu)",
         hard=True),
]

BENGALI: list[Case] = [
    Case("বর্ধমানে আলুর দাম কত?", "bn", "price_query", "Potato", "West Bengal",
         "Purba Bardhaman", tags=("old-name",)),
    Case("পাটের দাম কি আরও বাড়বে?", "bn", "trend_analysis", "Jute"),
    Case("ধান এখন বেচব নাকি রেখে দেব?", "bn", "sell_advice", "Paddy(Dhan)(Common)"),
    Case("হুগলিতে টমেটো কে কিনবে?", "bn", "buyer_search", "Tomato", "West Bengal", "Hooghly"),
    Case("মালদায় আমের দাম কত চলছে", "bn", "price_query", "Mango", "West Bengal", "Malda"),
    Case("পেঁয়াজের দাম হঠাৎ এত কমল কেন?", "bn", "trend_analysis", "Onion"),
    Case("নদিয়ায় বেগুনের দর", "bn", "price_query", "Brinjal", "West Bengal", "Nadia"),
    Case("সরষে এখন বিক্রি করা ঠিক হবে?", "bn", "sell_advice", "Mustard"),
    Case("কোচবিহারে পাট কেনার ব্যবসায়ী", "bn", "buyer_search", "Jute", "West Bengal",
         "Cooch Behar"),
    Case("বীরভূমে ধানের দাম কত", "bn", "price_query", "Paddy(Dhan)(Common)", "West Bengal",
         "Birbhum"),
    Case("লাউয়ের দাম কেমন যাচ্ছে", "bn", "trend_analysis", "Bottle gourd"),
    Case("বাঁকুড়ায় সর্ষের দাম", "bn", "price_query", "Mustard", "West Bengal", "Bankura"),
    Case("কাঁচা লঙ্কার দাম কত আজ", "bn", "price_query", "Green Chilli"),
    Case("হাওড়ায় পটলের পাইকার কারা", "bn", "buyer_search", "Pointed gourd (Parval)",
         "West Bengal", "Howrah"),
    Case("পশ্চিমবঙ্গে আলুর দাম", "bn", "price_query", "Potato", "West Bengal"),
]

TAMIL: list[Case] = [
    Case("ஒட்டன்சத்திரம் சந்தையில் தக்காளி விலை என்ன?", "ta", "price_query", "Tomato",
         "Tamil Nadu", "Dindigul", tags=("market-town",)),
    Case("நெல் விலை அடுத்த வாரம் கூடுமா?", "ta", "trend_analysis", "Paddy(Dhan)(Common)"),
    Case("மஞ்சளை இப்போது விற்கலாமா?", "ta", "sell_advice", "Turmeric"),
    Case("திருச்சியில் வாழை வாங்குபவர்கள்", "ta", "buyer_search", "Banana", "Tamil Nadu",
         "Tiruchirappalli", tags=("old-name",)),
    Case("சின்ன வெங்காயம் விலை எவ்வளவு", "ta", "price_query", "Onion"),
    Case("போடிநாயக்கனூரில் ஏலக்காய் விலை", "ta", "price_query", "Cardamoms", "Tamil Nadu",
         "Theni", tags=("market-town",)),
    Case("நிலக்கடலை விலை ஏன் ஏறுகிறது?", "ta", "trend_analysis", "Groundnut"),
    Case("கரும்பு விற்க யாரை அணுகுவது?", "ta", "buyer_search", "Sugarcane"),
    Case("மதுரையில் மல்லிகைப்பூ விலை", "ta", "price_query", "Jasmine", "Tamil Nadu", "Madurai",
         tags=("uncovered-crop",)),
    Case("கோவை தேங்காய் விலை இன்று", "ta", "price_query", "Coconut", "Tamil Nadu", "Coimbatore",
         tags=("old-name",)),
    Case("பருத்தியை இப்போது விற்பதா வைத்திருப்பதா?", "ta", "sell_advice", "Cotton"),
    Case("நாமக்கல்லில் மரவள்ளி விலை என்ன", "ta", "price_query", "Tapioca", "Tamil Nadu",
         "Namakkal"),
    Case("உளுந்து விலை குறையுமா", "ta", "trend_analysis", "Black Gram (Urd Beans)(Whole)"),
    Case("தஞ்சாவூரில் நெல் கொள்முதல் செய்பவர்கள்", "ta", "buyer_search", "Paddy(Dhan)(Common)",
         "Tamil Nadu", "Thanjavur"),
]

BHOJPURI: list[Case] = [
    Case("आरा में धान के भाव का चलत बा", "bho", "price_query", "Paddy(Dhan)(Common)", "Bihar",
         "Bhojpur", tags=("market-town",)),
    Case("गोरखपुर में गेहूं के खरीदार केहू बा का", "bho", "buyer_search", "Wheat",
         "Uttar Pradesh", "Gorakhpur"),
    Case("प्याज के दाम अउरी गिरी का", "bho", "trend_analysis", "Onion"),
    Case("आलू अभी बेच दीं कि रोक लीं", "bho", "sell_advice", "Potato"),
    Case("सिवान में मकई के रेट का बा", "bho", "price_query", "Maize", "Bihar", "Siwan"),
    Case("बक्सर में चना के दाम बढ़त बा का", "bho", "trend_analysis", "Bengal Gram (Gram)(Whole)",
         "Bihar", "Buxar"),
    Case("हमार टमाटर के केहू ठीक दाम दी का", "bho", "buyer_search", "Tomato", hard=True),
    Case("मोतिहारी में गन्ना के भाव", "bho", "price_query", "Sugarcane", "Bihar",
         "East Champaran", tags=("market-town",)),
    Case("मसूर अबहीं बेचे के चाहीं?", "bho", "sell_advice", "Lentil (Masur)(Whole)"),
    Case("गाजीपुर में लहसुन के का भाव बा", "bho", "price_query", "Garlic", "Uttar Pradesh",
         "Ghazipur"),
]

MAITHILI: list[Case] = [
    Case("मधुबनी मे धानक भाव की अछि", "mai", "price_query", "Paddy(Dhan)(Common)", "Bihar",
         "Madhubani"),
    Case("सहरसा मे मकईक खरीदार के छथि", "mai", "buyer_search", "Maize", "Bihar", "Saharsa"),
    Case("गहूम एखन बेचब कि रोकब", "mai", "sell_advice", "Wheat"),
    Case("आलूक दाम बढ़त की नहि", "mai", "trend_analysis", "Potato"),
    Case("सीतामढ़ी मे केराक भाव", "mai", "price_query", "Banana", "Bihar", "Sitamarhi"),
    Case("समस्तीपुर मे हरदिक दाम कतेक", "mai", "price_query", "Turmeric", "Bihar", "Samastipur"),
    Case("सुपौल मे मसूरक भाव घटल अछि", "mai", "trend_analysis", "Lentil (Masur)(Whole)",
         "Bihar", "Supaul"),
]

HOLDOUT_V3_CASES: list[Case] = (
    HINDI + ROMANISED_HINDI + ENGLISH + MARATHI + BENGALI + TAMIL + BHOJPURI + MAITHILI
)
