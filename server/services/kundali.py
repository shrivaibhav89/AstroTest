from __future__ import annotations

from datetime import datetime, timedelta, timezone
from math import floor

import swisseph as swe

from server.schemas import KundaliRequest
from server.services.gemini_chat import generate_gemini_answer

PLANETS = [
    ("sun", "सूर्य", swe.SUN),
    ("moon", "चंद्र", swe.MOON),
    ("mars", "मंगल", swe.MARS),
    ("mercury", "बुध", swe.MERCURY),
    ("jupiter", "गुरु", swe.JUPITER),
    ("venus", "शुक्र", swe.VENUS),
    ("saturn", "शनि", swe.SATURN),
    ("rahu", "राहु", swe.MEAN_NODE),
]

PLANET_BY_KEY = {key: {"name": name, "swe_id": swe_id} for key, name, swe_id in PLANETS}

SIGN_LORDS = [
    "mars",
    "venus",
    "mercury",
    "moon",
    "sun",
    "mercury",
    "venus",
    "mars",
    "jupiter",
    "saturn",
    "saturn",
    "jupiter",
]

VIMSHOTTARI_ORDER = [
    ("ketu", "केतु", 7),
    ("venus", "शुक्र", 20),
    ("sun", "सूर्य", 6),
    ("moon", "चंद्र", 10),
    ("mars", "मंगल", 7),
    ("rahu", "राहु", 18),
    ("jupiter", "गुरु", 16),
    ("saturn", "शनि", 19),
    ("mercury", "बुध", 17),
]

PLANET_NATURE = {
    "sun": "क्रूर",
    "moon": "शुभ",
    "mars": "क्रूर",
    "mercury": "मिश्र",
    "jupiter": "शुभ",
    "venus": "शुभ",
    "saturn": "क्रूर",
    "rahu": "छाया",
    "ketu": "छाया",
}

MONTH_NAMES = [
    "जनवरी",
    "फ़रवरी",
    "मार्च",
    "अप्रैल",
    "मई",
    "जून",
    "जुलाई",
    "अगस्त",
    "सितंबर",
    "अक्टूबर",
    "नवंबर",
    "दिसंबर",
]

SIGNS = [
    "मेष",
    "वृषभ",
    "मिथुन",
    "कर्क",
    "सिंह",
    "कन्या",
    "तुला",
    "वृश्चिक",
    "धनु",
    "मकर",
    "कुंभ",
    "मीन",
]

NAKSHATRAS = [
    "अश्विनी",
    "भरणी",
    "कृत्तिका",
    "रोहिणी",
    "मृगशिरा",
    "आर्द्रा",
    "पुनर्वसु",
    "पुष्य",
    "आश्लेषा",
    "मघा",
    "पूर्व फाल्गुनी",
    "उत्तर फाल्गुनी",
    "हस्त",
    "चित्रा",
    "स्वाती",
    "विशाखा",
    "अनुराधा",
    "ज्येष्ठा",
    "मूल",
    "पूर्वाषाढ़ा",
    "उत्तराषाढ़ा",
    "श्रवण",
    "धनिष्ठा",
    "शतभिषा",
    "पूर्व भाद्रपद",
    "उत्तर भाद्रपद",
    "रेवती",
]


def calculate_kundali(payload: KundaliRequest) -> dict:
    local_dt = _parse_local_datetime(payload.date, payload.time, payload.timezone_offset)
    utc_dt = local_dt.astimezone(timezone.utc)
    julian_day = swe.julday(
        utc_dt.year,
        utc_dt.month,
        utc_dt.day,
        utc_dt.hour + utc_dt.minute / 60 + utc_dt.second / 3600,
    )

    swe.set_sid_mode(swe.SIDM_LAHIRI)
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
    ascendant_lon = _ascendant_longitude(julian_day, payload.lat, payload.lon)
    lagna_sign_index = _sign_index(ascendant_lon)

    planets = []
    chart_houses: list[list[str]] = [[] for _ in range(12)]

    for key, hindi_name, swe_id in PLANETS:
        lon = _planet_longitude(julian_day, swe_id, flags)
        sign_index = _sign_index(lon)
        house = _whole_sign_house(sign_index, lagna_sign_index)
        retrograde = _planet_speed(julian_day, swe_id, flags) < 0
        planet = {
            "key": key,
            "name": hindi_name,
            "longitude": round(lon, 4),
            "degree": round(lon % 30, 2),
            "sign": SIGNS[sign_index],
            "signIndex": sign_index + 1,
            "house": house,
            "retrograde": retrograde,
        }
        planets.append(planet)
        chart_houses[house - 1].append(hindi_name + (" व" if retrograde else ""))

    rahu_lon = next(item["longitude"] for item in planets if item["key"] == "rahu")
    ketu_lon = (rahu_lon + 180) % 360
    ketu_sign_index = _sign_index(ketu_lon)
    ketu_house = _whole_sign_house(ketu_sign_index, lagna_sign_index)
    ketu = {
        "key": "ketu",
        "name": "केतु",
        "longitude": round(ketu_lon, 4),
        "degree": round(ketu_lon % 30, 2),
        "sign": SIGNS[ketu_sign_index],
        "signIndex": ketu_sign_index + 1,
        "house": ketu_house,
        "retrograde": True,
    }
    planets.append(ketu)
    chart_houses[ketu_house - 1].append("केतु व")

    moon = next(item for item in planets if item["key"] == "moon")
    nakshatra_index = min(26, floor(moon["longitude"] / (360 / 27)))
    pada = floor((moon["longitude"] % (360 / 27)) / (360 / 108)) + 1
    navamsa = _build_navamsa(planets)

    houses = []
    for house_number in range(1, 13):
        sign_index = (lagna_sign_index + house_number - 1) % 12
        houses.append(
            {
                "house": house_number,
                "sign": SIGNS[sign_index],
                "signIndex": sign_index + 1,
                "planets": chart_houses[house_number - 1],
            }
        )

    house_lords = _build_house_lords(houses, planets)
    aspects = _build_aspects(planets)
    yogas = _detect_yogas(planets, houses, house_lords)
    dasha = _current_vimshottari_dasha(local_dt, moon["longitude"])
    transits = _build_current_transits(flags, lagna_sign_index, moon["signIndex"] - 1)
    monthly_forecast = _build_monthly_forecast(
        payload,
        local_dt,
        flags,
        lagna_sign_index,
        moon["signIndex"] - 1,
        house_lords,
    )
    phaladesh = _build_phaladesh(
        planets,
        houses,
        lagna_sign_index,
        moon,
        house_lords,
        aspects,
        yogas,
        dasha,
        navamsa,
        transits,
    )

    return {
        "person": {
            "name": payload.name,
            "place": payload.place,
            "date": payload.date,
            "time": payload.time,
            "timezoneOffset": payload.timezone_offset,
            "latitude": payload.lat,
            "longitude": payload.lon,
        },
        "summary": {
            "lagna": SIGNS[lagna_sign_index],
            "lagnaDegree": round(ascendant_lon % 30, 2),
            "rashi": moon["sign"],
            "nakshatra": NAKSHATRAS[nakshatra_index],
            "pada": pada,
            "ayanamsa": "लाहिड़ी",
            "zodiac": "निरयन",
            "houseSystem": "Whole Sign",
        },
        "phaladesh": phaladesh,
        "houses": houses,
        "houseLords": house_lords,
        "planets": planets,
        "navamsa": navamsa,
        "aspects": aspects,
        "yogas": yogas,
        "dasha": dasha,
        "transits": transits,
        "monthlyForecast": monthly_forecast,
        "calculation": {
            "localDateTime": local_dt.isoformat(),
            "utcDateTime": utc_dt.isoformat(),
            "julianDay": julian_day,
        },
    }


