"""Holdout v2: written after every fix, and never used to make one.

This is the number in docs/ACCURACY.md that stands in for traffic nobody
anticipated. It was written from how farmers ask, not from what the lexicon
holds: new districts, market towns, crops and phrasings that appear in no
other set. Cases the system is known not to cover (a market town or crop that
was never added) are tagged ``known-gap`` so the report shows them rather than
hides them.

Do not fix the parser against this file. When a failure here is fixed, the
file becomes development data like `holdout_v1.py`, and a new holdout has to
be written before an unseen number can be quoted again.
"""

from __future__ import annotations

from eval.dataset import Case

HINDI: list[Case] = [
    Case("भाई साहब, आज गाजीपुर मंडी में प्याज क्या रेट गया?", "hi", "price_query", "Onion",
         "Uttar Pradesh", "Ghazipur"),
    Case("अगर अभी गेहूं न बेचूं तो नुकसान होगा क्या?", "hi", "sell_advice", "Wheat"),
    Case("आलू के भाव में कितनी तेजी है इस हफ्ते", "hi", "trend_analysis", "Potato"),
    Case("उड़द कहाँ अच्छे दाम में बिकेगा", "hi", "price_query",
         "Black Gram (Urd Beans)(Whole)", hard=True),
    Case("पिछले तीन दिन से टमाटर के रेट लगातार गिर रहे हैं, क्या करूं?", "hi", "sell_advice",
         "Tomato", hard=True),
    Case("बासमती का रेट तरावड़ी", "hi", "price_query", "Paddy(Dhan)(Basmati)", "Haryana",
         "Karnal", tags=("known-gap",)),
    Case("इलायची का भाव", "hi", "price_query", "Cardamoms"),
    Case("प्याज़ एक्सपोर्ट बैन से भाव पर क्या असर होगा", "hi", "trend_analysis", "Onion",
         hard=True),
    Case("भिंडी कौन लेगा बाराबंकी में", "hi", "buyer_search", "Bhindi(Ladies Finger)",
         "Uttar Pradesh", "Barabanki"),
    Case("पटना में मशरूम का भाव", "hi", "price_query", "Mushrooms", "Bihar", "Patna",
         tags=("known-gap",)),
    Case("हल्दी के भाव में मंदी है क्या", "hi", "trend_analysis", "Turmeric"),
    Case("रायबरेली में गेहूं का रेट क्या है", "hi", "price_query", "Wheat", "Uttar Pradesh",
         "Rae Bareli"),
    Case("किसान भाई, धान बेचना है 50 क्विंटल, कौन लेगा पूर्णिया में", "hi", "buyer_search",
         "Paddy(Dhan)(Common)", "Bihar", "Purnia"),
    Case("मुरैना में सरसों का भाव कितना चल रहा है", "hi", "price_query", "Mustard",
         "Madhya Pradesh", "Morena"),
    Case("खरगोन में कपास बेचूं या रुकूं", "hi", "sell_advice", "Cotton", "Madhya Pradesh",
         "Khargone"),
    Case("अलीगढ़ में आलू का भाव घटा क्या", "hi", "trend_analysis", "Potato", "Uttar Pradesh",
         "Aligarh"),
    Case("भरतपुर में सरसों के खरीदार", "hi", "buyer_search", "Mustard", "Rajasthan",
         "Bharatpur"),
    Case("सीकर में प्याज का भाव", "hi", "price_query", "Onion", "Rajasthan", "Sikar"),
    Case("मक्का का भाव अगले हफ्ते बढ़ेगा?", "hi", "trend_analysis", "Maize"),
    Case("हापुड़ में गेहूं का रेट", "hi", "price_query", "Wheat", "Uttar Pradesh", "Hapur"),
    Case("चित्तौड़गढ़ में लहसुन का भाव", "hi", "price_query", "Garlic", "Rajasthan",
         "Chittorgarh"),
    Case("सागर में चना कौन खरीदेगा", "hi", "buyer_search", "Bengal Gram (Gram)(Whole)",
         "Madhya Pradesh", "Sagar"),
    Case("टमाटर सस्ता हो गया, अभी बेचूं?", "hi", "sell_advice", "Tomato"),
    Case("बेगूसराय में मिर्च का भाव", "hi", "price_query", "Green Chilli", "Bihar",
         "Begusarai"),
]

