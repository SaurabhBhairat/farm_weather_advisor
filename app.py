import requests

from datetime import datetime

from flask import Flask, Response, render_template, request

from advice import CROPS, CROP_NAMES, generate_advice

app = Flask(__name__)


@app.template_filter("nice_date")
def nice_date(value):
    return datetime.strptime(value, "%Y-%m-%d").strftime("%d-%m-%Y")


# Marathi uses Devanagari digits: 0123456789 -> ०१२३४५६७८९
DEVANAGARI = str.maketrans("0123456789", "०१२३४५६७८९")


@app.template_filter("dig")
def dig(value, lang):
    """Show numbers in the page language. English stays as it is."""
    text = str(value)
    return text.translate(DEVANAGARI) if lang == "mr" else text


GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
PAST_DAYS = 3

LANGS = ("en", "mr")

# Every word on the page, once per language.
TEXT = {
    "en": {
        "switch": "मराठी",
        "title": "Farm Weather Advisor",
        "place_ph": "Village / town / city",
        "use_loc": "📍 Use my location",
        "finding": "Finding your location...",
        "unit": "°C",
        "required": "Please enter a village or town name",
        "loc_1": "Location permission was denied. Allow it in the browser, or type your place name.",
        "loc_2": "Could not find your location. Type your place name instead.",
        "loc_3": "Finding your location took too long. Try again or type your place name.",
        "no_geo": "This browser cannot share your location. Type your place name instead.",
        "get_advice": "Get advice",
        "listen": "🔊 Listen to advice",
        "stop": "⏹ Stop",
        "no_voice": "Voice is not supported in this browser",
        "voice_fallback": "",
        "voice_none": "",
        "advice_for": "Advice for {name}",
        "current": "Current temperature",
        "last3": "Last 3 days",
        "fc14": "14-day forecast",
        "th_date": "Date",
        "th_rain": "Rain (mm)",
        "th_max": "Max °C",
        "th_min": "Min °C",
        "your_location": "Your location",
        "err_not_found": "Couldn't find '{place}'. Try a nearby town or city.",
        "err_gps": "Could not read your location. Please search by place name.",
        "err_net": "Weather service is unreachable right now. Please try again.",
    },
    "mr": {
        "switch": "English",
        "title": "शेती हवामान सल्लागार",
        "place_ph": "गाव / शहर",
        "use_loc": "📍 माझे स्थान वापरा",
        "finding": "तुमचे स्थान शोधत आहे...",
        "unit": "°से",
        "required": "कृपया गाव किंवा शहराचे नाव टाका",
        "loc_1": "स्थानाची परवानगी नाकारली गेली. ब्राउझरमध्ये परवानगी द्या किंवा गावाचे नाव टाका.",
        "loc_2": "तुमचे स्थान मिळू शकले नाही. कृपया गावाचे नाव टाका.",
        "loc_3": "स्थान शोधायला खूप वेळ लागला. पुन्हा प्रयत्न करा किंवा गावाचे नाव टाका.",
        "no_geo": "हा ब्राउझर तुमचे स्थान देऊ शकत नाही. कृपया गावाचे नाव टाका.",
        "get_advice": "सल्ला मिळवा",
        "listen": "🔊 सल्ला ऐका",
        "stop": "⏹ थांबवा",
        "no_voice": "या ब्राउझरमध्ये आवाज उपलब्ध नाही",
        "voice_fallback": "या संगणकावर मराठी आवाज नाही, म्हणून हिंदी आवाजात ऐकवत आहे.",
        "voice_none": "या संगणकावर मराठी आवाज उपलब्ध नाही. Microsoft Edge ब्राउझर किंवा अँड्रॉइड फोन वापरून पहा.",
        "advice_for": "{name} साठी सल्ला",
        "current": "सध्याचे तापमान",
        "last3": "मागील ३ दिवस",
        "fc14": "१४ दिवसांचा अंदाज",
        "th_date": "तारीख",
        "th_rain": "पाऊस (मिमी)",
        "th_max": "कमाल °से",
        "th_min": "किमान °से",
        "your_location": "तुमचे स्थान",
        "err_not_found": "'{place}' सापडले नाही. जवळचे गाव किंवा शहर वापरून पहा.",
        "err_gps": "तुमचे स्थान वाचता आले नाही. कृपया नावाने शोधा.",
        "err_net": "हवामान सेवा सध्या उपलब्ध नाही. कृपया पुन्हा प्रयत्न करा.",
    },
}