def answer_kundali_question(chart: dict, question: str) -> dict:
    cleaned = question.strip().lower()
    if not _is_astro_question(cleaned):
        return {
            "question": question,
            "topic": "not_astro",
            "answer": "यह प्रश्न ज्योतिष/कुंडली से संबंधित नहीं है। कृपया कुंडली, दशा, गोचर, विवाह, करियर, धन, स्वास्थ्य, शिक्षा या मासिक फलादेश से जुड़ा प्रश्न पूछें।",
            "evidence": [],
            "suggestions": [
                "मेरे करियर के बारे में बताइए",
                "विवाह कब और कैसा रहेगा?",
                "धन और नौकरी में क्या संकेत हैं?",
                "इस साल स्वास्थ्य कैसा रहेगा?",
            ],
            "source": "validator",
        }
    topic = _detect_question_topic(cleaned)
    answer = _topic_answer(chart, topic)
    evidence = _topic_evidence(chart, topic)
    suggestions = [
        "मेरे करियर के बारे में बताइए",
        "विवाह कब और कैसा रहेगा?",
        "धन और नौकरी में क्या संकेत हैं?",
        "इस साल स्वास्थ्य कैसा रहेगा?",
    ]
    rule_answer = {
        "question": question,
        "topic": topic,
        "answer": answer,
        "evidence": evidence,
        "suggestions": suggestions,
        "source": "rule",
    }
    gemini_answer = generate_gemini_answer(question, chart, rule_answer)
    if gemini_answer:
        rule_answer["answer"] = gemini_answer
        rule_answer["source"] = "gemini"
    return rule_answer
    planets.append(ketu)
    chart_houses[ketu_house - 1].append("केतु व")

    moon = next(item for item in planets if item["key"] == "moon")
    nakshatra_index = min(26, floor(moon["longitude"] / (360 / 27)))
    pada = floor((moon["longitude"] % (360 / 27)) / (360 / 108)) + 1
    navamsa = _build_navamsa(planets)

    houses = []
    for house_number in range(1, 13):
        sign_index = (lagna_sign_index + house_number - 1) % 12
        houses.append(
            {
                "house": house_number,
                "sign": SIGNS[sign_index],
                "signIndex": sign_index + 1,
                "planets": chart_houses[house_number - 1],
            }
        )

    house_lords = _build_house_lords(houses, planets)
    aspects = _build_aspects(planets)
    yogas = _detect_yogas(planets, houses, house_lords)
    dasha = _current_vimshottari_dasha(local_dt, moon["longitude"])
    transits = _build_current_transits(flags, lagna_sign_index, moon["signIndex"] - 1)
    monthly_forecast = _build_monthly_forecast(
        payload,
        local_dt,
        flags,
        lagna_sign_index,
        moon["signIndex"] - 1,
        house_lords,
    )
    phaladesh = _build_phaladesh(
        planets,
        houses,
        lagna_sign_index,
        moon,
        house_lords,
        aspects,
        yogas,
        dasha,
        navamsa,
        transits,
    )

    return {
        "person": {
            "name": payload.name,
            "place": payload.place,
            "date": payload.date,
            "time": payload.time,
            "timezoneOffset": payload.timezone_offset,
            "latitude": payload.lat,
            "longitude": payload.lon,
        },
        "summary": {
            "lagna": SIGNS[lagna_sign_index],
            "lagnaDegree": round(ascendant_lon % 30, 2),
            "rashi": moon["sign"],
            "nakshatra": NAKSHATRAS[nakshatra_index],
            "pada": pada,
            "ayanamsa": "लाहिड़ी",
            "zodiac": "निरयन",
            "houseSystem": "Whole Sign",
        },
        "phaladesh": phaladesh,
        "houses": houses,
        "houseLords": house_lords,
        "planets": planets,
        "navamsa": navamsa,
        "aspects": aspects,
        "yogas": yogas,
        "dasha": dasha,
        "transits": transits,
        "monthlyForecast": monthly_forecast,
        "calculation": {
            "localDateTime": local_dt.isoformat(),
            "utcDateTime": utc_dt.isoformat(),
            "julianDay": julian_day,
        },
    }


