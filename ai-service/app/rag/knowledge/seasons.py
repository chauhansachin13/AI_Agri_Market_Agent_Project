"""The crop calendar: when each commodity arrives, and what that does to its price.

One row per commodity in the crop table. A row holds only what can be stated
as data — month windows, states, the forces that move the price — so that the
same fact can be rendered in every language (`phrases`), and so a test can
check a row without parsing prose. The ``note`` carries, in English, the
detail the fields cannot: named markets, varieties, the reason behind a
pattern. It is indexed for retrieval and handed to the language model; the
answer a farmer reads is built from the fields.

A month window is ``(start, end)``, inclusive, 1 = January, and may wrap the
year: ``(11, 2)`` is November to February.

Three kinds of window are kept apart on purpose:

* ``peak``   — arrivals are heaviest and prices are usually lowest;
* ``season`` — the crop is in the market, with no claim about price;
* ``high``   — prices are usually highest.

A row leaves a window empty where the pattern differs too much between
regions to state for the whole country. Saying nothing is better than a
confident month that is wrong for half the farmers reading it.
"""

from __future__ import annotations

from dataclasses import dataclass

Window = tuple[int, int]


@dataclass(frozen=True)
class Season:
    commodity: str
    note: str
    peak: tuple[Window, ...] = ()
    season: tuple[Window, ...] = ()
    high: Window | None = None
    states: tuple[str, ...] = ()
    drivers: tuple[str, ...] = ()
    year_round: bool = False
    administered: bool = False


def in_window(month: int, window: Window) -> bool:
    start, end = window
    if start <= end:
        return start <= month <= end
    return month >= start or month <= end