def find_location(name, lang="en"):
    # "language" makes the API return the place and country name in Marathi when it can.
    r = requests.get(GEOCODE_URL, params={"name": name, "count": 1, "language": lang}, timeout=10)
    r.raise_for_status()
    results = r.json().get("results")
    if not results:
        return None
    top = results[0]
    return {"name": top["name"], "country": top.get("country", ""),
            "lat": top["latitude"], "lon": top["longitude"]}


def gps_location(lat_raw, lon_raw):
    """Build a location from the phone's GPS coordinates, so geocoding is skipped."""
    try:
        lat, lon = float(lat_raw), float(lon_raw)
    except ValueError:
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    lat, lon = round(lat, 3), round(lon, 3)
    return {"name": "", "country": "", "lat": lat, "lon": lon}


def get_forecast(lat, lon):
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m",
        "daily": "precipitation_sum,temperature_2m_max,temperature_2m_min",
        "timezone": "auto",
        "past_days": PAST_DAYS,
        "forecast_days": 14,
    }
    r = requests.get(FORECAST_URL, params=params, timeout=10)
    r.raise_for_status()
    data = r.json()
    d = data["daily"]
    n = PAST_DAYS
    return {
        "time": d["time"][n:],
        "rain": d["precipitation_sum"][n:],
        "tmax": d["temperature_2m_max"][n:],
        "tmin": d["temperature_2m_min"][n:],
        "current_temp": data["current"]["temperature_2m"],
        "past": list(zip(d["time"][:n], d["precipitation_sum"][:n],
                         d["temperature_2m_max"][:n], d["temperature_2m_min"][:n])),
    }


@app.route("/", methods=["GET", "POST"])
def index():
    # The language button sends "switch_lang"; normal submits carry the current "lang".
    lang = request.form.get("switch_lang") or request.form.get("lang") or request.args.get("lang", "en")
    if lang not in LANGS:
        lang = "en"
    t = TEXT[lang]
    context = {"crops": list(CROPS), "crop_names": CROP_NAMES[lang], "lang": lang, "t": t,
               "error": None, "result": None}

    if request.method == "POST":
        place = request.form.get("place", "").strip()
        crop = request.form.get("crop", "rice")
        lat_raw = request.form.get("lat", "").strip()
        lon_raw = request.form.get("lon", "").strip()
        switching = bool(request.form.get("switch_lang"))
        context.update(place=place, selected_crop=crop)

        # Pressing the language button with nothing typed just changes the language.
        if switching and not place and not (lat_raw and lon_raw):
            return render_template("index.html", **context)

        try:
            if lat_raw and lon_raw:
                # Coordinates came from the phone's GPS: skip the geocoding API.
                loc = gps_location(lat_raw, lon_raw)
                if loc is None:
                    context["error"] = t["err_gps"]
                else:
                    loc["name"] = f'{t["your_location"]} ({loc["lat"]}, {loc["lon"]})'
                    context.update(lat=loc["lat"], lon=loc["lon"])
            else:
                loc = find_location(place, lang)
                if loc is None:
                    context["error"] = t["err_not_found"].format(place=place)
            if loc is not None:
                daily = get_forecast(loc["lat"], loc["lon"])
                context["result"] = {
                    "location": loc,
                    "current_temp": daily["current_temp"],
                    "past": daily["past"],
                    "advice": generate_advice(crop, daily, lang),
                    "days": list(zip(daily["time"], daily["rain"], daily["tmax"], daily["tmin"])),
                }
        except requests.RequestException:
            context["error"] = t["err_net"]
    return render_template("index.html", **context)

@app.route("/manifest.json")
def manifest():
    return {
        "name": "Farm Weather Advisor",
        "short_name": "FarmWeather",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#f5f5f7",
        "theme_color": "#166534",
        "icons": [
            {"src": "/icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any maskable"}
        ],
    }


@app.route("/icon.svg")
def app_icon():
    svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
      <rect width="128" height="128" rx="28" fill="#166534"/>
      <circle cx="88" cy="38" r="14" fill="#facc15"/>
      <path d="M24 94c18-16 38-16 56 0 10-8 20-8 28 0v14H24z" fill="#22c55e"/>
      <path d="M52 94V52m0 14c-10-4-16-12-16-20 8 0 14 6 16 20zm0 8c10-4 16-12 16-20-8 0-14 6-16 20z"
            stroke="#ffffff" stroke-width="5" stroke-linecap="round" fill="none"/>
    </svg>"""
    return Response(svg, mimetype="image/svg+xml")


@app.route("/sw.js")
def service_worker():
    js = """
    self.addEventListener('install', () => self.skipWaiting());
    self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
    self.addEventListener('fetch', (e) => {
      if (e.request.method === 'GET') {
        e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
      }
    });
    """
    return Response(js, mimetype="application/javascript")

if __name__ == "__main__":
    app.run(debug=True)