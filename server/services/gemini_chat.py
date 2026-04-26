from __future__ import annotations

import json
import os
import re


def generate_gemini_answer(question: str, chart: dict, rule_answer: dict) -> str | None:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None

    try:
        from google import genai
    except ImportError:
        return None

    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
    client = genai.Client(api_key=api_key)
    prompt = _build_prompt(question, chart, rule_answer)

    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config={"temperature": 0.2, "max_output_tokens": 220},
        )
    except Exception:
        return None

    text = getattr(response, "text", None)
    if not text:
        return None
    return _clean_answer(text)


def _build_prompt(question: str, chart: dict, rule_answer: dict) -> str:
    facts = {
        "question": question,
        "topic": rule_answer["topic"],
        "summary": chart["summary"],
        "evidence": rule_answer["evidence"],
        "rule_answer": rule_answer["answer"],
        "dasha": {
            "currentMahadasha": chart["dasha"]["currentMahadasha"],
            "currentPeriod": chart["dasha"]["currentPeriod"],
        },
        "yogas": chart["yogas"][:2],
        "relevantPlanets": _relevant_planets(chart, rule_answer["topic"]),
        "monthlyForecast": chart["monthlyForecast"]["months"][:2],
    }
    facts_json = json.dumps(facts, ensure_ascii=False)
    return f"""
आप वैदिक ज्योतिष सहायक हैं।
केवल दिए गए JSON facts का उपयोग करें। कोई नया ग्रह, भाव, दशा या तारीख invent न करें।
उत्तर हिंदी में दें।
यूज़र के प्रश्न के अनुसार specific answer दें।
Numbered list मत दें।
Markdown heading, bold text, bullet points मत दें।
Natural conversational Hindi में 2 छोटे paragraph दें।
पहले सीधा जवाब दें। फिर कुंडली का कारण बताएं।
जहां timing facts हो, month/year naturally mention करें।
120 शब्द से कम रखें।
चिकित्सा, कानूनी, वित्तीय गारंटी न दें।

JSON facts:
{facts_json}
""".strip()


def _relevant_planets(chart: dict, topic: str) -> list[dict]:
    planets = {planet["key"]: planet for planet in chart["planets"]}
    topic_keys = {
        "career": ["sun", "saturn", "rahu", "jupiter", "mercury"],
        "wealth": ["jupiter", "venus", "mercury", "saturn"],
        "marriage": ["venus", "jupiter", "mars", "rahu", "ketu"],
        "health": ["moon", "sun", "saturn", "mars"],
        "education": ["jupiter", "mercury", "moon"],
    }
    keys = topic_keys.get(topic, ["sun", "moon", "jupiter", "saturn", "venus"])
    return [planets[key] for key in keys if key in planets]


def _clean_answer(text: str) -> str:
    cleaned = text.strip()
    cleaned = cleaned.replace("**", "")
    cleaned = re.sub(r"(?m)^\s*[-*]\s+", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*\d+\.\s*", "", cleaned)
    cleaned = re.sub(r"(निष्कर्ष|कारण|समय/महीना|सावधानी)\s*:\s*", "", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()