def _parse_local_datetime(date_value: str, time_value: str, offset_hours: float) -> datetime:
    naive = datetime.strptime(f"{date_value} {time_value}", "%Y-%m-%d %H:%M")
    offset = timezone(timedelta(hours=offset_hours))
    return naive.replace(tzinfo=offset)


def _detect_question_topic(question: str) -> str:
    checks = [
        ("marriage", ["marriage", "wife", "husband", "love", "shaadi", "vivah", "shadi", "शादी", "विवाह", "पति", "पत्नी", "प्रेम", "लव"]),
        ("wealth", ["money", "wealth", "finance", "business", "income", "धन", "पैसा", "कमाई", "आय", "व्यापार", "बिजनेस"]),
        ("career", ["career", "job", "work", "profession", "नौकरी", "कैरियर", "करियर", "काम", "प्रमोशन"]),
        ("health", ["health", "disease", "fitness", "स्वास्थ्य", "बीमारी", "सेहत", "रोग"]),
        ("dasha", ["dasha", "mahadasha", "period", "दशा", "महादशा", "अंतर्दशा", "समय"]),
        ("monthly", ["month", "monthly", "rashifal", "varsh", "saal", "mahina", "mahine", "konsa month", "kaunsa month", "best month", "achha", "acha", "महीना", "मासिक", "राशिफल", "2026", "2027", "साल"]),
        ("education", ["education", "study", "exam", "पढ़ाई", "शिक्षा", "एग्जाम", "परीक्षा"]),
    ]
    for topic, words in checks:
        if any(word in question for word in words):
            return topic
    return "general"


def _is_astro_question(question: str) -> bool:
    astro_words = [
        "kundali",
        "kundli",
        "astrology",
        "horoscope",
        "rashifal",
        "rashi",
        "dasha",
        "gochar",
        "planet",
        "marriage",
        "vivah",
        "shaadi",
        "career",
        "naukri",
        "nokri",
        "vyapar",
        "job",
        "business",
        "wealth",
        "money",
        "health",
        "education",
        "love",
        "pyaar",
        "kab hoga",
        "kab hogi",
        "konsa month",
        "kaunsa month",
        "kaun sa month",
        "best month",
        "achha month",
        "acha month",
        "varsh",
        "saal",
        "mahina",
        "mahine",
        "bhavishya",
        "bhavishyafal",
        "कुंडली",
        "ज्योतिष",
        "फलादेश",
        "राशिफल",
        "राशि",
        "लग्न",
        "ग्रह",
        "भाव",
        "दशा",
        "महादशा",
        "गोचर",
        "नक्षत्र",
        "नवांश",
        "योग",
        "शादी",
        "विवाह",
        "प्रेम",
        "करियर",
        "कैरियर",
        "नौकरी",
        "व्यापार",
        "धन",
        "पैसा",
        "स्वास्थ्य",
        "सेहत",
        "शिक्षा",
        "पढ़ाई",
        "मासिक",
        "महीना",
        "भविष्य",
        "भविष्यफल",
    ]
    if any(word in question for word in astro_words):
        return True
    has_year = any(str(year) in question for year in range(1900, 2101))
    has_timing_word = any(word in question for word in ["kab", "month", "mahina", "varsh", "saal", "year", "best", "achha", "acha"])
    return has_year and has_timing_word


def _topic_answer(chart: dict, topic: str) -> str:
    phaladesh = chart["phaladesh"]
    summary = chart["summary"]
    dasha = chart["dasha"]
    planets = {planet["key"]: planet for planet in chart["planets"]}
    house_lords = {lord["house"]: lord for lord in chart["houseLords"]}
    yogas = chart["yogas"]

    if topic == "health":
        return f"{phaladesh['health']} अभी {dasha['currentMahadasha']} महादशा चल रही है, इसलिए {planets[dasha['currentMahadashaKey']]['house']}वें भाव के विषय स्वास्थ्य और दिनचर्या पर असर डालेंगे।"
    if topic == "wealth":
        return f"{phaladesh['wealth']} धनेश {house_lords[2]['lord']} {house_lords[2]['lordHouse']}वें भाव में है और लाभेश {house_lords[11]['lord']} {house_lords[11]['lordHouse']}वें भाव में है। इसलिए आय के लिए इन भावों से जुड़े काम ज्यादा उपयोगी रहेंगे।"
    if topic == "career":
        tenth_lord = house_lords[10]
        active_yoga = ", ".join(yoga["name"] for yoga in yogas[:2])
        return f"करियर के लिए दशम भाव और दशमेश मुख्य हैं। दशमेश {tenth_lord['lord']} {tenth_lord['lordHouse']}वें भाव में है। {active_yoga} जैसे संकेत काम, पद और अवसर को support करते हैं। {phaladesh['dasha']}"
    if topic == "marriage":
        return f"{phaladesh['marriage']} विवाह देखने में सप्तम भाव, सप्तमेश, शुक्र और नवांश देखे गए हैं। {phaladesh['navamsa']}"
    if topic == "dasha":
        return f"{phaladesh['dasha']} वर्तमान महादशा ग्रह जन्मकुंडली में {planets[dasha['currentMahadashaKey']]['house']}वें भाव में है, इसलिए इसी भाव के विषय इस समय प्रमुख रहेंगे।"
    if topic == "monthly":
        forecast = chart["monthlyForecast"]
        first = forecast["months"][0]
        second = forecast["months"][1] if len(forecast["months"]) > 1 else first
        return f"{forecast['from']} से {forecast['to']} तक मासिक फलादेश बना है। शुरुआत में {first['title']} का संकेत {first['tone']} है: {first['summary']} अगले महीने {second['title']} में संकेत {second['tone']} रहेगा।"
    if topic == "education":
        fifth_lord = house_lords[5]
        jupiter = planets["jupiter"]
        return f"शिक्षा के लिए पंचम भाव, पंचमेश और गुरु देखे जाते हैं। पंचमेश {fifth_lord['lord']} {fifth_lord['lordHouse']}वें भाव में है और गुरु {jupiter['house']}वें भाव में है। इससे पढ़ाई में सही मार्गदर्शन, अनुशासन और दोहराव जरूरी रहेगा।"

    return f"आपकी कुंडली में लग्न {summary['lagna']}, चंद्र राशि {summary['rashi']} और नक्षत्र {summary['nakshatra']} है। {phaladesh['overview']} आप स्वास्थ्य, धन, विवाह, करियर, दशा या मासिक फलादेश पर specific प्रश्न पूछ सकते हैं।"


