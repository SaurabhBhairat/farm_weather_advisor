"""Rule engine: turns a 14-day forecast + crop info into plain-language advice."""
from datetime import datetime

# Rough weekly water need (mm) per crop. Starter values; refine with real agronomy data.
CROPS = {
    "rice": {"weekly_water_mm": 50, "max_safe_temp": 38},
    "wheat": {"weekly_water_mm": 30, "max_safe_temp": 35},
    "cotton": {"weekly_water_mm": 35, "max_safe_temp": 40},
    "sugarcane": {"weekly_water_mm": 45, "max_safe_temp": 40},
    "soybean": {"weekly_water_mm": 30, "max_safe_temp": 36},
    "onion": {"weekly_water_mm": 25, "max_safe_temp": 35, "rain_sensitive": True},
    "jowar": {"weekly_water_mm": 25, "max_safe_temp": 38},
    "tur": {"weekly_water_mm": 25, "max_safe_temp": 36},
    "maize": {"weekly_water_mm": 35, "max_safe_temp": 37},
    "tomato": {"weekly_water_mm": 30, "max_safe_temp": 35, "rain_sensitive": True},
}

LANGS = ("en", "hi", "mr")

# Crop names as they appear inside the sentences.
CROP_NAMES = {
    "en": {
        "rice": "rice",
        "wheat": "wheat",
        "cotton": "cotton",
        "sugarcane": "sugarcane",
        "soybean": "soybean",
        "onion": "onion",
        "jowar": "jowar",
        "tur": "tur",
        "maize": "maize",
        "tomato": "tomato",
    },
    "hi": {
        "rice": "धान",
        "wheat": "गेहूं",
        "cotton": "कपास",
        "sugarcane": "गन्ना",
        "soybean": "सोयाबीन",
        "onion": "प्याज",
        "jowar": "ज्वार",
        "tur": "अरहर (तूर)",
        "maize": "मक्का",
        "tomato": "टमाटर",
    },
    "mr": {
        "rice": "भात",
        "wheat": "गहू",
        "cotton": "कापूस",
        "sugarcane": "ऊस",
        "soybean": "सोयाबीन",
        "onion": "कांदा",
        "jowar": "ज्वारी",
        "tur": "तूर",
        "maize": "मका",
        "tomato": "टोमॅटो",
    },
}

# Every advice sentence, once per language. {name} parts are filled in below.
MESSAGES = {
    "heavy": {
        "en": "Heavy rain ({mm} mm) expected on {day}. Clear field drains and avoid fertilizer or spraying before it.",
        "hi": "{day} को भारी बारिश ({mm} मिमी) की संभावना है। खेत की नालियां साफ करें और इससे पहले खाद या छिड़काव न करें।",
        "mr": "{day} रोजी जोरदार पाऊस ({mm} मिमी) अपेक्षित आहे. शेतातील चर साफ करा आणि त्यापूर्वी खत किंवा फवारणी करू नका.",
    },
    "delicate_rain": {
        "en": "Rain ({mm} mm) expected on {day}. {crop} is sensitive to fungal rot—avoid irrigation, cover harvested produce, and plan a preventive fungicide spray after rain.",
        "hi": "{day} को बारिश ({mm} मिमी) की संभावना है। {crop} में फफूंद सड़न का खतरा है—सिंचाई रोकें, कटी उपज ढकें और बारिश के बाद फफूंदनाशी का छिड़काव करें।",
        "mr": "{day} रोजी पाऊस ({mm} मिमी) अपेक्षित आहे. {crop} पिकावर करपा व सड रोगाचा धोका आहे—सिंचन थांबवा, काढलेला माल झाका आणि पावसानंतर बुरशीनाशक फवारणी करा.",
    },
    "dry": {
        "en": "A dry spell of about {n} days is likely. Store water now and irrigate early morning or evening.",
        "hi": "लगभग {n} दिन सूखा रहने की संभावना है। अभी पानी जमा करें और सुबह जल्दी या शाम को सिंचाई करें।",
        "mr": "सुमारे {n} दिवस कोरडा कालावधी राहण्याची शक्यता आहे. आत्ताच पाणी साठवा आणि पहाटे किंवा संध्याकाळी सिंचन करा.",
    },
    "need": {
        "en": "Expected rain this week is {exp} mm but {crop} needs about {need} mm. Plan to irrigate roughly {gap} mm.",
        "hi": "इस हफ्ते अनुमानित बारिश {exp} मिमी है, लेकिन {crop} को लगभग {need} मिमी चाहिए। लगभग {gap} मिमी सिंचाई की योजना बनाएं।",
        "mr": "या आठवड्यात अपेक्षित पाऊस {exp} मिमी आहे, पण {crop} पिकाला सुमारे {need} मिमी लागते. सुमारे {gap} मिमी सिंचनाचे नियोजन करा.",
    },
    "enough": {
        "en": "Expected rain this week ({exp} mm) covers the {need} mm {crop} needs. You can hold off on irrigation.",
        "hi": "इस हफ्ते अनुमानित बारिश ({exp} मिमी) {crop} की {need} मिमी जरूरत पूरी कर देगी। सिंचाई रोक सकते हैं।",
        "mr": "या आठवड्यात अपेक्षित पाऊस ({exp} मिमी) {crop} पिकाच्या {need} मिमी गरजेइतका आहे. सिंचन थांबवू शकता.",
    },
    "hot": {
        "en": "{n} very hot days coming (above {t}°C). Mulch the soil and irrigate in the evening to reduce heat stress.",
        "hi": "{n} बहुत गर्म दिन आ रहे हैं ({t}°C से ऊपर)। मिट्टी पर मल्चिंग करें और गर्मी का असर कम करने के लिए शाम को सिंचाई करें।",
        "mr": "{n} अतिशय उष्ण दिवस येत आहेत ({t}°से पेक्षा जास्त). जमिनीवर आच्छादन (मल्चिंग) करा आणि उष्णतेचा ताण कमी करण्यासाठी संध्याकाळी सिंचन करा.",
    },
    "cold": {
        "en": "Very cold nights ahead. Cover young plants and irrigate lightly in the evening to reduce frost damage.",
        "hi": "आगे रातें बहुत ठंडी रहेंगी। छोटे पौधों को ढकें और पाले से बचाव के लिए शाम को हल्की सिंचाई करें।",
        "mr": "पुढे रात्री खूप थंड असतील. लहान रोपे झाका आणि दंवामुळे होणारे नुकसान कमी करण्यासाठी संध्याकाळी हलके सिंचन करा.",
    },
    "none": {
        "en": "No major weather risks in the next two weeks.",
        "hi": "अगले दो हफ्तों में मौसम का कोई बड़ा खतरा नहीं है।",
        "mr": "पुढील दोन आठवड्यांत हवामानाचा कोणताही मोठा धोका नाही.",
    },
}