ROMANISED_HINDI: list[Case] = [
    Case("aaj ka soyabin bhav dewas", "hi", "price_query", "Soyabean", "Madhya Pradesh",
         "Dewas"),
    Case("kapas ka bhav kab tak upar jayega", "hi", "trend_analysis", "Cotton"),
    Case("mere paas 10 quintal moong hai kaha bechu", "hi", "buyer_search",
         "Green Gram (Moong)(Whole)"),
    Case("lahsun rakhu ya bech du", "hi", "sell_advice", "Garlic"),
    Case("pyaj ka rate lasalgaon aaj kitna gaya", "hi", "price_query", "Onion", "Maharashtra",
         "Nashik"),
    Case("Gwalior me sarso ka bhav", "hi", "price_query", "Mustard", "Madhya Pradesh",
         "Gwalior"),
    Case("jalandhar aloo mandi rate", "hi", "price_query", "Potato", "Punjab", "Jalandhar"),
    Case("dhan kharid kendra kaha hai sitamarhi me", "hi", "buyer_search", "Paddy(Dhan)(Common)",
         "Bihar", "Sitamarhi"),
    Case("makka ka bhav kab sudhrega", "hi", "trend_analysis", "Maize"),
    Case("chana bechne ka sahi samay kab hai", "hi", "sell_advice", "Bengal Gram (Gram)(Whole)"),
    Case("haldi ka bhav sangli me badha kya", "hi", "trend_analysis", "Turmeric",
         "Maharashtra", "Sangli"),
    Case("bhai jeera ka bhav kya hai jodhpur me", "hi", "price_query", "Cumin Seed(Jeera)",
         "Rajasthan", "Jodhpur"),
    Case("mehsana mandi isabgol rate", "hi", "price_query", "Isabgul (Psyllium)", "Gujarat",
         "Mehsana"),
    Case("gajar ka bhav kitna hai sonipat me", "hi", "price_query", "Carrot", "Haryana",
         "Sonipat"),
    Case("kele ke vyapari jalgaon", "hi", "buyer_search", "Banana", "Maharashtra", "Jalgaon"),
    Case("tamatar abhi bech du kya", "hi", "sell_advice", "Tomato"),
    Case("aaj mandi me gehu ka kya rate chal raha hai", "hi", "price_query", "Wheat"),
    Case("sarson ka bhav pichle saal se zyada hai kya", "hi", "trend_analysis", "Mustard"),
]

ENGLISH: list[Case] = [
    Case("What are cotton prices like in Adilabad this week?", "en", "price_query", "Cotton",
         "Telangana", "Adilabad"),
    Case("Will paddy prices go up after Diwali?", "en", "trend_analysis", "Paddy(Dhan)(Common)"),
    Case("Where can I get the best price for my turmeric near Erode?", "en", "price_query",
         "Turmeric", "Tamil Nadu", "Erode", hard=True),
    Case("Should I wait for onion prices to rise before selling?", "en", "sell_advice", "Onion"),
    Case("lemon price Anand", "en", "price_query", "Lemon", "Gujarat", "Anand"),
    Case("grapes rate Sangli", "en", "price_query", "Grapes", "Maharashtra", "Sangli"),
    Case("guava price in Allahabad", "en", "price_query", "Guava", "Uttar Pradesh", "Prayagraj"),
    Case("sugarcane FRP this year", "en", "price_query", "Sugarcane"),
    Case("jowar buyers Bijapur", "en", "buyer_search", "Jowar(Sorghum)", "Karnataka",
         "Vijayapura"),
    Case("ragi rate today in Tumkur", "en", "price_query", "Ragi (Finger Millet)", "Karnataka",
         "Tumakuru"),
    Case("green peas price Jalandhar", "en", "price_query", "Peas Wet", "Punjab", "Jalandhar"),
    Case("how are arecanut prices moving?", "en", "trend_analysis", "Arecanut(Betelnut/Supari)",
         hard=True),
    Case("bajra mandi rate Rewari", "en", "price_query", "Bajra(Pearl Millet/Cumbu)", "Haryana",
         "Rewari"),
    Case("coconut rate Tiptur", "en", "price_query", "Coconut", "Karnataka", "Tumakuru",
         tags=("known-gap",)),
    Case("papaya price Bangalore", "en", "price_query", "Papaya", "Karnataka", "Bengaluru Urban"),
    Case("carrot rate Ooty", "en", "price_query", "Carrot", "Tamil Nadu", "The Nilgiris"),
    Case("drumstick price in Madurai", "en", "price_query", "Drumstick", "Tamil Nadu", "Madurai"),
    Case("sweet potato rate", "en", "price_query", "Sweet Potato"),
    Case("black gram price trend Villupuram", "en", "trend_analysis",
         "Black Gram (Urd Beans)(Whole)", "Tamil Nadu", "Villupuram"),
    Case("I want to sell 40 quintals of wheat in Sehore, who is buying?", "en", "buyer_search",
         "Wheat", "Madhya Pradesh", "Sehore"),
    Case("is this a good time to sell soybean", "en", "sell_advice", "Soyabean"),
    Case("pumpkin rate Varanasi", "en", "price_query", "Pumpkin", "Uttar Pradesh", "Varanasi"),
    Case("why is garlic so expensive this year", "en", "trend_analysis", "Garlic"),
    Case("maize price Gulbarga", "en", "price_query", "Maize", "Karnataka", "Kalaburagi"),
    Case("radish rate in Meerut", "en", "price_query", "Raddish", "Uttar Pradesh", "Meerut"),
]