def _topic_evidence(chart: dict, topic: str) -> list[str]:
    summary = chart["summary"]
    dasha = chart["dasha"]
    planets = {planet["key"]: planet for planet in chart["planets"]}
    house_lords = {lord["house"]: lord for lord in chart["houseLords"]}
    base = [
        f"लग्न: {summary['lagna']}",
        f"चंद्र राशि: {summary['rashi']}",
        f"वर्तमान महादशा: {dasha['currentMahadasha']}",
    ]
    if topic == "marriage":
        base.extend([f"सप्तमेश: {house_lords[7]['lord']} {house_lords[7]['lordHouse']}वें भाव में", f"शुक्र: {planets['venus']['sign']} {planets['venus']['house']}वें भाव में"])
    elif topic == "wealth":
        base.extend([f"धनेश: {house_lords[2]['lord']} {house_lords[2]['lordHouse']}वें भाव में", f"लाभेश: {house_lords[11]['lord']} {house_lords[11]['lordHouse']}वें भाव में"])
    elif topic == "career":
        base.extend([f"दशमेश: {house_lords[10]['lord']} {house_lords[10]['lordHouse']}वें भाव में", f"सूर्य: {planets['sun']['house']}वें भाव में"])
    elif topic == "health":
        base.extend([f"लग्नेश: {house_lords[1]['lord']} {house_lords[1]['lordHouse']}वें भाव में", f"चंद्र: {planets['moon']['house']}वें भाव में"])
    return base


def _ascendant_longitude(julian_day: float, lat: float, lon: float) -> float:
    cusps, ascmc = swe.houses_ex(julian_day, lat, lon, b"W", swe.FLG_SIDEREAL)
    return ascmc[0] % 360


def _planet_longitude(julian_day: float, planet_id: int, flags: int) -> float:
    result, retflag = swe.calc_ut(julian_day, planet_id, flags)
    if retflag < 0:
        raise ValueError("ग्रह गणना विफल रही")
    return result[0] % 360


def _planet_speed(julian_day: float, planet_id: int, flags: int) -> float:
    result, retflag = swe.calc_ut(julian_day, planet_id, flags)
    if retflag < 0:
        raise ValueError("ग्रह गति गणना विफल रही")
    return result[3]