def generate_advice(crop_name, daily, lang="en"):
    """daily: dict with lists 'time', 'rain', 'tmax', 'tmin' (14 days)."""
    if lang not in LANGS:
        lang = "en"
    crop = CROPS[crop_name]
    crop_label = CROP_NAMES[lang][crop_name]

    def say(key, **values):
        return MESSAGES[key][lang].format(**values)

    advice = []

    rain = [r or 0 for r in daily["rain"]]
    tmax = daily["tmax"]
    tmin = daily["tmin"]

    # 1. Heavy rain in the next 3 days -> drainage / protect harvest
    heavy = [(daily["time"][i], rain[i]) for i in range(min(3, len(rain))) if rain[i] >= 40]
    moderate_delicate = [(daily["time"][i], rain[i]) for i in range(min(3, len(rain))) if rain[i] >= 15]
    if heavy:
        day, mm = heavy[0]
        day = datetime.strptime(day, "%Y-%m-%d").strftime("%d-%m-%Y")
        advice.append(("danger", say("heavy", mm=f"{mm:.0f}", day=day)))
    elif crop.get("rain_sensitive") and moderate_delicate:
        day, mm = moderate_delicate[0]
        day = datetime.strptime(day, "%Y-%m-%d").strftime("%d-%m-%Y")
        advice.append(("warning", say("delicate_rain", mm=f"{mm:.0f}", day=day, crop=crop_label.capitalize())))

    # 2. Dry spell detection
    dry_run, longest = 0, 0
    for r in rain:
        dry_run = dry_run + 1 if r < 2 else 0
        longest = max(longest, dry_run)
    if longest >= 7:
        advice.append(("warning", say("dry", n=longest)))

    # 3. Water balance over the next 7 days vs crop need
    expected = sum(rain[:7])
    need = crop["weekly_water_mm"]
    if expected < need:
        advice.append(("warning", say("need", exp=f"{expected:.0f}", crop=crop_label,
                                      need=need, gap=f"{need - expected:.0f}")))
    else:
        advice.append(("ok", say("enough", exp=f"{expected:.0f}", crop=crop_label, need=need)))

    # 4. Heat stress
    hot_days = sum(1 for t in tmax[:7] if t is not None and t > crop["max_safe_temp"])
    if hot_days >= 2:
        advice.append(("danger", say("hot", n=hot_days, t=crop["max_safe_temp"])))

    # 5. Cold / frost risk
    cold = [t for t in tmin[:5] if t is not None and t <= 4]
    if cold:
        advice.append(("danger", say("cold")))

    if not advice:
        advice.append(("ok", say("none")))
    return advice