SEASONS: tuple[Season, ...] = (
    # ------------------------------------------------------------------ cereals
    Season(
        "Wheat",
        "Wheat is harvested from March to May and prices stay close to the Minimum "
        "Support Price through the April-June procurement window. They drift upward in "
        "the lean months and are usually highest from December to February, before the "
        "new crop.",
        peak=((4, 5),), high=(12, 2),
        states=("Uttar Pradesh", "Madhya Pradesh", "Punjab", "Haryana", "Rajasthan"),
        drivers=("msp", "policy"),
    ),
    Season(
        "Paddy(Dhan)(Common)",
        "Kharif paddy arrives from October to December, when government procurement at "
        "the Minimum Support Price sets the floor in states with strong procurement such "
        "as Punjab, Haryana, Chhattisgarh and Odisha. Where procurement is thin, mandi "
        "prices often trade below MSP at the peak of arrivals and recover in the lean "
        "months before the next harvest.",
        peak=((10, 12),), high=(7, 9),
        states=("West Bengal", "Uttar Pradesh", "Punjab", "Telangana"),
        drivers=("msp",),
    ),
    Season(
        "Paddy(Dhan)(Basmati)",
        "Basmati paddy is harvested in October-November in Punjab, Haryana and western "
        "Uttar Pradesh. It is not bought under MSP procurement: the price is set by rice "
        "exporters and millers and differs widely between varieties such as 1121, 1509 "
        "and 1718.",
        peak=((10, 11),),
        states=("Punjab", "Haryana", "Uttar Pradesh"),
        drivers=("export", "quality"),
    ),
    Season(
        "Rice",
        "Rice prices track paddy: they ease from November to January as the new kharif "
        "crop is milled and firm up in the lean months before the next harvest. Sales "
        "from government stock and export rules move the price in between.",
        peak=((11, 1),), high=(7, 9),
        states=("West Bengal", "Uttar Pradesh", "Punjab", "Telangana"),
        drivers=("msp", "policy", "export"),
    ),
    Season(
        "Maize",
        "Kharif maize arrives from September to November and rabi maize, notably in "
        "Bihar, from March to May. Demand from poultry feed, starch makers and ethanol "
        "distilleries supports prices; arrival peaks bring short-lived dips.",
        peak=((10, 11), (4, 5)),
        states=("Karnataka", "Madhya Pradesh", "Bihar", "Maharashtra"),
        drivers=("feed",),
    ),
    Season(
        "Bajra(Pearl Millet/Cumbu)",
        "Bajra is a kharif crop harvested from September to November, mainly in "
        "Rajasthan, Uttar Pradesh, Haryana and Gujarat. Prices are lowest at harvest "
        "and follow MSP procurement and feed demand.",
        peak=((10, 11),),
        states=("Rajasthan", "Uttar Pradesh", "Haryana", "Gujarat"),
        drivers=("msp", "feed"),
    ),
    Season(
        "Jowar(Sorghum)",
        "Kharif jowar arrives in October-November and the rabi crop of Maharashtra and "
        "Karnataka from February to April. Rabi jowar is preferred for food and usually "
        "commands a premium.",
        peak=((10, 11), (2, 4)),
        states=("Maharashtra", "Karnataka"),
        drivers=("quality", "feed"),
    ),
    Season(
        "Ragi (Finger Millet)",
        "Ragi is harvested from November to January, mostly in Karnataka, which also "
        "buys it at MSP for its ration shops. Prices are lowest in the months after "
        "harvest.",
        peak=((12, 2),),
        states=("Karnataka", "Tamil Nadu", "Uttarakhand"),
        drivers=("msp",),
    ),
    Season(
        "Barley (Jau)",
        "Barley is a rabi crop harvested in March-April, mainly in Rajasthan and Uttar "
        "Pradesh. Malt and brewing companies are the main buyers of good grain; the "
        "rest goes to cattle feed.",
        peak=((4, 5),),
        states=("Rajasthan", "Uttar Pradesh"),
        drivers=("industry", "feed"),
    ),
    # ------------------------------------------------------------------- pulses
    Season(
        "Bengal Gram (Gram)(Whole)",
        "Chana is a rabi crop harvested from February to April. Heavy arrivals in "
        "March-April in Madhya Pradesh, Rajasthan and Maharashtra put prices at their "
        "seasonal low, with procurement at MSP as support; prices usually rise through "
        "the monsoon and into the festival season as stocks are drawn down.",
        peak=((3, 4),), high=(8, 10),
        states=("Madhya Pradesh", "Maharashtra", "Rajasthan"),
        drivers=("msp", "import", "festival"),
    ),
    Season(
        "Kabuli Chana(Chickpeas-White)",
        "Kabuli chana is harvested in February-March, mainly in Madhya Pradesh and "
        "Maharashtra. Its price depends on grain size and on export demand, and is "
        "well above that of desi chana.",
        peak=((3, 4),),
        states=("Madhya Pradesh", "Maharashtra"),
        drivers=("export", "quality"),
    ),
    Season(
        "Arhar (Tur/Red Gram)(Whole)",
        "Arhar (tur) is harvested from December to February in Maharashtra, Karnataka "
        "and Madhya Pradesh, so prices are weakest from January to March. Import policy "
        "for pulses strongly affects prices, which tend to rise in the lean months "
        "before the next harvest.",
        peak=((1, 3),), high=(9, 11),
        states=("Maharashtra", "Karnataka", "Madhya Pradesh"),
        drivers=("import", "msp", "policy"),
    ),
    Season(
        "Green Gram (Moong)(Whole)",
        "Kharif moong arrives in September-October and the smaller summer crop in "
        "May-June. Rajasthan is the largest producer; prices dip at harvest and depend "
        "on MSP procurement and import quotas.",
        peak=((9, 10), (5, 6)),
        states=("Rajasthan", "Madhya Pradesh", "Maharashtra"),
        drivers=("msp", "import"),
    ),
    Season(
        "Black Gram (Urd Beans)(Whole)",
        "Urad arrives mainly from September to November from the kharif crop of Madhya "
        "Pradesh, Uttar Pradesh and Maharashtra, with a smaller rabi crop in Andhra "
        "Pradesh and Tamil Nadu. Prices fall at harvest and are sensitive to imports "
        "from Myanmar.",
        peak=((9, 11),),
        states=("Madhya Pradesh", "Uttar Pradesh", "Maharashtra"),
        drivers=("import", "msp"),
    ),
    Season(
        "Lentil (Masur)(Whole)",
        "Masur is a rabi pulse harvested in February-March, mainly in Madhya Pradesh, "
        "Uttar Pradesh and Bihar. Prices are lowest at harvest and are strongly "
        "influenced by imports from Canada and Australia.",
        peak=((3, 4),),
        states=("Madhya Pradesh", "Uttar Pradesh", "Bihar"),
        drivers=("import", "msp"),
    ),
    # ----------------------------------------------------------------- oilseeds
    Season(
        "Mustard",
        "Mustard is harvested in February-March and arrivals peak from March to May in "
        "Rajasthan, Haryana, Madhya Pradesh and Uttar Pradesh, when prices are "
        "seasonally weakest. Procurement at MSP and edible-oil import duties are the "
        "main price drivers; prices typically firm up from July onwards.",
        peak=((3, 5),),
        states=("Rajasthan", "Haryana", "Madhya Pradesh", "Uttar Pradesh"),
        drivers=("oil", "msp", "import"),
    ),
    Season(
        "Soyabean",
        "Soyabean is harvested in September-October in Madhya Pradesh, Maharashtra and "
        "Rajasthan, and arrivals peak in October-November, usually the seasonal low. "
        "Prices follow soymeal export demand and edible-oil import duties and tend to "
        "recover after the arrival peak.",
        peak=((10, 11),),
        states=("Madhya Pradesh", "Maharashtra", "Rajasthan"),
        drivers=("export", "oil", "import"),
    ),
    Season(
        "Groundnut",
        "Kharif groundnut arrives from October to December, chiefly from Saurashtra in "
        "Gujarat, Rajasthan and Andhra Pradesh. Prices are lowest during the arrival "
        "peak and are driven by edible-oil prices and export demand.",
        peak=((10, 12),),
        states=("Gujarat", "Rajasthan", "Andhra Pradesh"),
        drivers=("oil", "export", "msp"),
    ),
    Season(
        "Sesamum(Sesame,Gingelly,Til)",
        "Kharif sesame is harvested in September-October and a summer crop arrives in "
        "May-June. Export demand sets the price, and domestic demand rises before "
        "Makar Sankranti in January.",
        peak=((10, 11), (5, 6)), high=(12, 1),
        states=("West Bengal", "Madhya Pradesh", "Rajasthan", "Uttar Pradesh"),
        drivers=("export", "festival"),
    ),
    Season(
        "Castor Seed",
        "Castor is grown mostly in Gujarat and Rajasthan and arrives from January to "
        "April. It has no MSP; the price follows export demand for castor oil.",
        peak=((1, 4),),
        states=("Gujarat", "Rajasthan"),
        drivers=("export",),
    ),
    Season(
        "Sunflower",
        "Sunflower seed arrives after the kharif harvest from September to November "
        "and again after the rabi harvest from February to April, with Karnataka the "
        "leading state. Cheap imported sunflower oil keeps a lid on the price.",
        peak=((9, 11), (2, 4)),
        states=("Karnataka",),
        drivers=("oil", "import", "msp"),
    ),
    # -------------------------------------------------------------------- fibre
    Season(
        "Cotton",
        "Cotton (kapas) arrivals begin in October and peak from November to January in "
        "Gujarat, Maharashtra and Telangana. Prices track the international cotton "
        "market and MSP operations, and usually firm up after the arrival peak as "
        "ginning demand continues.",
        peak=((11, 1),),
        states=("Gujarat", "Maharashtra", "Telangana"),
        drivers=("world", "msp", "industry"),
    ),
    Season(
        "Jute",
        "Raw jute is harvested from July to September in West Bengal, Bihar and Assam, "
        "and arrivals peak from August to October. Purchases at MSP and demand from "
        "jute mills for sacking set the price.",
        peak=((8, 10),),
        states=("West Bengal", "Bihar", "Assam"),
        drivers=("msp", "industry"),
    ),
    # --------------------------------------------------------------------- cane
    Season(
        "Sugarcane",
        "Sugarcane is not freely priced like other mandi crops: mills pay the Fair and "
        "Remunerative Price set by the Centre, or a higher State Advised Price in "
        "states such as Uttar Pradesh. The crushing season runs from about October to "
        "April.",
        season=((10, 4),), administered=True,
        states=("Uttar Pradesh", "Maharashtra", "Karnataka"),
    ),
    Season(
        "Gur(Jaggery)",
        "Jaggery is made during the cane-crushing season, so supply is heaviest from "
        "November to March; Muzaffarnagar, Kolhapur and Anakapalle are leading markets. "
        "Prices firm up in the off-season and before festivals.",
        peak=((11, 3),), high=(8, 10),
        states=("Uttar Pradesh", "Maharashtra", "Karnataka"),
        drivers=("festival", "crop_size"),
    ),
    # --------------------------------------------------------------- vegetables
    Season(
        "Potato",
        "Potato prices bottom out during the February-March harvest glut and climb "
        "through the monsoon as cold-storage stock is released, usually peaking in "
        "October-November before the new crop. Storage capacity in a district strongly "
        "affects the local price floor.",
        peak=((2, 3),), high=(10, 11),
        states=("Uttar Pradesh", "West Bengal", "Bihar", "Gujarat"),
        drivers=("stocks", "crop_size"),
    ),
    Season(
        "Onion",
        "The rabi onion crop, about two-thirds of the year's supply, is harvested from "
        "March to May and prices are lowest then. Stored rabi onion feeds the market "
        "until October, so prices typically rise from August and peak between September "
        "and November as that stock runs down; they soften from December with kharif "
        "arrivals. Storage losses, rain damage to the kharif crop and export rules "
        "drive the large swings.",
        peak=((4, 5),), high=(9, 11),
        states=("Maharashtra", "Madhya Pradesh", "Karnataka", "Gujarat"),
        drivers=("stocks", "export", "weather"),
    ),
    Season(
        "Tomato",
        "Tomato prices in the Hindi belt peak in June-July when summer crop arrivals "
        "thin out, and fall sharply from November as the winter crop reaches mandis, "
        "staying low until February. Short shelf life makes prices volatile week to "
        "week.",
        peak=((12, 2),), high=(6, 7),
        states=("Madhya Pradesh", "Andhra Pradesh", "Karnataka"),
        drivers=("perishable", "weather"),
    ),
    Season(
        "Cauliflower",
        "Cauliflower is cheapest during the winter glut from November to February, "
        "when arrivals in north India are heaviest, and costliest in the summer and "
        "monsoon months.",
        peak=((11, 2),), high=(6, 9),
        states=("West Bengal", "Bihar", "Madhya Pradesh"),
        drivers=("perishable", "weather"),
    ),
    Season(
        "Cabbage",
        "Cabbage, like cauliflower, is cheapest in the winter months of peak arrivals "
        "and dearer in summer and the monsoon.",
        peak=((11, 2),), high=(6, 9),
        states=("West Bengal", "Odisha", "Madhya Pradesh"),
        drivers=("perishable", "weather"),
    ),
    Season(
        "Brinjal",
        "Brinjal arrives through most of the year; prices fall during peak winter "
        "supply and rise when monsoon rains disrupt harvesting and transport.",
        peak=((12, 2),), high=(7, 9), year_round=True,
        states=("West Bengal", "Odisha", "Gujarat"),
        drivers=("perishable", "weather"),
    ),
    Season(
        "Green Chilli",
        "Green chilli prices are highly volatile: they rise in summer and when monsoon "
        "rain disrupts supply, and fall during peak winter arrivals.",
        peak=((12, 2),), high=(5, 8),
        drivers=("perishable", "weather"),
    ),
    Season(
        "Capsicum",
        "Capsicum comes from the plains in winter and from the hills of Himachal "
        "Pradesh in summer and the monsoon; polyhouse crops fill the gaps. It is "
        "perishable, so a few days of heavy arrivals pull the price down sharply.",
        year_round=True,
        drivers=("perishable", "weather"),
    ),
    Season(
        "Bhindi(Ladies Finger)",
        "Bhindi is a summer and rainy-season vegetable: arrivals are heaviest from May "
        "to August and prices are lowest then. It is scarce and dear in the north "
        "Indian winter.",
        peak=((5, 8),), high=(12, 2),
        states=("Gujarat", "West Bengal", "Bihar"),
        drivers=("perishable",),
    ),
    Season(
        "Peas Wet",
        "Green peas are a winter vegetable, cheapest from December to February when "
        "arrivals peak in north India.",
        peak=((12, 2),),
        states=("Uttar Pradesh", "Madhya Pradesh", "Punjab"),
        drivers=("perishable",),
    ),
    Season(
        "Carrot",
        "Carrot is a winter crop in the plains, cheapest from December to February "
        "when arrivals peak in north India.",
        peak=((12, 2),),
        states=("Haryana", "Punjab", "Uttar Pradesh"),
        drivers=("perishable",),
    ),
    Season(
        "Raddish",
        "Radish arrives through much of the year but is most plentiful and cheapest in "
        "winter, from November to January.",
        peak=((11, 1),), year_round=True,
        drivers=("perishable",),
    ),
    Season(
        "Cucumbar(Kheera)",
        "Cucumber is a summer and rainy-season crop, with arrivals from March to "
        "August; demand also peaks in the hot months.",
        season=((3, 8),),
        drivers=("perishable", "weather"),
    ),
    Season(
        "Bottle gourd",
        "Bottle gourd is a summer and rainy-season vegetable, arriving from April to "
        "October; winter supplies are thin and dearer.",
        season=((4, 10),),
        drivers=("perishable", "weather"),
    ),
    Season(
        "Bitter gourd",
        "Bitter gourd arrives mainly from April to September; supplies are thin and "
        "prices higher in winter.",
        season=((4, 9),),
        drivers=("perishable",),
    ),
    Season(
        "Pumpkin",
        "Pumpkin arrives through the year and keeps for weeks, so its price is "
        "steadier than that of most vegetables.",
        year_round=True,
    ),
    Season(
        "Pointed gourd (Parval)",
        "Parwal is grown mainly in Bihar, West Bengal and Uttar Pradesh. It is costly "
        "when the season opens in March-April and cheapest from June to August, when "
        "arrivals peak.",
        season=((3, 10),), peak=((6, 8),), high=(3, 4),
        states=("Bihar", "West Bengal", "Uttar Pradesh"),
        drivers=("perishable",),
    ),
    Season(
        "Spinach",
        "Spinach is cheapest in winter, from December to February. Like all leafy "
        "vegetables it becomes scarce and dear in the heat and during heavy rain.",
        peak=((12, 2),), high=(6, 8),
        drivers=("perishable", "weather"),
    ),
    Season(
        "Methi(Leaves)",
        "Fresh methi is a winter crop, cheapest from December to February; it is "
        "scarce and dear in summer and the monsoon.",
        peak=((12, 2),), high=(6, 8),
        drivers=("perishable", "weather"),
    ),
    Season(
        "Coriander(Leaves)",
        "Green coriander is plentiful and cheap in winter and becomes very dear in "
        "summer and during the monsoon, when heat and rain damage the crop.",
        peak=((12, 2),), high=(6, 8),
        drivers=("perishable", "weather"),
    ),
    Season(
        "Drumstick",
        "Drumstick comes mostly from Tamil Nadu, Karnataka and Andhra Pradesh. The "
        "main harvest is from March to May; it is scarce and very dear in the winter "
        "months.",
        peak=((3, 5),), high=(11, 1),
        states=("Tamil Nadu", "Karnataka", "Andhra Pradesh"),
        drivers=("weather",),
    ),
    Season(
        "Sweet Potato",
        "Sweet potato is harvested from November to February, with Odisha, West Bengal "
        "and Uttar Pradesh the main growers; demand rises around winter festivals and "
        "fasts.",
        peak=((11, 2),),
        states=("Odisha", "West Bengal", "Uttar Pradesh"),
        drivers=("festival",),
    ),
    Season(
        "Tapioca",
        "Tapioca is grown mainly in Tamil Nadu and Kerala. Much of the Tamil Nadu crop "
        "is bought by sago and starch factories around Salem, whose demand sets the "
        "price.",
        states=("Tamil Nadu", "Kerala"),
        drivers=("industry",),
    ),
    # ------------------------------------------------------------------- spices
    Season(
        "Garlic",
        "Garlic is harvested in March-April in Madhya Pradesh and Rajasthan, where "
        "Mandsaur and Neemuch are leading markets. Prices are lowest at harvest and can "
        "swing sharply over the year as stored stock is released.",
        peak=((3, 5),),
        states=("Madhya Pradesh", "Rajasthan"),
        drivers=("stocks", "crop_size"),
    ),
    Season(
        "Ginger(Green)",
        "Fresh ginger is harvested from December to March, and prices swing widely "
        "from year to year with acreage and stocks.",
        peak=((12, 3),),
        drivers=("crop_size", "stocks"),
    ),
    Season(
        "Turmeric",
        "Turmeric is harvested from January to April; Erode, Sangli, Nizamabad and "
        "Warangal are the main markets. Fresh arrivals in February-April pressure "
        "prices, and the stock carried over from the previous year strongly affects "
        "the season's price.",
        peak=((2, 4),),
        states=("Telangana", "Maharashtra", "Tamil Nadu"),
        drivers=("stocks", "export"),
    ),
    Season(
        "Dry Chillies",
        "Dry chilli arrivals run from January to April, with Guntur in Andhra Pradesh "
        "the largest market. Prices react to export demand and to cold-storage stocks, "
        "and often firm up after the arrival peak.",
        peak=((1, 4),),
        states=("Andhra Pradesh", "Telangana"),
        drivers=("export", "stocks"),
    ),
    Season(
        "Cumin Seed(Jeera)",
        "Cumin is a rabi crop of Gujarat and Rajasthan harvested in February-March, "
        "with Unjha the benchmark market. Prices are volatile and depend heavily on "
        "the size of the crop and export demand.",
        peak=((3, 4),),
        states=("Gujarat", "Rajasthan"),
        drivers=("crop_size", "export", "weather"),
    ),
    Season(
        "Cardamoms",
        "Small cardamom is harvested from August to February in Kerala, Karnataka and "
        "Tamil Nadu and sold through Spices Board e-auctions. Prices dip at the peak of "
        "harvest, from October to December, and move with export demand and rainfall "
        "in the hills.",
        season=((8, 2),), peak=((10, 12),),
        states=("Kerala", "Karnataka", "Tamil Nadu"),
        drivers=("export", "weather"),
    ),
    Season(
        "Isabgul (Psyllium)",
        "Isabgol is a rabi crop of Rajasthan and Gujarat harvested in March-April, "
        "with Unjha the main market. Most of it is exported, and rain at harvest can "
        "ruin the crop and lift prices.",
        peak=((3, 5),),
        states=("Rajasthan", "Gujarat"),
        drivers=("export", "weather"),
    ),
    Season(
        "Black pepper",
        "Black pepper is harvested from December to March in Karnataka and Kerala. "
        "The price follows the international market and cheaper imports.",
        season=((12, 3),),
        states=("Karnataka", "Kerala"),
        drivers=("world", "import"),
    ),
    # ------------------------------------------------------------------- fruits
    Season(
        "Banana",
        "Banana arrives throughout the year, with Jalgaon in Maharashtra, Andhra "
        "Pradesh, Tamil Nadu and Gujarat the major sources. Prices rise in the "
        "festival season and the summer months, when demand peaks.",
        year_round=True,
        states=("Andhra Pradesh", "Maharashtra", "Gujarat", "Tamil Nadu"),
        drivers=("festival",),
    ),
    Season(
        "Mango",
        "Mango arrives from March in the south and runs to July-August in the north; "
        "prices fall as the main varieties reach peak arrivals in May-June.",
        season=((3, 7),), peak=((5, 6),),
        states=("Uttar Pradesh", "Andhra Pradesh", "Bihar", "Karnataka"),
        drivers=("quality", "weather", "export"),
    ),
    Season(
        "Apple",
        "Indian apples come from Jammu and Kashmir and Himachal Pradesh and are "
        "harvested from July to October. Prices are lowest in the peak harvest months "
        "and rise as cold-stored fruit is released over winter and spring.",
        peak=((8, 10),), high=(3, 6),
        states=("Jammu and Kashmir", "Himachal Pradesh", "Uttarakhand"),
        drivers=("stocks", "import", "quality"),
    ),
    Season(
        "Grapes",
        "Table grapes from Nashik and Sangli arrive from January to April, with prices "
        "lowest at the March-April peak; export demand sets the price for the best "
        "lots.",
        season=((1, 4),), peak=((3, 4),),
        states=("Maharashtra", "Karnataka"),
        drivers=("export", "weather"),
    ),
    Season(
        "Pomegranate",
        "Pomegranate, grown mainly around Solapur, Nashik and Ahilyanagar in "
        "Maharashtra, arrives over several flowering seasons, so some fruit is in the "
        "market most of the year; prices depend heavily on fruit quality and export "
        "demand.",
        year_round=True,
        states=("Maharashtra", "Gujarat", "Karnataka"),
        drivers=("quality", "export"),
    ),
    Season(
        "Orange",
        "Nagpur oranges arrive in two flushes, the ambia crop from October to December "
        "and the mrig crop from February to April; prices fall during peak arrivals.",
        peak=((10, 12), (2, 4)),
        states=("Maharashtra", "Madhya Pradesh"),
        drivers=("quality",),
    ),
    Season(
        "Mousambi(Sweet Lime)",
        "Mosambi is grown mainly in Maharashtra, Telangana and Andhra Pradesh. Fruit "
        "size and juice content decide the price.",
        states=("Maharashtra", "Telangana", "Andhra Pradesh"),
        drivers=("quality",),
    ),
    Season(
        "Lemon",
        "Lemon bears through the year, but demand peaks in summer and prices are "
        "usually highest from March to June. They are lowest from July to October, "
        "when the main crop arrives.",
        peak=((7, 10),), high=(3, 6), year_round=True,
        states=("Andhra Pradesh", "Gujarat", "Maharashtra"),
    ),
    Season(
        "Papaya",
        "Papaya is harvested through the year, with Andhra Pradesh and Gujarat the "
        "leading states, so prices are steadier than for seasonal fruit.",
        year_round=True,
        states=("Andhra Pradesh", "Gujarat"),
        drivers=("perishable",),
    ),
    Season(
        "Guava",
        "Guava has two main crops: a rainy-season crop in August-September and a "
        "winter crop from December to February. The winter fruit is of better quality "
        "and fetches a better price.",
        season=((8, 9), (12, 2)),
        states=("Uttar Pradesh", "Madhya Pradesh", "Bihar"),
        drivers=("quality",),
    ),
    Season(
        "Water Melon",
        "Watermelon is a summer fruit, arriving from March to June; prices are lowest "
        "at the peak in April-May.",
        season=((3, 6),), peak=((4, 5),),
    ),
    Season(
        "Kinnow",
        "Kinnow is harvested from December to February in Punjab, Rajasthan and "
        "Haryana; prices are lowest at the peak of the harvest.",
        peak=((12, 2),),
        states=("Punjab", "Rajasthan", "Haryana"),
        drivers=("quality",),
    ),
    Season(
        "Litchi",
        "Litchi has a very short season, from late May through June, with Bihar — "
        "Muzaffarpur above all — the main source. It spoils within days, so it must be "
        "sold at once.",
        peak=((5, 6),),
        states=("Bihar", "West Bengal", "Jharkhand"),
        drivers=("perishable", "weather"),
    ),
    Season(
        "Pineapple",
        "Pineapple's main season is June to August, from West Bengal, Assam and "
        "Tripura; Kerala supplies fruit through much of the year.",
        peak=((6, 8),),
        states=("West Bengal", "Assam", "Tripura", "Kerala"),
        drivers=("perishable",),
    ),
    # --------------------------------------------------------------- plantation
    Season(
        "Coconut",
        "Coconut arrives year-round from Kerala, Karnataka and Tamil Nadu, and its "
        "price moves with copra and coconut-oil prices.",
        year_round=True,
        states=("Kerala", "Karnataka", "Tamil Nadu"),
        drivers=("oil", "festival"),
    ),
    Season(
        "Copra",
        "Copra prices follow coconut oil and are supported by MSP procurement for "
        "milling and ball copra; they fall in peak harvest months and firm up when "
        "supply tightens.",
        year_round=True,
        states=("Kerala", "Tamil Nadu", "Karnataka"),
        drivers=("oil", "msp"),
    ),
    Season(
        "Arecanut(Betelnut/Supari)",
        "Arecanut comes mostly from Karnataka, with Kerala and Assam next. The price "
        "depends on the type and grade of the nut and on imports, which the government "
        "restricts with a minimum import price.",
        states=("Karnataka", "Kerala", "Assam"),
        drivers=("quality", "import"),
    ),
    # ------------------------------------------ added in the December 2026 pass
    # Windows are given only where the pattern holds across the main growing
    # states; elsewhere the note carries what is known and the window is empty.
    Season(
        "Kulthi(Horse Gram)",
        "Horse gram is a hardy pulse of dry land, grown mainly in Karnataka, Tamil Nadu, "
        "Odisha and Andhra Pradesh and harvested from November to February. Much of it is "
        "used as cattle feed, so feed demand moves its price.",
        season=((11, 2),),
        states=("Karnataka", "Tamil Nadu", "Odisha", "Andhra Pradesh"),
        drivers=("feed",),
    ),
    Season(
        "Cowpea (Lobia/Karamani)",
        "Cowpea (lobia) is grown as a kharif and as a summer pulse, mainly in Rajasthan, "
        "Karnataka, Maharashtra and Tamil Nadu, so grain arrives at more than one time of "
        "year. Its price tends to follow the other pulses.",
        states=("Rajasthan", "Karnataka", "Maharashtra", "Tamil Nadu"),
        drivers=("crop_size",),
    ),
    Season(
        "Linseed",
        "Linseed (alsi) is a rabi oilseed harvested from March to May, mainly in Madhya "
        "Pradesh, Uttar Pradesh, Chhattisgarh and Jharkhand. It has no MSP; the price "
        "follows edible and industrial oil demand.",
        season=((3, 5),),
        states=("Madhya Pradesh", "Uttar Pradesh", "Chhattisgarh", "Jharkhand"),
        drivers=("oil",),
    ),
    Season(
        "Niger Seed (Ramtil)",
        "Niger seed (ramtil) is a kharif oilseed of tribal and hill areas in Odisha, Madhya "
        "Pradesh, Chhattisgarh and Jharkhand, harvested from November to January. It is "
        "one of the 22 crops with a Minimum Support Price, and much of the crop is "
        "exported as bird feed.",
        season=((11, 1),),
        states=("Odisha", "Madhya Pradesh", "Chhattisgarh", "Jharkhand"),
        drivers=("msp", "export"),
    ),
    Season(
        "Safflower",
        "Safflower is a rabi oilseed of Maharashtra and Karnataka, harvested from February "
        "to April. It is one of the 22 crops with a Minimum Support Price; the area under "
        "it is small, so a few mandis such as Solapur and Latur set the price.",
        season=((2, 4),),
        states=("Maharashtra", "Karnataka"),
        drivers=("msp", "oil"),
    ),
    Season(
        "Guar Seed(Cluster Beans Seed)",
        "Guar is a kharif crop of Rajasthan, Haryana and Gujarat, harvested from October "
        "to December. The seed is processed into guar gum, much of it exported to the oil "
        "and gas industry, so export orders swing the price widely.",
        season=((10, 12),),
        states=("Rajasthan", "Haryana", "Gujarat"),
        drivers=("export", "industry"),
    ),
    Season(
        "Corriander seed",
        "Coriander seed (dhania) is a rabi spice harvested from February to April, mainly "
        "in Rajasthan and Madhya Pradesh, with Ramganj Mandi in Kota district the leading "
        "market, and in Gujarat. Prices are softest when the new crop arrives.",
        season=((2, 4),),
        states=("Rajasthan", "Madhya Pradesh", "Gujarat"),
        drivers=("crop_size", "export"),
    ),
    Season(
        "Soanf",
        "Fennel (saunf) is a rabi spice of Gujarat and Rajasthan harvested from February "
        "to April; Unjha in Mehsana district is the main market. Colour and grain size "
        "decide the price of a lot.",
        season=((2, 4),),
        states=("Gujarat", "Rajasthan"),
        drivers=("quality", "export"),
    ),
    Season(
        "Ajwan",
        "Ajwain is a rabi spice of Rajasthan, Gujarat and Madhya Pradesh harvested from "
        "February to May; Neemuch, Jodhpur and Unjha are among its markets. A short crop "
        "can move its price sharply.",
        season=((2, 5),),
        states=("Rajasthan", "Gujarat", "Madhya Pradesh"),
        drivers=("crop_size", "quality"),
    ),
    Season(
        "Methi Seeds",
        "Fenugreek seed is a rabi spice of Rajasthan, Madhya Pradesh and Gujarat, "
        "harvested from February to April.",
        season=((2, 4),),
        states=("Rajasthan", "Madhya Pradesh", "Gujarat"),
        drivers=("crop_size",),
    ),
    Season(
        "Ginger(Dry)",
        "Dry ginger (sonth) is made by drying mature ginger, mostly in Kerala and the "
        "north-east. Its price follows the fresh ginger crop and export demand, and good "
        "colour and dryness fetch a premium.",
        states=("Kerala", "Assam", "Meghalaya"),
        drivers=("export", "quality"),
    ),
    Season(
        "Tamarind Fruit",
        "Tamarind is gathered from trees from January to April, mainly in Tamil Nadu, "
        "Karnataka, Andhra Pradesh and Chhattisgarh, and keeps for months once de-seeded, "
        "so stocks are sold through the year.",
        season=((1, 4),),
        states=("Tamil Nadu", "Karnataka", "Andhra Pradesh", "Chhattisgarh"),
        drivers=("stocks", "quality"),
    ),
    Season(
        "Cluster beans",
        "Cluster beans (gwar phali) are a summer and rainy-season vegetable; supplies are "
        "thin and prices higher in winter.",
        drivers=("perishable", "weather"),
    ),
    Season(
        "Beans",
        "Beans arrive from the plains in winter and from hill areas in summer and the "
        "monsoon, so the source changes through the year; like all green vegetables they "
        "spoil fast and their price swings with the weather.",
        drivers=("perishable", "weather"),
    ),
    Season(
        "Ridgeguard(Tori)",
        "Ridge gourd (tori) is a summer and rainy-season vegetable, arriving from about "
        "April to September; winter supplies are thin and dearer.",
        drivers=("perishable", "weather"),
    ),
    Season(
        "Tinda",
        "Tinda is a summer vegetable of north India, most plentiful from March to June.",
        drivers=("perishable", "weather"),
    ),
    Season(
        "Colacasia",
        "Colocasia (arbi) is dug from the end of the monsoon into winter, and keeps for a "
        "few weeks, so its price is steadier than that of leafy vegetables.",
        drivers=("perishable",),
    ),
    Season(
        "Elephant Yam (Suran)",
        "Elephant foot yam (suran) is dug from about November to February and stores well, "
        "and demand rises around Diwali and winter festivals.",
        drivers=("festival", "stocks"),
    ),
    Season(
        "Beetroot",
        "Beetroot is mostly a winter crop in the plains and is grown through the year in "
        "the cooler hill districts of Karnataka and Tamil Nadu.",
        drivers=("perishable", "weather"),
    ),
    Season(
        "Mint(Pudina)",
        "Fresh mint is sold through the year; like other leafy crops it is scarce and dear "
        "in the heat and during heavy rain.",
        year_round=True,
        drivers=("perishable", "weather"),
    ),
    Season(
        "Mushrooms",
        "Button mushroom is grown in controlled rooms all year, with more seasonal growers "
        "in the cool months; it spoils within days, so lots must be sold fresh.",
        year_round=True,
        drivers=("perishable",),
    ),
    Season(
        "Turnip",
        "Turnip is a winter vegetable of north India, in the market from about November "
        "to February.",
        season=((11, 2),),
        drivers=("perishable",),
    ),
    Season(
        "Little gourd (Kundru)",
        "Ivy gourd (kundru, tondli) bears through most of the year in the east and the "
        "south, with heavier arrivals in the summer and monsoon months.",
        drivers=("perishable", "weather"),
    ),
    Season(
        "Chikoos(Sapota)",
        "Sapota (chiku) bears through much of the year, with Gujarat, Maharashtra and "
        "Karnataka the main sources; it ripens fast after picking, so it is sold quickly.",
        year_round=True,
        states=("Gujarat", "Maharashtra", "Karnataka"),
        drivers=("perishable",),
    ),
    Season(
        "Custard Apple (Sharifa)",
        "Custard apple (sitaphal) is a post-monsoon fruit, in the market from about August "
        "to November, mainly from Maharashtra, Andhra Pradesh and Madhya Pradesh. It "
        "spoils within days of ripening.",
        season=((8, 11),),
        states=("Maharashtra", "Andhra Pradesh", "Madhya Pradesh"),
        drivers=("perishable",),
    ),
    Season(
        "Amla(Nelli Kai)",
        "Amla is harvested from about November to February, with Uttar Pradesh, where "
        "Pratapgarh is famous for it, the largest grower. Processors of candy, juice and "
        "ayurvedic products are the main buyers.",
        season=((11, 2),),
        states=("Uttar Pradesh",),
        drivers=("industry",),
    ),
    Season(
        "Jack Fruit",
        "Jackfruit is a summer fruit, in the market from about March to July, mostly from "
        "Kerala, Karnataka, West Bengal and the north-east.",
        season=((3, 7),),
        states=("Kerala", "Karnataka", "West Bengal"),
        drivers=("perishable",),
    ),
    Season(
        "Karbuja(Musk Melon)",
        "Muskmelon is a summer fruit, arriving from about March to June from river beds "
        "and fields across north India; it is cheapest at the peak of the season.",
        season=((3, 6),),
        drivers=("perishable", "weather"),
    ),
    Season(
        "Pear(Marasebu)",
        "Pear is harvested from about July to September in Himachal Pradesh, Jammu and "
        "Kashmir and Punjab.",
        season=((7, 9),),
        states=("Himachal Pradesh", "Jammu and Kashmir", "Punjab"),
        drivers=("perishable",),
    ),
    Season(
        "Walnut",
        "Walnut is harvested in September and October in Jammu and Kashmir and Himachal "
        "Pradesh; the kernel colour and whether it is sold in shell decide the price, and "
        "imports compete with the local crop.",
        season=((9, 10),),
        states=("Jammu and Kashmir", "Himachal Pradesh"),
        drivers=("quality", "import"),
    ),
    Season(
        "Raisins",
        "Raisins are made from Thompson Seedless grapes of Sangli, Nashik and Vijayapura "
        "after the grape harvest, and are cold-stored and sold through the year; colour "
        "and size set the price of each lot.",
        states=("Maharashtra", "Karnataka"),
        drivers=("quality", "stocks"),
    ),
    Season(
        "Makhana",
        "Makhana is harvested from ponds from about August to November, almost all of it "
        "in Bihar's Mithila and Seemanchal districts such as Darbhanga, Madhubani and "
        "Purnia. The popped seed is graded by size, and the bigger grades fetch far more.",
        season=((8, 11),),
        states=("Bihar",),
        drivers=("quality",),
    ),
    Season(
        "Cashewnuts",
        "Raw cashew nut is harvested from about February to May in Kerala, Karnataka, "
        "Goa, Maharashtra, Odisha and Andhra Pradesh. Its price follows processors' demand "
        "and imported raw nut from Africa.",
        season=((2, 5),),
        states=("Maharashtra", "Odisha", "Andhra Pradesh", "Kerala", "Karnataka"),
        drivers=("import", "industry"),
    ),
    Season(
        "Jasmine",
        "Jasmine flowers most heavily in the summer months, when prices are lowest; in "
        "winter, flowering falls just as wedding and festival demand rises, and the price "
        "can climb several times over. Madurai is the best-known market.",
        peak=((4, 6),), high=(12, 1),
        states=("Tamil Nadu", "Karnataka"),
        drivers=("perishable", "festival"),
    ),
    Season(
        "Marigold(loose)",
        "Marigold is grown through the year; its price jumps for Dussehra, Diwali and the "
        "wedding season and falls back soon after.",
        year_round=True,
        drivers=("perishable", "festival"),
    ),
)

SEASON_BY_COMMODITY: dict[str, Season] = {row.commodity: row for row in SEASONS}