def _sign_index(longitude: float) -> int:
    return int(longitude // 30) % 12


def _whole_sign_house(sign_index: int, lagna_sign_index: int) -> int:
    return ((sign_index - lagna_sign_index) % 12) + 1


def _build_house_lords(houses: list[dict], planets: list[dict]) -> list[dict]:
    by_key = {planet["key"]: planet for planet in planets}
    lords = []
    for house in houses:
        lord_key = SIGN_LORDS[house["signIndex"] - 1]
        lord = by_key[lord_key]
        lords.append(
            {
                "house": house["house"],
                "sign": house["sign"],
                "lordKey": lord_key,
                "lord": lord["name"],
                "lordHouse": lord["house"],
                "lordSign": lord["sign"],
            }
        )
    return lords


def _build_navamsa(planets: list[dict]) -> list[dict]:
    navamsa = []
    for planet in planets:
        sign_index = planet["signIndex"] - 1
        degree_in_sign = planet["longitude"] % 30
        part = int(degree_in_sign // (30 / 9))
        if sign_index in (0, 3, 6, 9):
            start = sign_index
        elif sign_index in (1, 4, 7, 10):
            start = (sign_index + 8) % 12
        else:
            start = (sign_index + 4) % 12
        navamsa_sign = (start + part) % 12
        navamsa.append(
            {
                "key": planet["key"],
                "name": planet["name"],
                "rashiSign": planet["sign"],
                "navamsaSign": SIGNS[navamsa_sign],
                "navamsaSignIndex": navamsa_sign + 1,
                "vargottama": navamsa_sign == sign_index,
            }
        )
    return navamsa


def _build_aspects(planets: list[dict]) -> list[dict]:
    aspect_map = {
        "mars": [4, 7, 8],
        "jupiter": [5, 7, 9],
        "saturn": [3, 7, 10],
        "rahu": [5, 7, 9],
        "ketu": [5, 7, 9],
    }
    aspects = []
    for planet in planets:
        offsets = aspect_map.get(planet["key"], [7])
        for offset in offsets:
            target_house = ((planet["house"] + offset - 2) % 12) + 1
            aspects.append(
                {
                    "planet": planet["name"],
                    "planetKey": planet["key"],
                    "fromHouse": planet["house"],
                    "toHouse": target_house,
                    "nature": PLANET_NATURE[planet["key"]],
                }
            )
    return aspects


def _detect_yogas(planets: list[dict], houses: list[dict], house_lords: list[dict]) -> list[dict]:
    by_key = {planet["key"]: planet for planet in planets}
    by_house = {house["house"]: house for house in houses}
    lord_by_house = {lord["house"]: lord for lord in house_lords}
    yogas = []

    kendra_houses = {1, 4, 7, 10}
    trikona_houses = {1, 5, 9}
    if by_key["jupiter"]["house"] in kendra_houses:
        yogas.append({"name": "गजकेसरी संकेत", "strength": "मध्यम", "description": "गुरु केंद्र में होने से संरक्षण, ज्ञान और प्रतिष्ठा का योग बनता है।"})
    if by_key["venus"]["house"] in kendra_houses:
        yogas.append({"name": "मालव्य संकेत", "strength": "मध्यम", "description": "शुक्र केंद्र में होने से कला, सुविधा, आकर्षण और संबंध सुख की संभावना बढ़ती है।"})
    if by_key["saturn"]["house"] in kendra_houses:
        yogas.append({"name": "शश संकेत", "strength": "मध्यम", "description": "शनि केंद्र में होने से अनुशासन, धैर्य और लंबे समय में स्थिर परिणाम मिलते हैं।"})

    ninth_lord = lord_by_house[9]
    tenth_lord = lord_by_house[10]
    if ninth_lord["lordHouse"] == tenth_lord["lordHouse"] or ninth_lord["lordHouse"] in kendra_houses or tenth_lord["lordHouse"] in trikona_houses:
        yogas.append({"name": "राजयोग संकेत", "strength": "मध्यम", "description": "भाग्येश और कर्मेश में संबंध होने से कर्म, पद और अवसर में वृद्धि की संभावना बनती है।"})

    if by_house[2]["planets"] or by_house[11]["planets"] or lord_by_house[2]["lordHouse"] in (2, 5, 9, 10, 11):
        yogas.append({"name": "धनयोग संकेत", "strength": "मध्यम", "description": "धन भाव, लाभ भाव या धन lord सक्रिय होने से कमाई और संचय के अवसर दिखते हैं।"})

    if by_key["mars"]["house"] in (1, 4, 7, 8, 12):
        yogas.append({"name": "मंगल प्रभाव", "strength": "सावधानी", "description": "मंगल विवाह-संवेदनशील भाव में है। संबंध में जल्दबाजी, क्रोध या अहं से बचना चाहिए।"})

    return yogas or [{"name": "सामान्य योग", "strength": "साधारण", "description": "कुंडली में बड़े योग सीमित दिखते हैं। फल मुख्य रूप से दशा, कर्म और गोचर से सक्रिय होगा।"}]


def _current_vimshottari_dasha(local_dt: datetime, moon_longitude: float) -> dict:
    nakshatra_size = 360 / 27
    nakshatra_index = int(moon_longitude // nakshatra_size)
    lord_index = nakshatra_index % len(VIMSHOTTARI_ORDER)
    lord_key, lord_name, lord_years = VIMSHOTTARI_ORDER[lord_index]
    elapsed_fraction = (moon_longitude % nakshatra_size) / nakshatra_size
    first_remaining_years = lord_years * (1 - elapsed_fraction)

    today = datetime.now(local_dt.tzinfo)
    age_years = max(0, (today - local_dt).days / 365.25)
    consumed = age_years
    sequence = []
    current = None

    for cycle in range(3):
        for step in range(len(VIMSHOTTARI_ORDER)):
            index = (lord_index + step) % len(VIMSHOTTARI_ORDER)
            key, name, years = VIMSHOTTARI_ORDER[index]
            duration = first_remaining_years if cycle == 0 and step == 0 else years
            start_age = age_years - consumed
            end_age = start_age + duration
            item = {
                "key": key,
                "name": name,
                "durationYears": round(duration, 2),
                "startAge": round(start_age, 2),
                "endAge": round(end_age, 2),
            }
            sequence.append(item)
            if consumed <= duration and current is None:
                current = item
            consumed -= duration
        if current:
            break

    if current is None:
        current = sequence[-1]

    return {
        "system": "विंशोत्तरी महादशा",
        "birthMahadasha": lord_name,
        "currentMahadasha": current["name"],
        "currentMahadashaKey": current["key"],
        "currentAgeYears": round(age_years, 2),
        "currentPeriod": current,
        "sequence": sequence[:9],
    }


def _build_current_transits(flags: int, lagna_sign_index: int, moon_sign_index: int) -> list[dict]:
    now = datetime.now(timezone.utc)
    julian_day = swe.julday(now.year, now.month, now.day, now.hour + now.minute / 60)
    transits = []
    for key, hindi_name, swe_id in PLANETS:
        lon = _planet_longitude(julian_day, swe_id, flags)
        sign_index = _sign_index(lon)
        transits.append(
            {
                "key": key,
                "name": hindi_name,
                "sign": SIGNS[sign_index],
                "fromLagnaHouse": _whole_sign_house(sign_index, lagna_sign_index),
                "fromMoonHouse": _whole_sign_house(sign_index, moon_sign_index),
            }
        )
    return transits


def _build_monthly_forecast(
    payload: KundaliRequest,
    birth_dt: datetime,
    flags: int,
    lagna_sign_index: int,
    moon_sign_index: int,
    house_lords: list[dict],
) -> dict:
    start_year = payload.forecast_year or datetime.now(birth_dt.tzinfo).year
    birth_month = birth_dt.month
    months = []

    for offset in range(13):
        month_index = ((birth_month - 1 + offset) % 12) + 1
        year = start_year + ((birth_month - 1 + offset) // 12)
        month_dt = datetime(year, month_index, 15, 12, 0, tzinfo=birth_dt.tzinfo)
        utc_dt = month_dt.astimezone(timezone.utc)
        julian_day = swe.julday(utc_dt.year, utc_dt.month, utc_dt.day, utc_dt.hour + utc_dt.minute / 60)
        monthly_transits = _monthly_transits(julian_day, flags, lagna_sign_index, moon_sign_index)
        months.append(_monthly_prediction(year, month_index, monthly_transits, house_lords))

    return {
        "startYear": start_year,
        "birthMonth": birth_month,
        "from": f"{MONTH_NAMES[birth_month - 1]} {start_year}",
        "to": f"{MONTH_NAMES[birth_month - 1]} {start_year + 1}",
        "months": months,
    }


def _monthly_transits(julian_day: float, flags: int, lagna_sign_index: int, moon_sign_index: int) -> dict:
    tracked = [
        ("sun", "सूर्य", swe.SUN),
        ("moon", "चंद्र", swe.MOON),
        ("mars", "मंगल", swe.MARS),
        ("mercury", "बुध", swe.MERCURY),
        ("jupiter", "गुरु", swe.JUPITER),
        ("venus", "शुक्र", swe.VENUS),
        ("saturn", "शनि", swe.SATURN),
        ("rahu", "राहु", swe.MEAN_NODE),
    ]
    data = {}
    for key, name, swe_id in tracked:
        lon = _planet_longitude(julian_day, swe_id, flags)
        sign_index = _sign_index(lon)
        data[key] = {
            "name": name,
            "sign": SIGNS[sign_index],
            "fromLagnaHouse": _whole_sign_house(sign_index, lagna_sign_index),
            "fromMoonHouse": _whole_sign_house(sign_index, moon_sign_index),
        }
    return data


def _monthly_prediction(year: int, month: int, transits: dict, house_lords: list[dict]) -> dict:
    jupiter_house = transits["jupiter"]["fromMoonHouse"]
    saturn_house = transits["saturn"]["fromMoonHouse"]
    rahu_house = transits["rahu"]["fromMoonHouse"]
    sun_house = transits["sun"]["fromLagnaHouse"]
    mars_house = transits["mars"]["fromLagnaHouse"]
    venus_house = transits["venus"]["fromLagnaHouse"]

    tone = "मिश्रित"
    if jupiter_house in (2, 5, 7, 9, 11) and saturn_house not in (4, 8, 12):
        tone = "शुभ"
    elif saturn_house in (4, 8, 12) or rahu_house in (1, 7, 8, 12):
        tone = "सावधानी"

    health = []
    if saturn_house in (4, 8, 12):
        health.append("स्वास्थ्य और मानसिक शांति पर दबाव रह सकता है। नींद, पाचन और थकान पर ध्यान दें।")
    elif mars_house in (1, 6, 8, 12):
        health.append("ऊर्जा तेज रहेगी, पर जल्दबाजी, चोट या गुस्से से बचना चाहिए।")
    else:
        health.append("स्वास्थ्य सामान्य रूप से संतुलित रहेगा। नियमित दिनचर्या से लाभ मिलेगा।")

    wealth = []
    if jupiter_house in (2, 5, 9, 11):
        wealth.append("धन और अवसर के लिए महीना सहायक है। सलाह, शिक्षा, नेटवर्क और पुराने प्रयास से लाभ बन सकता है।")
    elif sun_house in (2, 10, 11) or venus_house in (2, 10, 11):
        wealth.append("काम, आय और सुविधा से जुड़े विषय सक्रिय रहेंगे। खर्च और बचत में संतुलन रखें।")
    else:
        wealth.append("आर्थिक स्थिति में धीमी प्रगति दिखती है। बड़े निवेश से पहले जांच जरूरी रहेगी।")

    relationship = []
    if venus_house in (1, 5, 7, 11):
        relationship.append("संबंधों में मधुरता और संवाद की संभावना अच्छी रहेगी। अविवाहित लोगों को परिचय या बातचीत का मौका मिल सकता है।")
    elif rahu_house in (1, 7, 8):
        relationship.append("संबंधों में गलतफहमी या अचानक प्रतिक्रिया से बचें। स्पष्ट बात और धैर्य जरूरी रहेगा।")
    else:
        relationship.append("वैवाहिक और पारिवारिक जीवन सामान्य रहेगा। छोटी बातों को बड़ा न बनाएं।")

    career = []
    if sun_house in (10, 11) or jupiter_house in (10, 11):
        career.append("कर्म और पहचान के लिए महीना उपयोगी है। अधिकारी, ग्राहक या वरिष्ठ लोगों से सहयोग मिल सकता है।")
    elif saturn_house in (10, 11):
        career.append("काम में जिम्मेदारी बढ़ेगी। मेहनत धीमा लेकिन स्थिर परिणाम देगी।")
    else:
        career.append("कैरियर में नियमित काम पर ध्यान दें। नई शुरुआत से पहले योजना मजबूत रखें।")

    title = f"{MONTH_NAMES[month - 1]} {year}"
    summary = " ".join([health[0], wealth[0], relationship[0], career[0]])

    return {
        "year": year,
        "month": month,
        "title": title,
        "tone": tone,
        "summary": summary,
        "health": health[0],
        "wealth": wealth[0],
        "relationship": relationship[0],
        "career": career[0],
        "transitHighlights": [
            f"गुरु चंद्र से {jupiter_house}वें भाव में",
            f"शनि चंद्र से {saturn_house}वें भाव में",
            f"राहु चंद्र से {rahu_house}वें भाव में",
        ],
    }


def _build_phaladesh(
    planets: list[dict],
    houses: list[dict],
    lagna_sign_index: int,
    moon: dict,
    house_lords: list[dict],
    aspects: list[dict],
    yogas: list[dict],
    dasha: dict,
    navamsa: list[dict],
    transits: list[dict],
) -> dict:
    by_key = {planet["key"]: planet for planet in planets}
    by_house = {house["house"]: house for house in houses}
    lord_by_house = {lord["house"]: lord for lord in house_lords}
    aspects_to = _aspects_to_house(aspects)
    navamsa_by_key = {item["key"]: item for item in navamsa}
    transit_by_key = {item["key"]: item for item in transits}

    overview_points = [
        f"आपका लग्न {SIGNS[lagna_sign_index]} और चंद्र राशि {moon['sign']} है। वर्तमान महादशा {dasha['currentMahadasha']} की चल रही है, इसलिए इस समय उसी ग्रह के स्वभाव और जन्मकुंडली में उसके भाव का असर अधिक दिखेगा।",
        f"लग्नेश {lord_by_house[1]['lord']} {lord_by_house[1]['lordHouse']}वें भाव में है। इससे जीवन की दिशा, शरीर और निर्णय लेने की शैली पर {lord_by_house[1]['lord']} का प्रभाव मजबूत रहेगा।",
        _yoga_sentence(yogas),
    ]

    health_points = [
        f"स्वास्थ्य में लग्न, लग्नेश और चंद्र सबसे मुख्य हैं। लग्नेश {lord_by_house[1]['lord']} {lord_by_house[1]['lordHouse']}वें भाव में है और चंद्र {moon['house']}वें भाव में है।"
    ]
    if _has_planet(by_house[1], ["मंगल", "शनि", "राहु", "केतु"]):
        health_points.append("लग्न या शरीर भाव पर क्रूर ग्रह प्रभाव दे रहे हैं, इसलिए ऊर्जा में उतार-चढ़ाव, चोट, थकान या तनाव से सावधान रहना चाहिए।")
    else:
        health_points.append("लग्न पर भारी क्रूर प्रभाव कम है, इसलिए सामान्य स्वास्थ्य सहनशक्ति ठीक रहती है। नियमित दिनचर्या से लाभ बढ़ता है।")
    if by_key["moon"]["house"] in (6, 8, 12):
        health_points.append("चंद्र कठिन भाव में होने से मानसिक चिंता, नींद या पाचन पर असर आ सकता है। जल, आराम और शांत दिनचर्या उपयोगी रहती है।")
    if by_key["saturn"]["house"] in (1, 6, 8, 12):
        health_points.append("शनि का स्थान धीरे चलने वाली समस्या, जोड़ों या कमजोरी की ओर संकेत कर सकता है। अनुशासन से सुधार मिलता है।")
    if _malefic_aspect_on(1, aspects_to):
        health_points.append("लग्न पर क्रूर दृष्टि भी है, इसलिए शरीर पर दबाव जल्दी दिख सकता है। दिनचर्या, व्यायाम और नींद को हल्का न लें।")
    if transit_by_key["saturn"]["fromMoonHouse"] in (4, 8, 12):
        health_points.append("वर्तमान शनि गोचर चंद्र से कठिन स्थान में है, इसलिए मानसिक दबाव या जिम्मेदारी बढ़ सकती है।")

    wealth_points = []
    second_house = by_house[2]
    eleventh_house = by_house[11]
    second_lord = lord_by_house[2]
    eleventh_lord = lord_by_house[11]
    if second_house["planets"]:
        wealth_points.append(f"धन भाव में {', '.join(second_house['planets'])} स्थित है, इसलिए कमाई और बचत पर इन ग्रहों का सीधा प्रभाव रहेगा।")
    else:
        wealth_points.append(f"धन भाव {second_house['sign']} राशि में है। आय में स्थिरता मेहनत, कौशल और बोलचाल के उपयोग से बढ़ेगी।")
    wealth_points.append(f"धनेश {second_lord['lord']} {second_lord['lordHouse']}वें भाव में है और लाभेश {eleventh_lord['lord']} {eleventh_lord['lordHouse']}वें भाव में है। इससे धन का रास्ता इन भावों से खुलेगा।")
    if eleventh_house["planets"]:
        wealth_points.append(f"लाभ भाव में {', '.join(eleventh_house['planets'])} होने से नेटवर्क, मित्र, व्यापारिक संपर्क या बड़े लक्ष्य से फायदा मिल सकता है।")
    else:
        wealth_points.append("लाभ भाव खाली है, इसलिए लाभ ग्रह दशा, कर्म और सही संबंधों से सक्रिय होगा।")
    if by_key["jupiter"]["house"] in (2, 5, 9, 11):
        wealth_points.append("गुरु शुभ धन स्थान से जुड़ा है, इसलिए ज्ञान, सलाह, शिक्षा, धर्म या मार्गदर्शन से आर्थिक अवसर मिल सकते हैं।")
    if by_key["venus"]["house"] in (2, 7, 10, 11):
        wealth_points.append("शुक्र की स्थिति सुविधा, कला, व्यापार, सौंदर्य, वाहन या आराम से जुड़े लाभ दिखाती है।")
    if dasha["currentMahadashaKey"] in ("jupiter", "venus", "mercury") and by_key[dasha["currentMahadashaKey"]]["house"] in (2, 5, 9, 10, 11):
        wealth_points.append("चल रही महादशा धन और कर्म भावों को सहारा दे रही है, इसलिए सही कौशल और नेटवर्क से लाभ बढ़ सकता है।")
    if transit_by_key["jupiter"]["fromMoonHouse"] in (2, 5, 7, 9, 11):
        wealth_points.append("वर्तमान गुरु गोचर चंद्र से सहायक स्थान में है, इसलिए सलाह, शिक्षा, अवसर और विस्तार में मदद मिल सकती है।")

    marriage_points = []
    seventh_house = by_house[7]
    seventh_lord = lord_by_house[7]
    marriage_points.append(f"विवाह भाव {seventh_house['sign']} राशि में है। संबंधों में इसी राशि का स्वभाव मजबूत रहेगा।")
    marriage_points.append(f"सप्तमेश {seventh_lord['lord']} {seventh_lord['lordHouse']}वें भाव में है और शुक्र नवांश में {navamsa_by_key['venus']['navamsaSign']} राशि में है।")
    if seventh_house["planets"]:
        marriage_points.append(f"सप्तम भाव में {', '.join(seventh_house['planets'])} होने से विवाह, साझेदारी और जीवनसाथी पर इन ग्रहों का असर स्पष्ट रहेगा।")
    else:
        marriage_points.append("सप्तम भाव खाली है, इसलिए विवाह फल मुख्य रूप से सप्तमेश, शुक्र और दशा से खुलेगा।")
    if _has_planet(seventh_house, ["मंगल", "शनि", "राहु", "केतु"]):
        marriage_points.append("सप्तम भाव पर क्रूर प्रभाव होने से संबंध में देरी, मतभेद या दूरी आ सकती है। धैर्य और स्पष्ट संवाद जरूरी रहेगा।")
    else:
        marriage_points.append("सप्तम भाव पर भारी क्रूर प्रभाव कम है, इसलिए सही समय और समझदारी से संबंध स्थिर बन सकते हैं।")
    if by_key["venus"]["house"] in (6, 8, 12):
        marriage_points.append("शुक्र कठिन भाव में है, इसलिए प्रेम, विवाह या सुख में अपेक्षा और वास्तविकता के बीच संतुलन रखना जरूरी है।")
    if _malefic_aspect_on(7, aspects_to):
        marriage_points.append("सप्तम भाव पर क्रूर दृष्टि है, इसलिए विवाह में देर, दूरी या अहं टकराव से सावधान रहना चाहिए।")
    if navamsa_by_key["venus"]["vargottama"]:
        marriage_points.append("शुक्र वर्गोत्तम है, इसलिए संबंध और सुख के मामले में अंदरूनी बल अच्छा माना जाता है।")

    dasha_points = [
        f"विंशोत्तरी के अनुसार जन्म के समय {dasha['birthMahadasha']} महादशा थी और अभी {dasha['currentMahadasha']} महादशा चल रही है।",
        f"{dasha['currentMahadasha']} जन्मकुंडली में {by_key[dasha['currentMahadashaKey']]['house']}वें भाव में है, इसलिए इस अवधि में उस भाव के विषय बार-बार सक्रिय होंगे।",
    ]
    if dasha["currentMahadashaKey"] in ("rahu", "ketu", "saturn", "mars"):
        dasha_points.append("चल रही दशा गंभीर, कर्मप्रधान या अचानक बदलाव वाली हो सकती है। निर्णय में धैर्य जरूरी रहेगा।")
    else:
        dasha_points.append("चल रही दशा सीखने, संबंध, अवसर या स्थिर प्रगति के लिए उपयोगी हो सकती है, अगर ग्रह शुभ भाव से जुड़ा हो।")

    gochar_points = [
        f"वर्तमान गोचर में गुरु चंद्र से {transit_by_key['jupiter']['fromMoonHouse']}वें भाव में और शनि चंद्र से {transit_by_key['saturn']['fromMoonHouse']}वें भाव में चल रहा है।",
        f"राहु चंद्र से {transit_by_key['rahu']['fromMoonHouse']}वें भाव में है, इसलिए उस भाव के विषयों में असामान्य रुचि, बेचैनी या अचानक बदलाव दिख सकता है।",
    ]

    navamsa_points = [
        f"नवांश में शुक्र {navamsa_by_key['venus']['navamsaSign']} और सप्तमेश {navamsa_by_key[seventh_lord['lordKey']]['navamsaSign']} में है। इससे विवाह की अंदरूनी गुणवत्ता और संबंध निभाने की क्षमता देखी जाती है।",
        f"लग्नेश नवांश में {navamsa_by_key[lord_by_house[1]['lordKey']]['navamsaSign']} में है। यह बताता है कि उम्र और अनुभव के साथ व्यक्तित्व किस दिशा में परिपक्व होगा।",
    ]

    return {
        "overview": _join_points(overview_points, 3),
        "health": _join_points(health_points),
        "wealth": _join_points(wealth_points),
        "marriage": _join_points(marriage_points),
        "dasha": _join_points(dasha_points, 3),
        "gochar": _join_points(gochar_points, 2),
        "navamsa": _join_points(navamsa_points, 2),
        "disclaimer": "यह उन्नत लेकिन सामान्य फलादेश है। इसे चिकित्सा, वित्तीय या वैवाहिक निर्णय का अंतिम आधार न बनाएं। सटीक परामर्श के लिए पूर्ण दशा-अंतर्दशा, गोचर, अष्टकवर्ग, योग-बल और कुंडली मिलान जरूरी है।",
    }


def _has_planet(house: dict, names: list[str]) -> bool:
    return any(any(name in planet for name in names) for planet in house["planets"])


def _aspects_to_house(aspects: list[dict]) -> dict[int, list[dict]]:
    grouped: dict[int, list[dict]] = {}
    for aspect in aspects:
        grouped.setdefault(aspect["toHouse"], []).append(aspect)
    return grouped


def _malefic_aspect_on(house: int, aspects_to: dict[int, list[dict]]) -> bool:
    return any(aspect["nature"] in ("क्रूर", "छाया") for aspect in aspects_to.get(house, []))


def _yoga_sentence(yogas: list[dict]) -> str:
    names = ", ".join(yoga["name"] for yoga in yogas[:3])
    return f"मुख्य योग संकेत: {names}. ये योग पूर्ण फल तब देते हैं जब दशा और गोचर उन्हें सक्रिय करते हैं।"


def _join_points(points: list[str], limit: int = 4) -> str:
    return " ".join(points[:limit])