MARATHI: list[Case] = [
    Case("आज लासलगावला कांद्याला किती भाव मिळाला?", "mr", "price_query", "Onion",
         "Maharashtra", "Nashik"),
    Case("सोयाबीनचे भाव कधी वाढतील?", "mr", "trend_analysis", "Soyabean"),
    Case("कापूस साठवून ठेवावा की विकावा?", "mr", "sell_advice", "Cotton"),
    Case("हिंगोलीत हळदीला काय भाव आहे?", "mr", "price_query", "Turmeric", "Maharashtra",
         "Hingoli"),
    Case("वाशीमध्ये टोमॅटो कोण घेतो", "mr", "buyer_search", "Tomato", "Maharashtra", "Thane"),
    Case("मका विकू की ठेवू?", "mr", "sell_advice", "Maize"),
    Case("डाळिंबाचे दर घसरले का", "mr", "trend_analysis", "Pomegranate"),
    Case("गुळाचा भाव कोल्हापूर", "mr", "price_query", "Gur(Jaggery)", "Maharashtra", "Kolhapur"),
    Case("परभणीत तुरीचा भाव किती आहे", "mr", "price_query", "Arhar (Tur/Red Gram)(Whole)",
         "Maharashtra", "Parbhani"),
    Case("ज्वारी कोण खरेदी करतो सोलापुरात", "mr", "buyer_search", "Jowar(Sorghum)",
         "Maharashtra", "Solapur"),
]

BENGALI: list[Case] = [
    Case("হুগলিতে আলুর দাম কি বাড়ছে?", "bn", "trend_analysis", "Potato", "West Bengal",
         "Hooghly"),
    Case("বর্ধমানে ধান কে কিনবে?", "bn", "buyer_search", "Paddy(Dhan)(Common)", "West Bengal",
         "Purba Bardhaman"),
    Case("মুর্শিদাবাদে পাটের দাম কত চলছে", "bn", "price_query", "Jute", "West Bengal",
         "Murshidabad"),
    Case("শিলিগুড়িতে আদার দাম", "bn", "price_query", "Ginger(Green)", "West Bengal",
         "Darjeeling"),
    Case("পেঁয়াজ কি এখন বিক্রি করা উচিত?", "bn", "sell_advice", "Onion"),
    Case("নদিয়ায় পটল কেনার লোক", "bn", "buyer_search", "Pointed gourd (Parval)",
         "West Bengal", "Nadia"),
    Case("কলকাতায় ডিমের দাম", "bn", "price_query", "Egg", "West Bengal", "Kolkata",
         tags=("known-gap",)),
    Case("বাঁধাকপির দাম কমবে কবে", "bn", "trend_analysis", "Cabbage"),
]

TAMIL: list[Case] = [
    Case("கோயம்புத்தூரில் தக்காளி விலை உயருமா?", "ta", "trend_analysis", "Tomato",
         "Tamil Nadu", "Coimbatore"),
    Case("மதுரையில் வாழைப்பழம் வாங்குபவர்கள் யார்?", "ta", "buyer_search", "Banana",
         "Tamil Nadu", "Madurai"),
    Case("சேலம் மஞ்சள் விலை", "ta", "price_query", "Turmeric", "Tamil Nadu", "Salem"),
    Case("நெல் இப்போது விற்கலாமா காத்திருக்கலாமா?", "ta", "sell_advice", "Paddy(Dhan)(Common)"),
    Case("திருப்பூரில் தேங்காய் விலை", "ta", "price_query", "Coconut", "Tamil Nadu",
         "Tiruppur"),
    Case("ஈரோடு சந்தையில் பருத்தி விலை", "ta", "price_query", "Cotton", "Tamil Nadu", "Erode"),
    Case("வெங்காயம் விலை ஏன் குறைந்தது", "ta", "trend_analysis", "Onion"),
]

BHOJPURI: list[Case] = [
    Case("बलिया में गेहूं के दाम केतना बा", "bho", "price_query", "Wheat", "Uttar Pradesh",
         "Ballia"),
    Case("हमनी के धान कहां बेचीं", "bho", "buyer_search", "Paddy(Dhan)(Common)", hard=True),
    Case("देवरिया में ऊख के रेट बढ़ल बा", "bho", "trend_analysis", "Sugarcane",
         "Uttar Pradesh", "Deoria"),
    Case("छपरा में आलू के खरीददार के बा", "bho", "buyer_search", "Potato", "Bihar", "Saran"),
]

MAITHILI: list[Case] = [
    Case("दरभंगा मे मखानक भाव कतेक अछि", "mai", "price_query", "Makhana", "Bihar", "Darbhanga",
         tags=("known-gap",)),
    Case("पूर्णिया मे मकई कियो किनत?", "mai", "buyer_search", "Maize", "Bihar", "Purnia"),
    Case("गहूमक दाम घटल अछि की", "mai", "trend_analysis", "Wheat"),
    Case("मधेपुरा मे आलूक भाव की छै", "mai", "price_query", "Potato", "Bihar", "Madhepura"),
]

HOLDOUT_CASES: list[Case] = (
    HINDI + ROMANISED_HINDI + ENGLISH + MARATHI + BENGALI + TAMIL + BHOJPURI + MAITHILI
)
