import streamlit as st
import pandas as pd
import re
import math
import json
import time
import html
import base64
import hashlib
import os
import sys
import platform
import uuid
from datetime import datetime, timezone
from io import BytesIO
from collections import Counter, defaultdict
from typing import List, Literal

import plotly.express as px
import plotly.graph_objects as go
import networkx as nx
import streamlit.components.v1 as components

from pyvis.network import Network

from pydantic import BaseModel
from google import genai
from google.genai import types


# ============================================================
# 1. PAGE SETTINGS
# ============================================================

st.set_page_config(
    page_title="Stress degree and kcal analysis PRO",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)


# Keys that survive "Reset session".
# The uploaded file is stored as raw bytes under "stored_file",
# so it does not depend on the file_uploader widget state.
KEEP_KEYS = {"stored_file", "run_logs"}   # run_logs = reproducibility record


def reset_app():
    for key in list(st.session_state.keys()):
        if key not in KEEP_KEYS:
            del st.session_state[key]
    st.session_state["analysis_triggered"] = False
    st.rerun()


# ============================================================
# 2. CSS
# ============================================================

st.markdown(
    """
    <style>

    .main {
        background-color: #f7f9fc;
    }

    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 3rem;
    }

    h1 {
        font-weight: 800;
        letter-spacing: -0.5px;
    }

    h2, h3 {
        font-weight: 700;
    }

    .metric-card {
        background: white;
        border-radius: 16px;
        padding: 20px;
        border: 1px solid #e5e9f0;
        box-shadow: 0 4px 14px rgba(0,0,0,0.05);
        min-height: 145px;
    }

    .small-muted {
        color: #64748b;
        font-size: 0.82rem;
    }

    .stress-high {
        color: #dc2626;
        font-weight: 800;
    }

    .stress-medium {
        color: #ea580c;
        font-weight: 700;
    }

    .stress-low {
        color: #16a34a;
        font-weight: 700;
    }

    .network-help {
        background: #f8fafc;
        border: 1px solid #dbe3ec;
        border-radius: 10px;
        padding: 12px 15px;
        margin: 10px 0 15px 0;
        color: #475569;
        font-size: 0.9rem;
    }

    .st-key-action_btn_container button {
        background: linear-gradient(145deg, #16a34a, #15803d) !important;
        color: #ffffff !important;
        font-weight: 700 !important;
        border: none !important;
        box-shadow:
            3px 3px 8px rgba(21, 128, 61, 0.35),
            -2px -2px 6px rgba(255, 255, 255, 0.25) !important;
    }

    .st-key-action_btn_container button:hover {
        background: linear-gradient(145deg, #15803d, #166534) !important;
        color: #ffffff !important;
    }

    [data-testid="stSidebar"],
    [data-testid="stSidebar"] > div:first-child,
    [data-testid="stSidebar"] section {
        background-color: #000000 !important;
        background-image: none !important;
    }

    [data-testid="stSidebar"]::before,
    [data-testid="stSidebar"]::after {
        display: none !important;
    }

    .control-panel-title {
        margin: 0 0 0.25rem 0;
        color: #0f172a;
    }

    .control-panel-subtitle {
        margin: 0 0 1rem 0;
        color: #64748b;
        font-size: 0.92rem;
    }

    .section-label {
        display: inline-block;
        margin-bottom: 0.5rem;
        color: #0f172a;
        font-weight: 800;
        font-size: 1rem;
    }

    </style>
    """,
    unsafe_allow_html=True
)


# ============================================================
# 2b. ULTRA-IMPACT BRANDING & ENERGY DRAIN ANALYTICS
# ============================================================

# Definiramo prazen Base64, da ne bo NameError napake
LOGO_IMAGE_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="

SIDEBAR_LOGO_HTML = (
    "<html><head><style>"
    "html,body{margin:0;padding:0;background:#000000;font-family:'Arial Black',Gadget,sans-serif;color:white;}"
    ".sidebar-container{padding:20px 15px 28px 15px;display:flex;flex-direction:column;align-items:center;background:#000000;min-height:100vh;}"

    # --- LOGO: BEL KROG S PIRAMIDO ---
    ".brand-circle{width:100px;height:100px;background:white;border-radius:50%;"
    "display:flex;justify-content:center;align-items:center;margin-bottom:30px;"
    "box-shadow:0 0 30px rgba(59,130,246,0.5);border:4px solid #3b82f6;}"
    ".pyramid-svg{width:0;height:0;border-left:30px solid transparent;border-right:30px solid transparent;"
    "border-bottom:50px solid #030c1b;}"

    # --- WEB LINKS ---
    ".links-panel{width:100%;margin:0 0 24px 0;}"
    ".link-group{margin:0 0 18px 0;}"
    ".link-group-title{font-size:0.68rem;font-weight:900;text-transform:uppercase;letter-spacing:1.8px;"
    "color:#94a3b8;margin:0 0 8px 3px;text-align:left;}"
    ".link-item{display:block;width:100%;box-sizing:border-box;text-decoration:none;"
    "color:#ffffff !important;background:#0b0b0b;border:1px solid #252525;border-radius:9px;"
    "padding:9px 11px;margin:6px 0;font-family:Arial,Helvetica,sans-serif;font-size:0.78rem;"
    "font-weight:700;transition:all .18s ease;}"
    ".link-item:hover{background:#181818;border-color:#3b82f6;color:#ffffff !important;"
    "transform:translateX(2px);}"
    ".link-icon{display:inline-block;width:20px;color:#60a5fa;text-align:center;margin-right:5px;}"

    # --- UDARNA INFOGRAFIKA ---
    ".impact-card{width:100%;background:rgba(255,255,255,0.03);border-radius:20px;padding:25px 20px;"
    "border:1px solid rgba(255,255,255,0.1);box-shadow:0 20px 50px rgba(0,0,0,0.5);box-sizing:border-box;}"

    ".status-tag{font-size:0.7rem;font-weight:900;text-transform:uppercase;letter-spacing:2px;margin-bottom:8px;display:block;}"
    ".red-text{color:#ff4b4b;} .blue-text{color:#00d2ff;}"

    # Masivni progress bari
    ".mega-bar{height:22px;background:#111;border-radius:30px;margin-bottom:30px;padding:3px;border:1px solid #333;overflow:hidden;}"
    ".fill-stress{height:100%;width:92%;background:linear-gradient(90deg,#ff4b4b,#880000);border-radius:30px;"
    "box-shadow:0 0 20px rgba(255,75,75,0.6);animation: pulse 1.5s infinite;}"
    ".fill-energy{height:100%;width:12%;background:linear-gradient(90deg,#00d2ff,#004488);border-radius:30px;"
    "box-shadow:0 0 10px rgba(0,210,255,0.4);}"

    # Sredinska formula
    ".center-math{font-size:1.8rem;font-weight:900;text-align:center;margin:20px 0;letter-spacing:-1px;}"
    ".drain-arrow{color:#ff4b4b;font-size:1.5rem;display:block;margin:-5px 0;}"

    # Impact Box
    ".warning-box{background:#ff4b4b;color:white;padding:15px;border-radius:12px;text-align:center;"
    "font-size:0.85rem;font-weight:900;box-shadow:0 10px 20px rgba(255,75,75,0.3);}"
    ".warning-box span{display:block;font-size:0.6rem;text-transform:uppercase;margin-top:5px;opacity:0.8;}"

    "@keyframes pulse { 0% { opacity:1; } 50% { opacity:0.6; } 100% { opacity:1; } }"
    "</style></head><body>"
    "<div class='sidebar-container'>"
        # Udaren Logo
        "<div class='brand-circle'><div class='pyramid-svg'></div></div>"

        # --- GROUPED ACADEMIC / WEB LINKS ---
        "<div class='links-panel'>"

            "<div class='link-group'>"
                "<div class='link-group-title'>Academic identity</div>"
                "<a class='link-item' href='https://sites.google.com/view/drkarlpetric/domov' target='_blank'>"
                    "<span class='link-icon'>⌂</span>Official website</a>"
                "<a class='link-item' href='https://orcid.org/0000-0003-0715-710X' target='_blank'>"
                    "<span class='link-icon'>iD</span>ORCID Registry</a>"
                "<a class='link-item' href='https://www.researchgate.net/scientific-contributions/Karl-Petric-2338161528' target='_blank'>"
                    "<span class='link-icon'>RG</span>ResearchGate</a>"
                "<a class='link-item' href='https://bib.cobiss.net/bibliographies/si/webBiblio/bib201_20260816_114808_a878947.html' target='_blank'>"
                    "<span class='link-icon'>▣</span>Personal bibliography</a>"
            "</div>"

            "<div class='link-group'>"
                "<div class='link-group-title'>Publications &amp; research</div>"
                "<a class='link-item' href='https://zenodo.org/records/21885685' target='_blank'>"
                    "<span class='link-icon'>Z</span>Hierarchology/Hierarchography 5th</a>"
                "<a class='link-item' href='https://works.hcommons.org/search?q=Karl%20Petri%C4%8D&l=list&p=1&s=10&sort=bestmatch' target='_blank'>"
                    "<span class='link-icon'>HC</span>Knowledge Commons</a>"
                "<a class='link-item' href='https://doi.org/10.2478/eras-2025-0003' target='_blank'>"
                    "<span class='link-icon'>DOI</span>Stress &amp; positive factors — 2025</a>"
            "</div>"

            "<div class='link-group'>"
                "<div class='link-group-title'>Applications</div>"
                "<a class='link-item' href='https://sisapplicationtriadknowledgeideaspy-vd4xsrhfkfcehnyjyfq7f3.streamlit.app/' target='_blank'>"
                    "<span class='link-icon'>AI</span>SIS Knowledge Synthesizer</a>"
                "<a class='link-item' href='https://stressenergybarometer-2qlqgyp8y9jj3b8zcz7fba.streamlit.app/' target='_blank'>"
                    "<span class='link-icon'>σ</span>Stress Barometer</a>"
            "</div>"

        "</div>"

        # High Stress - Low Energy Infographic
        "<div class='impact-card'>"
            "<span class='status-tag red-text'>Stress Intensity (&sigma;)</span>"
            "<div class='mega-bar'><div class='fill-stress'></div></div>"

            "<div class='center-math'>&sigma; &uarr; <span class='drain-arrow'>&DoubleDownArrow;</span> W<sub>EU</sub> &darr;</div>"

            "<span class='status-tag blue-text'>Useful Energy (W_EU)</span>"
            "<div class='mega-bar'><div class='fill-energy'></div></div>"

            "<div class='warning-box'>"
                "KCAL DRAIN: CRITICAL"
                "<span>Internal friction exceeds output</span>"
            "</div>"
        "</div>"

        "<div style='margin-top:25px; font-size:0.6rem; opacity:0.4; letter-spacing:1px;'>PETRIČ ANALYTICS ENGINE PRO</div>"
    "</div>"
    "</body></html>"
)


# ============================================================
# 3. STOPWORDS
# ============================================================

SLO_STOPWORDS = {
    "se", "si", "oh", "na", "potem", "in", "ter", "bi", "da", "pa",
    "že", "tudi", "iz", "za", "še", "samo", "le", "tako", "kot",
    "sem", "smo", "ste", "so", "je", "bil", "biti", "ali", "v",
    "pri", "o", "z", "s", "k", "h", "vse", "vsi", "vsega", "vsemu",
    "vsem", "tisti", "tista", "tisto", "tistih", "tistem", "tistimi",
    "nekaj", "včasih", "npr", "itd", "itn", "ker", "ko", "kadar",
    "kam", "kjer", "kaj", "kdo", "kdaj", "zakaj", "kako", "vendar",
    "ampak", "toda", "torej", "zato", "saj", "namreč", "zlasti",
    "predvsem", "sploh", "šele", "kar", "naj", "gre", "marsikaj",
    "marsikdo", "nekdo", "nekateri", "nekatera", "nekatero", "pod",
    "med", "nad", "pred", "brez", "ob", "po", "skozi", "čez",
    "proti", "kljub", "zaradi", "namesto", "razen", "okoli", "okrog",
    "tem",

    "the", "and", "to", "of", "a", "is", "it", "with", "some",
    "more", "being", "able", "use", "make", "nice", "your", "this",
    "that", "from", "for", "are", "was", "were"
}


# ============================================================
# 4. SCIENTIFIC CLASSIFICATION
# ============================================================

CATEGORY_SHORT = {
    "Attentive (physical) unit": "Attentive",
    "Performance unit": "Performance",
    "Individual Psychological unit": "Psychological",
    "Social unit": "Social",
    "Health biological unit": "Health"
}


SHORT_TO_FULL = {
    v: k for k, v in CATEGORY_SHORT.items()
}


# Single-letter codes used ONLY in the AI prompt / JSON output
# (fewer input and output tokens than the full category names).
CODE_TO_FULL = {
    "A": "Attentive (physical) unit",
    "P": "Performance unit",
    "I": "Individual Psychological unit",
    "S": "Social unit",
    "H": "Health biological unit"
}


FULL_TO_CODE = {
    v: k for k, v in CODE_TO_FULL.items()
}


# Short definitions (token-saving). Same meaning as before,
# only compressed for the AI prompt.
CATEGORY_DEFINITIONS = {

    "Attentive (physical) unit": (
        "physical/sensory environment: noise, light, temperature, air, "
        "space, ergonomics, order, aesthetics, smells, colors."
    ),

    "Performance unit": (
        "task performance: deadlines, workload, administration, "
        "information access, training, efficiency of tools/processes, "
        "physical activity as relief."
    ),

    "Individual Psychological unit": (
        "inner emotional states: fear, anxiety, confidence, calmness, "
        "feelings, meaning, values, relaxation, self-image, well-being."
    ),

    "Social unit": (
        "interpersonal and status factors: relations with coworkers, "
        "superiors, family, friends; communication, conflict, mobbing, "
        "teamwork, climate, hierarchy; status, fairness, recognition, "
        "pay, job security, economic factors."
    ),

    "Health biological unit": (
        "physical health: illness, fatigue, sleep, hygiene, nutrition, "
        "physiological condition, exhaustion."
    ),
}


# ============================================================
# 5. OFFLINE CLASSIFICATION DICTIONARY
# ============================================================

CATEGORIES_MAP = {

    "Attentive (physical) unit": [
        "hrup", "svetlob", "razsvetlj", "vroč", "mraz", "vrem",
        "prostor", "pisarn", "ergonom", "oprem", "tišin", "zrak",
        "prah", "gneč", "tehni", "poškodb", "varna", "objekt",
        "sodobn", "naprav", "urejenost", "etiket", "izolac",
        "barv", "rastlin", "vonjav", "stol", "miz", "prezrač",
        "notranj", "location", "environment", "lighting", "toplota",
        "hlad", "umazano", "onesnaž", "arhitekt", "opremljenost",
        "hrupn", "svetloba", "tišina", "classical", "music",
        "flower", "klasič", "glasb", "rož", "cvet", "flowers"
    ],

    "Performance unit": [
        "rok", "deadline", "obremen", "nalog", "oprav", "čas",
        "administra", "birokra", "obrazc", "poročil",
        "postopk", "navodil", "veščin", "hitenj", "naglic",
        "stisk", "preobremen", "neizkušn", "učinkovit",
        "biro", "togi", "rutin", "nujne", "izobraž",
        "usposab", "proces", "poenostav", "inovac", "rešitev",
        "urnik", "ure", "izvajanj", "regula", "hrm", "direktiv",
        "ukaluplj", "iskanj", "gradiv", "polic", "katalog",
        "orientac", "podatkov", "fond", "isposoj", "job",
        "balance", "goal", "cilj", "študij", "literature",
        "izvodi", "raziskav", "iskanje", "tasks", "program",
        "training", "exercise", "activities", "šport", "rekreac",
        "tek", "joga", "plavanj", "kolo"
    ],

    "Individual Psychological unit": [
        "strah", "tesnob", "samozav", "čustv", "stres",
        "frustr", "mir", "negotov", "nervoz", "panik", "nemoč",
        "skrb", "napetos", "psih", "travm", "osebno",
        "samopodob", "nasil", "negativ", "dušev", "žalost",
        "ogroženost", "nelagod", "zadovolj", "psihi", "nemir",
        "choice", "life", "memory", "spomin", "art", "umetnos",
        "irrational", "uncertain", "uncertainty", "peace",
        "feeling", "hope", "values", "vrednot", "ponižanj",
        "identitet", "dopust", "izlet", "potovan", "journey",
        "sprošč", "relax", "medit", "dihan", "narav", "spomini",
        "praznina", "osebnost", "samokontrol", "vera", "mirnost"
    ],

    "Social unit": [
        "odnos", "odnosih", "odnosov", "sodelav", "sodelovanje",
        "sodelov", "šef", "vodstv", "nadrejen", "vodja", "direktor",
        "družin", "family", "prijatel", "friends", "friend",
        "komunik", "pogovor", "talk", "prepir", "konflikt",
        "conflict", "mobing", "mobbing", "šikan", "harass",
        "harassment", "bully", "bullying", "zahrbt", "vzvišen",
        "nesram", "aroganc", "egoiz", "neiskren", "rival",
        "rivalstvo", "polit", "hierarh", "timsko", "team",
        "teamwork", "druženj", "uporabnik", "osebj", "človek",
        "zaupan", "trust", "support", "podpor", "klima", "vzdušje",
        "pripadnost", "ignor", "nerazum", "posluš", "organizac",
        "organizaciji", "organizacijo", "sestank", "meeting",
        "meetings", "management", "leader", "leadership", "manager",
        "plač", "dohod", "denar", "finanč", "nagrad", "status",
        "priznan", "revšč", "standar", "nepravič", "nestimul",
        "krivic", "dostojen", "zaposlit", "služb", "karier",
        "napredov", "varnost", "staž", "benefic", "ekonom",
        "proračun", "pokojnin", "sredstv", "zamudn", "opomin",
        "kazn", "plačev", "plačilo", "money", "salary", "financial",
        "budget", "stability", "znesek", "družb", "law", "zakon",
        "orož", "weapon", "alcohol", "economic", "level", "standard",
        "overcrowding", "crowding", "injustice", "punishment",
        "reward", "recognition"
    ],

    "Health biological unit": [
        "zdrav", "bolniš", "bolezen", "spanj", "utrujen", "izčrpan",
        "higien", "čistoč", "sleep", "rest", "dihanje", "izčrpanost",
        "utrujenost", "zdravje", "bolečina", "virus", "infekcij",
        "higiena", "prehran", "diet", "biološ", "fiziolo", "telo",
        "utrujena", "spanja", "telesno", "exhaustion"
    ]
}


# ============================================================
# 6. SCIENTIFIC SLOPE WEIGHTS
# ============================================================

SLOPE_WEIGHTS = {
    "Attentive (physical) unit": 0.85,
    "Performance unit": 1.05,
    "Individual Psychological unit": 1.00,
    "Social unit": 1.30,
    "Health biological unit": 0.90
}


RATING_SCALE = [
    (15.04, "Very low"),
    (30.04, "Low"),
    (45.04, "Medium"),
    (60.04, "Higher"),
    (75.04, "High"),
    (90.01, "Very high")
]


def rate_sigma(sigma):

    for threshold, label in RATING_SCALE:

        if sigma <= threshold:
            return label

    return "Very high"


# ============================================================
# 7. GOOGLE MODELS
# ============================================================

AVAILABLE_MODELS = [
    "-- select a model --",
    "gemini-4-hydrogen",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-2.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.6-flash",
    "gemma-4-26b-a4b-it",
    "gemma-4-31b-it",
]


MODEL_NOTES = {

    "gemini-4-hydrogen":
        "Gemini 4 Hydrogen — fast model (free tier available) for high-throughput classification.",

    "gemini-3.5-flash-lite":
        "Fast Flash-Lite model for high-throughput classification. Recommended (cheapest).",

    "gemini-3.1-flash-lite":
        "Fast and efficient Flash-Lite model for classification. Recommended (cheapest).",

    "gemini-2.5-flash-lite":
        "Lightweight Flash-Lite model suitable for fast classification. Recommended (cheapest).",

    "gemini-3.5-flash":
        "More capable general Flash model. More expensive; usually unnecessary for short-phrase classification.",

    "gemini-3.6-flash":
        "Higher-capability Flash model. More expensive; usually unnecessary for short-phrase classification.",

    "gemma-4-26b-a4b-it":
        "Gemma model for classification.",

    "gemma-4-31b-it":
        "Gemma model for classification. Larger model; usually unnecessary for this task.",
}


# ============================================================
# 8. TOKEN-OPTIMIZED AI CLASSIFICATION
#
# Optimizations in this section:
#  1. Short definitions, 1-letter category codes, short JSON keys.
#  2. Persistent per-answer cache (disk + session export/import).
#  4. PF + SF + PR answers go through ONE shared call stream, so
#     the system instruction is paid once per batch (not 3x).
#  5. On errors the batch is split in half instead of repeating
#     the whole batch; rows missing from a response are
#     re-requested on their own.
#  6. max_output_tokens guard + configurable thinking level.
#  8. Optional dictionary pre-filter for unambiguous one-word
#     answers (off by default).
#  9. "Complete missing only" support + visible error reporting.
# ============================================================

# Bump this when the prompt/schema changes so old cached answers
# are not reused with a different classification logic.
PROMPT_VERSION = "v2-compact"

CACHE_PATH = "classification_cache.json"

# Thinking level for gemini-4* models. Try "minimal" if your
# google-genai version / model accepts it (even fewer tokens).
THINKING_LEVEL = "low"

# Output token guard: base + per_row * rows, capped.
OUTPUT_TOKEN_BASE = 1500
OUTPUT_TOKENS_PER_ROW = 150
OUTPUT_TOKEN_CAP = 8192

MAX_RETRIES = 2

# Rate-limit / overload handling (429, 503 ...):
# wait with growing delays (10, 20, 40, 80, 90, 90 s) or as long as
# the API asks, then continue automatically.
TRANSIENT_RETRIES = 6
TRANSIENT_WAIT_CAP = 90

# After the first pass, answers that are still unclassified are
# retried automatically (with a pause) before the run ends.
AUTO_RESUME_PASSES = 3

# Reproducibility log (run log)
APP_VERSION = "2.1-runlog"
RUN_LOG_PATH = "run_log.jsonl"

# A dictionary root must have at least this many characters
# to be trusted by the offline pre-filter (avoids "tek", "art", "rok" ...).
PREFILTER_MIN_ROOT_LEN = 4

FATAL_MARKERS = (
    "api key not valid",
    "api_key_invalid",
    "permission_denied",
    "unauthenticated",
    "not_found",
    "is not found",
)

TRANSIENT_MARKERS = (
    "429",
    "resource_exhausted",
    "quota",
    "rate limit",
    "503",
    "unavailable",
    "overloaded",
    "deadline",
)


class FatalAPIError(Exception):
    pass


def build_classification_models(allowed_codes):

    allowed = tuple(allowed_codes) + ("N",)

    class ClassifiedItem(BaseModel):
        p: str
        c: Literal[allowed]

    class RowClassification(BaseModel):
        r: str
        i: List[ClassifiedItem]

    class BatchClassification(BaseModel):
        rows: List[RowClassification]

    return (
        ClassifiedItem,
        RowClassification,
        BatchClassification
    )


def build_system_instruction(allowed_short_names):

    defs_text = "\n".join(
        f"{FULL_TO_CODE[full]}: {CATEGORY_DEFINITIONS[full]}"
        for full in CATEGORIES_MAP.keys()
        if CATEGORY_SHORT[full] in allowed_short_names
    )

    return f"""Classify survey answers from a study on stress among public servants (Petrič, 2025).
Input lines look like [ID] text. ID is e.g. PF:12 (PF=positive, SF=stress, PR=suggestion). Ignore the role when classifying; return ID unchanged.
For each line extract EVERY meaningful phrase (opinion, stressor, positive factor, suggestion) in the original language (do not translate; keep č š ž).
Give each phrase exactly one code:
{defs_text}
N: none / too general / meaningless.
Output JSON: rows[{{r:ID, i:[{{p:phrase, c:code}}]}}]. Include every input line, with i=[] if nothing."""


@st.cache_resource(show_spinner=False)
def get_client(api_key):

    return genai.Client(api_key=api_key)


# ------------------------------------------------------------
# PERSISTENT PER-ANSWER CACHE
#
# Key  = hash(prompt version + model + units + normalized text)
# Value = [[phrase, full category name], ...]  (can be empty)
#
# The store lives in memory (shared by the Streamlit process)
# and is mirrored to CACHE_PATH on disk. On Streamlit Cloud the
# disk is not permanent, so use the export/import buttons to
# carry the cache between deployments.
# ------------------------------------------------------------

@st.cache_resource(show_spinner=False)
def get_cache_store():

    store = {}

    if os.path.exists(CACHE_PATH):

        try:

            with open(
                CACHE_PATH,
                encoding="utf-8"
            ) as f:

                data = json.load(f)

            if isinstance(data, dict):
                store.update(data)

        except Exception:
            pass

    return store


def save_cache_store(store):

    try:

        tmp_path = CACHE_PATH + ".tmp"

        with open(
            tmp_path,
            "w",
            encoding="utf-8"
        ) as f:

            json.dump(
                store,
                f,
                ensure_ascii=False
            )

        os.replace(
            tmp_path,
            CACHE_PATH
        )

    except Exception:
        pass


def make_cache_key(
    model_name,
    allowed_short_names,
    text
):

    normalized = " ".join(
        str(text).split()
    ).lower()

    raw = (
        f"{PROMPT_VERSION}|{model_name}|"
        f"{','.join(sorted(allowed_short_names))}|"
        f"{normalized}"
    )

    return hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()


def session_cache_keys():

    # Keys used/added in THIS session. Export and clear only touch
    # these, so one user never sees another user's phrases.
    return st.session_state.setdefault(
        "cache_keys_used",
        set()
    )


def valid_cache_entry(value):

    if not isinstance(value, list):
        return False

    for item in value:

        if (
            not isinstance(item, (list, tuple))
            or len(item) != 2
            or not isinstance(item[0], str)
            or item[1] not in CATEGORIES_MAP
        ):
            return False

    return True


# ------------------------------------------------------------
# MODEL CALL (single attempt) + RESILIENT WRAPPER
# ------------------------------------------------------------

def _call_model(
    client,
    model_name,
    rows,
    ctx
):

    payload = "\n".join(
        f"[{rid}] {' '.join(text.split())}"
        for rid, text in rows
    )

    max_tokens = min(
        OUTPUT_TOKEN_CAP,
        OUTPUT_TOKEN_BASE
        + OUTPUT_TOKENS_PER_ROW * len(rows)
    )

    base_kwargs = dict(
        system_instruction=ctx["system_instruction"],
        response_mime_type="application/json",
        response_schema=ctx["batch_model"],
        max_output_tokens=max_tokens,
    )

    if model_name.startswith("gemini-4"):

        try:

            config = types.GenerateContentConfig(
                **base_kwargs,
                thinking_config=types.ThinkingConfig(
                    thinking_level=THINKING_LEVEL
                ),
            )

        except Exception:

            # Older google-genai: thinking_level not supported.
            config = types.GenerateContentConfig(
                **base_kwargs
            )

    else:

        config = types.GenerateContentConfig(
            **base_kwargs,
            temperature=0.1,
        )

    pause = ctx.get("call_pause", 0.0) or 0.0

    if pause > 0:

        wait_more = pause - (
            time.time() - ctx.get("last_call", 0.0)
        )

        if wait_more > 0:
            time.sleep(wait_more)

    ctx["last_call"] = time.time()

    response = client.models.generate_content(
        model=model_name,
        contents=payload,
        config=config,
    )

    usage = getattr(
        response,
        "usage_metadata",
        None
    )

    if usage is not None:

        ctx["usage"]["in"] += (
            getattr(usage, "prompt_token_count", 0) or 0
        )

        ctx["usage"]["out"] += (
            (getattr(usage, "candidates_token_count", 0) or 0)
            + (getattr(usage, "thoughts_token_count", 0) or 0)
        )

    raw = response.text

    if not raw:
        raise ValueError("Empty model response")

    raw = re.sub(
        r"^```json|```$",
        "",
        raw.strip(),
        flags=re.MULTILINE
    ).strip()

    data = json.loads(raw)

    parsed = {}

    for row in data.get("rows", []):

        rid = str(
            row.get("r", "")
        ).strip().strip("[]")

        if not rid:
            continue

        items = []

        for item in row.get("i", []):

            code = item.get("c")

            phrase = str(
                item.get("p", "")
            ).strip()

            if (
                not phrase
                or code == "N"
                or code not in CODE_TO_FULL
                or code not in ctx["allowed_codes"]
            ):
                continue

            items.append(
                (
                    phrase.lower(),
                    CODE_TO_FULL[code]
                )
            )

        parsed[rid] = items

    return parsed


def record_api_error(ctx, e):

    msg = str(e)

    ctx["usage"]["last_error"] = msg[:400]

    log = ctx["usage"].setdefault("error_log", [])

    if len(log) < 10:

        log.append(
            f"{utc_now_iso()} {msg[:200]}"
        )


def transient_wait_seconds(msg, n):

    base = min(
        TRANSIENT_WAIT_CAP,
        10 * (2 ** n)
    )

    asked = 0.0

    m = re.search(
        r"retry[^0-9]{0,30}(\d+(?:\.\d+)?)\s*s",
        msg,
        flags=re.IGNORECASE
    )

    if m:

        try:
            asked = float(m.group(1)) + 2.0
        except Exception:
            asked = 0.0

    return min(
        max(base, asked),
        120.0
    )


def classify_rows_resilient(
    client,
    model_name,
    rows,
    ctx,
    max_retries=MAX_RETRIES
):

    """
    Returns {row_id: items} ONLY for rows that the model actually
    answered. Rows that are missing from a response are asked
    again on their own; on a hard error the batch is split in half
    instead of repeating the whole thing. Rate-limit and overload
    errors are waited out (growing delay) without splitting.
    """

    answered = {}

    pending = list(rows)

    attempt = 0

    transient_attempt = 0

    while pending and attempt < max_retries:

        try:

            parsed = _call_model(
                client,
                model_name,
                pending,
                ctx
            )

        except FatalAPIError:

            raise

        except Exception as e:

            record_api_error(ctx, e)

            msg = str(e).lower()

            compact = msg.replace(" ", "").replace("_", "")

            if "perday" in compact:

                raise FatalAPIError(
                    "Daily quota of this model/API key is exhausted. "
                    "Try again after the quota resets or choose "
                    f"another model. ({str(e)[:200]})"
                )

            if any(m in msg for m in FATAL_MARKERS):

                raise FatalAPIError(str(e))

            if any(m in msg for m in TRANSIENT_MARKERS):

                if transient_attempt >= TRANSIENT_RETRIES:

                    # Give up on this batch for now; the automatic
                    # continuation will try these rows again later.
                    break

                wait = transient_wait_seconds(
                    str(e),
                    transient_attempt
                )

                transient_attempt += 1

                notify = ctx.get("notify")

                if notify:

                    notify(
                        f"⏳ API limit or overload — waiting "
                        f"{wait:.0f} s, then continuing automatically "
                        f"(attempt {transient_attempt}/{TRANSIENT_RETRIES})."
                    )

                time.sleep(wait)

                continue

            attempt += 1

            if len(pending) > 1:

                mid = len(pending) // 2

                answered.update(
                    classify_rows_resilient(
                        client,
                        model_name,
                        pending[:mid],
                        ctx,
                        max_retries
                    )
                )

                answered.update(
                    classify_rows_resilient(
                        client,
                        model_name,
                        pending[mid:],
                        ctx,
                        max_retries
                    )
                )

                return answered

            time.sleep(1.5 * attempt)

            continue

        attempt += 1

        pending_ids = {
            rid for rid, _ in pending
        }

        for rid, items in parsed.items():

            if rid in pending_ids:
                answered[rid] = items

        pending = [
            (rid, text)
            for rid, text in pending
            if rid not in answered
        ]

    return answered


def chunk_list(lst, size):

    if size <= 0:
        size = 1

    for i in range(0, len(lst), size):
        yield lst[i:i + size]


# ------------------------------------------------------------
# ADAPTIVE BATCHING (by text length)
#
# Short answers are grouped into large batches (up to max_rows),
# long answers into small batches (but never fewer than
# min_rows rows, unless max_rows itself is smaller).
#
# A batch is closed when it already holds at least min_rows rows
# AND either it reached max_rows OR adding the next row would
# exceed the character budget.
#
# Row order is preserved, so the results stay aligned with the
# original dataframe rows.
# ------------------------------------------------------------

ADAPTIVE_MIN_ROWS = 5
ADAPTIVE_CHAR_BUDGET = 3000


def adaptive_chunk_rows(
    rows,
    max_rows,
    min_rows=ADAPTIVE_MIN_ROWS,
    char_budget=ADAPTIVE_CHAR_BUDGET
):

    if max_rows <= 0:
        max_rows = 1

    min_rows = max(
        1,
        min(min_rows, max_rows)
    )

    batch = []
    chars = 0

    for rid, text in rows:

        length = len(text)

        if (
            batch
            and len(batch) >= min_rows
            and (
                len(batch) >= max_rows
                or chars + length > char_budget
            )
        ):

            yield batch

            batch = []
            chars = 0

        batch.append(
            (rid, text)
        )

        chars += length

    if batch:
        yield batch


def run_ai_classification_merged(
    client,
    model_name,
    df,
    role_cols,
    allowed_short_names,
    batch_size,
    progress_label,
    adaptive=True,
    hybrid_prefilter=False,
    ignore_cache=False,
    call_pause=0.0
):

    """
    Classifies PF, SF and PR answers in ONE shared stream of
    batches. Returns:

        results   {"PF:12": [(phrase, category), ...], ...}
        missing   {"PF": n, "SF": n, "PR": n}
        stats     {"cache": n, "prefilter": n, "api": n}
        usage     {"in": tokens, "out": tokens}
        sources   {"PF:12": "api" | "cache" | "prefilter", ...}
    """

    if batch_size <= 0:
        batch_size = 1

    for role, col in role_cols:

        if col not in df.columns:

            raise ValueError(
                f"Selected column '{col}' does not exist "
                f"in the dataset."
            )

    allowed_codes = {
        FULL_TO_CODE[SHORT_TO_FULL[s]]
        for s in allowed_short_names
    }

    (
        _,
        _,
        batch_class_model
    ) = build_classification_models(
        sorted(allowed_codes)
    )

    ctx = {
        "system_instruction": build_system_instruction(
            allowed_short_names
        ),
        "batch_model": batch_class_model,
        "allowed_codes": allowed_codes,
        "usage": {"in": 0, "out": 0},
        "call_pause": call_pause
    }

    store = get_cache_store()

    used_keys = session_cache_keys()

    results = {}

    pending = []

    rid_to_key = {}

    rid_to_role = {}

    stats = Counter()

    rid_source = {}

    for role, col in role_cols:

        for idx, value in df[col].dropna().items():

            text = str(value)

            rid = f"{role}:{idx}"

            rid_to_role[rid] = role

            # --- optional dictionary pre-filter --------------
            if hybrid_prefilter:

                pre_items = prefilter_offline(
                    text,
                    allowed_short_names
                )

                if pre_items is not None:

                    results[rid] = pre_items

                    rid_source[rid] = "prefilter"

                    stats["prefilter"] += 1

                    continue

            # --- cache lookup --------------------------------
            ckey = make_cache_key(
                model_name,
                allowed_short_names,
                text
            )

            if (
                not ignore_cache
                and ckey in store
                and valid_cache_entry(store[ckey])
            ):

                results[rid] = [
                    (p, c)
                    for p, c in store[ckey]
                ]

                used_keys.add(ckey)

                rid_source[rid] = "cache"

                stats["cache"] += 1

                continue

            pending.append(
                (rid, text)
            )

            rid_to_key[rid] = ckey

    def make_batches(items):

        if adaptive:

            return list(
                adaptive_chunk_rows(
                    items,
                    batch_size
                )
            )

        return list(
            chunk_list(
                items,
                batch_size
            )
        )

    fatal = False

    if pending:

        progress = st.progress(
            0.0,
            text=progress_label
        )

        status_box = st.empty()

        ctx["notify"] = lambda m: status_box.info(m)

        total_pending = len(pending)

        try:

            for pass_no in range(AUTO_RESUME_PASSES + 1):

                remaining = [
                    (rid, text)
                    for rid, text in pending
                    if rid not in results
                ]

                if not remaining or fatal:
                    break

                if pass_no > 0:

                    wait = min(120, 30 * pass_no)

                    status_box.info(
                        f"🔁 Automatic continuation {pass_no}/"
                        f"{AUTO_RESUME_PASSES}: {len(remaining)} answers "
                        f"are still unclassified. Waiting {wait} s ..."
                    )

                    time.sleep(wait)

                consecutive_failures = 0

                for batch in make_batches(remaining):

                    try:

                        answered = classify_rows_resilient(
                            client,
                            model_name,
                            batch,
                            ctx
                        )

                    except FatalAPIError as e:

                        st.error(
                            f"Classification stopped: {e}"
                        )

                        fatal = True

                        break

                    for rid, items in answered.items():

                        results[rid] = items

                        ckey = rid_to_key[rid]

                        store[ckey] = [
                            [p, c]
                            for p, c in items
                        ]

                        used_keys.add(ckey)

                        rid_source[rid] = "api"

                        stats["api"] += 1

                    if answered:
                        consecutive_failures = 0
                    else:
                        consecutive_failures += 1

                    # Save after every batch: nothing is lost if the
                    # browser tab or the server stops mid-run.
                    save_cache_store(store)

                    done = sum(
                        1 for rid, _ in pending
                        if rid in results
                    )

                    progress.progress(
                        min(done / max(total_pending, 1), 1.0),
                        text=progress_label
                    )

                    if consecutive_failures >= 3:

                        break

        finally:

            save_cache_store(store)

            progress.empty()

            status_box.empty()

    missing = Counter()

    for rid, _ in pending:

        if rid not in results:
            missing[rid_to_role[rid]] += 1

    return (
        results,
        dict(missing),
        dict(stats),
        ctx["usage"],
        rid_source
    )


# ============================================================
# 9. OFFLINE CLASSIFICATION
# ============================================================

def clean_and_tokenize(text):

    if not isinstance(text, str):
        return []

    text = text.lower()

    text = re.sub(
        r"[^\w\s]",
        " ",
        text,
        flags=re.UNICODE
    )

    words = text.split()

    return [
        w
        for w in words
        if w not in SLO_STOPWORDS
        and len(w) > 2
    ]


def classify_word_with_root(
    word,
    allowed_short_names
):

    priority_order = [
        "Social unit",
        "Performance unit",
        "Individual Psychological unit",
        "Health biological unit",
        "Attentive (physical) unit"
    ]

    for cat in priority_order:

        if CATEGORY_SHORT[cat] not in allowed_short_names:
            continue

        for koren in CATEGORIES_MAP[cat]:

            pattern = (
                rf"\b{re.escape(koren)}\w*\b"
            )

            if re.search(
                pattern,
                word,
                flags=re.IGNORECASE
            ):
                return cat, koren

    return None, None


def classify_word_single(
    word,
    allowed_short_names
):

    cat, _ = classify_word_with_root(
        word,
        allowed_short_names
    )

    return cat


def prefilter_offline(
    text,
    allowed_short_names
):

    """
    Optional hybrid pre-filter. Returns a list of items if the
    answer can be classified safely WITHOUT the AI model, or None
    if the answer must go to the model.

    Safe cases:
      - the answer has no letters at all ("/", "-", "...") -> []
      - the answer is a single meaningful word that matches a
        dictionary root of at least PREFILTER_MIN_ROOT_LEN chars.
    """

    if not re.search(r"[^\W\d_]", text):
        return []

    tokens = clean_and_tokenize(text)

    if len(tokens) != 1 or len(text.split()) > 2:
        return None

    cat, root = classify_word_with_root(
        tokens[0],
        allowed_short_names
    )

    if cat is None or len(root) < PREFILTER_MIN_ROOT_LEN:
        return None

    return [
        (tokens[0], cat)
    ]


def run_offline_classification(
    df,
    col,
    allowed_short_names
):

    if col not in df.columns:

        raise ValueError(
            f"Selected column '{col}' does not exist in the dataset."
        )

    classified = []
    per_row_categories = []
    per_row_items = []

    for row in df[col].dropna():

        row_cats = []
        row_items = []

        for kw in clean_and_tokenize(row):

            cat = classify_word_single(
                kw,
                allowed_short_names
            )

            if cat:

                classified.append(
                    (kw, cat)
                )

                row_cats.append(cat)

                row_items.append(
                    (kw, cat)
                )

        per_row_categories.append(
            row_cats
        )

        per_row_items.append(
            row_items
        )

    return (
        classified,
        per_row_categories,
        per_row_items
    )


# ============================================================
# 10. MATHEMATICAL LOGIC
# ============================================================

def calculate_fo_real_aggregate(
    classified,
    n_override
):

    all_words = [
        w for w, _ in classified
    ]

    fo = len(all_words)

    fr = len(
        set(all_words)
    )

    if fr == 0 or n_override == 0:

        return (
            0.0001,
            fo,
            fr
        )

    rho_o = fo / n_override

    c_o = fo / fr

    fo_real = (
        c_o * rho_o
    ) / 10.0

    return (
        fo_real,
        fo,
        fr
    )


def compute_category_factors(
    classified,
    n_override,
    active_categories,
    weighting_mode="volume"
):

    words_by_cat = defaultdict(list)

    for word, category in classified:

        words_by_cat[category].append(
            word
        )

    result = {}

    # Role-level totals (needed for Eq. 3 of the paper)
    fo_all = len(classified)
    fr_all = len(
        set(w for w, _ in classified)
    )

    for category in active_categories:

        words = words_by_cat.get(
            category,
            []
        )

        fE = len(words)

        frE = len(
            set(words)
        )

        if weighting_mode == "paper":

            # Petrič 2025, Eq. (3):
            # C_E = (f_o - f_E) / (f_r - f_rE)
            # (complexity of the opinions OUTSIDE the unit)
            CE = (
                (fo_all - fE) / (fr_all - frE)
                if (fr_all - frE) > 0
                else 0.0001
            )

        elif weighting_mode == "concentration":

            CE = (
                fE / frE
                if frE > 0
                else 0.0001
            )

        else:

            CE = 1.0

        rho = (
            fE / n_override
            if n_override
            else 0.0
        )

        F = (
            CE * rho
        ) / 10.0

        result[category] = {
            "fE": fE,
            "frE": frE,
            "CE": CE,
            "rho": rho,
            "F": F
        }

    return result


def sigma_argument(
    f_sf,
    f_pr,
    f_pf
):

    if f_pf <= 0:
        f_pf = 0.0001

    argument = (
        f_sf * f_pr
    ) / f_pf

    return max(
        argument,
        0.0
    )


def sigma_deg(
    f_sf,
    f_pr,
    f_pf
):

    arg = sigma_argument(
        f_sf,
        f_pr,
        f_pf
    )

    sigma_rad = math.asin(
        math.sqrt(
            min(arg, 1.0)
        )
    )

    return math.degrees(
        sigma_rad
    )


def compute_category_sigmas(
    factors_sf,
    factors_pf,
    factors_pr,
    sigma_total_argument,
    is_summary,
    active_categories,
    use_unit_weights=False,
    independent=False
):

    raw_scores = {}

    for category in active_categories:

        f_pf = factors_pf[
            category
        ]["F"]

        f_sf = factors_sf[
            category
        ]["F"]

        f_pr = factors_pr[
            category
        ]["F"]

        if is_summary and f_sf > 0:

            f_pr = min(
                f_pr,
                f_sf * 1.5
            )

        argument = sigma_argument(
            f_sf,
            f_pr,
            f_pf
        )

        if use_unit_weights:

            bonus = (
                1.15
                if category == "Social unit"
                else 1.0
            )

            weighted_score = (
                argument
                * SLOPE_WEIGHTS[category]
                * bonus
            )

        else:

            weighted_score = argument

        raw_scores[category] = (
            weighted_score
        )

    total_score = sum(
        raw_scores.values()
    )

    results = {}

    if independent:

        # Paper (Eq. 6-11): every unit gets its own
        # sigma = arcsin(sqrt(F_SF * F_PR / F_PF)).
        # Units are NOT forced to sum to the total.
        for category in active_categories:

            results[category] = {
                "sigma": math.degrees(
                    math.asin(
                        math.sqrt(
                            min(raw_scores[category], 1.0)
                        )
                    )
                ),
                "weight_share": (
                    raw_scores[category] / total_score
                    if total_score > 0
                    else 0.0
                )
            }

        return (
            results,
            total_score
        )

    if total_score <= 0:

        for category in active_categories:

            results[category] = {
                "sigma": 0.0,
                "weight_share": 0.0
            }

        return (
            results,
            0.0
        )

    for category in active_categories:

        share = (
            raw_scores[category]
            / total_score
        )

        scaled_argument = min(
            sigma_total_argument * share,
            1.0
        )

        sigma = math.degrees(
            math.asin(
                math.sqrt(
                    scaled_argument
                )
            )
        )

        results[category] = {
            "sigma": sigma,
            "weight_share": share
        }

    return (
        results,
        total_score
    )


def calculate_energy(sigma):

    W_I = 2500.0

    W_EU = (
        W_I
        - (W_I * sigma / 90.0)
    )

    eta = (
        W_EU / W_I
    ) * 100.0

    loss = (
        W_I - W_EU
    )

    return (
        W_EU,
        eta,
        loss
    )


# ============================================================
# 11. FACTOR / OPINION NETWORK
# ============================================================

ROLE_LABELS = {
    "PF": "Positive",
    "SF": "Stress-related",
    "PR": "Opinion / suggestion"
}


ROLE_CRITICALITY = {
    "PF": 0.5,
    "SF": 3.0,
    "PR": 1.5
}


NETWORK_CATEGORY_COLORS = {
    "Attentive (physical) unit": "#3b82f6",
    "Performance unit": "#8b5cf6",
    "Individual Psychological unit": "#f59e0b",
    "Social unit": "#ef4444",
    "Health biological unit": "#10b981"
}


NETWORK_ROLE_COLORS = {
    "PF": "#2563eb",
    "SF": "#dc2626",
    "PR": "#16a34a"
}


def normalize_network_phrase(phrase):

    return re.sub(
        r"\s+",
        " ",
        str(phrase).strip().lower()
    )


def build_network_data(
    analysis,
    max_nodes=25,
    use_unit_weights=False
):

    """
    Builds the common graph data used by both:

    1. Plotly report network.
    2. PyVis interactive network.

    The important difference is that the application network is
    rendered with PyVis, which allows the user to drag nodes
    directly with the mouse.
    """

    node_data = defaultdict(
        lambda: {
            "count": 0,
            "roles": Counter(),
            "categories": Counter(),
            "criticality": 0.0
        }
    )

    # --------------------------------------------------------
    # IMPORTANT:
    # Use the original row positions where possible.
    # This prevents PF/SF/PR answers from being incorrectly
    # merged when columns contain different numbers of
    # non-empty cells.
    # --------------------------------------------------------

    row_documents = defaultdict(set)

    for role in ROLE_LABELS:

        items_by_row = analysis[role].get(
            "items_by_original_row",
            {}
        )

        for original_row, items in items_by_row.items():

            for phrase, category in items:

                key = normalize_network_phrase(
                    phrase
                )

                if not key or len(key) < 2:
                    continue

                node_data[key]["count"] += 1

                node_data[key]["roles"][role] += 1

                node_data[key]["categories"][category] += 1

                criticality = ROLE_CRITICALITY[role]
                if use_unit_weights:
                    criticality *= SLOPE_WEIGHTS.get(category, 1.0)

                node_data[key]["criticality"] += criticality

                row_documents[original_row].add(
                    key
                )

    if not node_data:
        return None

    max_nodes = max(
        5,
        min(
            50,
            int(max_nodes)
        )
    )

    selected = sorted(
        node_data,
        key=lambda x: (
            node_data[x]["criticality"],
            node_data[x]["count"]
        ),
        reverse=True
    )[:max_nodes]

    selected_set = set(selected)

    graph = nx.Graph()

    for node in selected:

        d = node_data[node]

        category = (
            d["categories"]
            .most_common(1)[0][0]
        )

        role = (
            d["roles"]
            .most_common(1)[0][0]
        )

        graph.add_node(
            node,
            criticality=d["criticality"],
            count=d["count"],
            category=category,
            role=role
        )

    edge_counts = Counter()

    for row_nodes in row_documents.values():

        nodes = sorted(
            row_nodes.intersection(
                selected_set
            )
        )

        for i in range(len(nodes)):

            for j in range(i + 1, len(nodes)):

                edge_counts[
                    (nodes[i], nodes[j])
                ] += 1

    for (a, b), strength in edge_counts.items():

        graph.add_edge(
            a,
            b,
            strength=strength
        )

    return graph


# ============================================================
# 12. PLOTLY NETWORK FOR REPORT
# ============================================================

def build_plotly_network(graph):

    if graph is None or len(graph.nodes) == 0:
        return None

    if len(graph) == 1:

        only_node = next(
            iter(graph.nodes)
        )

        pos = {
            only_node: (0, 0)
        }

    else:

        pos = nx.spring_layout(
            graph,
            seed=42,
            k=1.7 / math.sqrt(
                max(
                    len(graph.nodes),
                    1
                )
            ),
            iterations=150,
            weight="strength"
        )

    fig = go.Figure()

    edge_styles = [
        (
            "strong",
            3,
            4.5,
            "solid",
            "Strong connection"
        ),
        (
            "medium",
            2,
            2.5,
            "solid",
            "Moderate connection"
        ),
        (
            "weak",
            1,
            1.2,
            "dash",
            "Weak / dashed connection"
        )
    ]

    for (
        style_name,
        min_strength,
        width,
        dash,
        legend_name
    ) in edge_styles:

        x = []
        y = []

        for a, b, data in graph.edges(
            data=True
        ):

            strength = data["strength"]

            qualifies = (
                strength >= min_strength
                if style_name != "weak"
                else strength == 1
            )

            if not qualifies:
                continue

            x.extend([
                pos[a][0],
                pos[b][0],
                None
            ])

            y.extend([
                pos[a][1],
                pos[b][1],
                None
            ])

        if x:

            fig.add_trace(
                go.Scatter(
                    x=x,
                    y=y,
                    mode="lines",
                    line=dict(
                        width=width,
                        dash=dash
                    ),
                    hoverinfo="skip",
                    name=legend_name
                )
            )

    for category in CATEGORY_SHORT:

        nodes = [
            n
            for n in graph.nodes
            if graph.nodes[n]["category"]
            == category
        ]

        if not nodes:
            continue

        xs = [
            pos[n][0]
            for n in nodes
        ]

        ys = [
            pos[n][1]
            for n in nodes
        ]

        sizes = [
            16
            + 9
            * math.sqrt(
                max(
                    graph.nodes[n]["criticality"],
                    0.1
                )
            )
            for n in nodes
        ]

        hover = [
            (
                f"<b>{html.escape(n)}</b><br>"
                f"Unit: "
                f"{CATEGORY_SHORT[graph.nodes[n]['category']]}<br>"
                f"Role: "
                f"{ROLE_LABELS[graph.nodes[n]['role']]}<br>"
                f"Occurrences: "
                f"{graph.nodes[n]['count']}<br>"
                f"Criticality: "
                f"{graph.nodes[n]['criticality']:.2f}"
            )
            for n in nodes
        ]

        fig.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="markers+text",
                text=nodes,
                textposition="top center",
                marker=dict(
                    size=sizes,
                    line=dict(width=1)
                ),
                hovertext=hover,
                hoverinfo="text",
                name=CATEGORY_SHORT[category]
            )
        )

    fig.update_layout(
        title=(
            "Factor & opinion network — "
            "node size = criticality"
        ),
        height=720,
        template="plotly_white",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            x=0
        ),
        margin=dict(
            l=20,
            r=20,
            t=80,
            b=20
        )
    )

    fig.update_xaxes(
        showgrid=False,
        zeroline=False,
        visible=False
    )

    fig.update_yaxes(
        showgrid=False,
        zeroline=False,
        visible=False,
        scaleanchor="x",
        scaleratio=1
    )

    return fig


# ============================================================
# 13. PYVIS INTERACTIVE NETWORK
# ============================================================

def build_pyvis_network(graph):

    if graph is None or len(graph.nodes) == 0:

        return None

    net = Network(
        height="720px",
        width="100%",
        bgcolor="#ffffff",
        font_color="#1f2937",
        directed=False,
        notebook=False,
        cdn_resources="in_line"
    )

    # --------------------------------------------------------
    # PHYSICS
    # --------------------------------------------------------

    net.set_options(
        """
        {
          "interaction": {
            "dragNodes": true,
            "dragView": true,
            "zoomView": true,
            "hover": true,
            "navigationButtons": true,
            "keyboard": true
          },

          "physics": {
            "enabled": true,
            "solver": "forceAtlas2Based",

            "forceAtlas2Based": {
              "gravitationalConstant": -70,
              "centralGravity": 0.008,
              "springLength": 160,
              "springConstant": 0.045,
              "damping": 0.82,
              "avoidOverlap": 1.0
            },

            "minVelocity": 0.75,
            "stabilization": {
              "enabled": true,
              "iterations": 250,
              "updateInterval": 25,
              "fit": true
            }
          },

          "nodes": {
            "shape": "dot",
            "font": {
              "size": 15,
              "face": "Arial",
              "strokeWidth": 3,
              "strokeColor": "#ffffff"
            },
            "borderWidth": 1.5
          },

          "edges": {
            "smooth": {
              "enabled": true,
              "type": "dynamic"
            },
            "color": {
              "inherit": false,
              "color": "#94a3b8",
              "highlight": "#334155"
            },
            "selectionWidth": 2,
            "hoverWidth": 2
          }
        }
        """
    )

    # --------------------------------------------------------
    # NODES
    # --------------------------------------------------------

    for node in graph.nodes:

        data = graph.nodes[node]

        category = data["category"]

        role = data["role"]

        criticality = float(
            data["criticality"]
        )

        size = (
            18
            + 10
            * math.sqrt(
                max(
                    criticality,
                    0.1
                )
            )
        )

        color = NETWORK_CATEGORY_COLORS.get(
            category,
            "#64748b"
        )

        role_label = ROLE_LABELS.get(
            role,
            role
        )

        tooltip = (
            f"<b>{html.escape(node)}</b><br>"
            f"Unit: "
            f"{html.escape(CATEGORY_SHORT.get(category, category))}<br>"
            f"Role: "
            f"{html.escape(role_label)}<br>"
            f"Occurrences: "
            f"{data['count']}<br>"
            f"Criticality: "
            f"{criticality:.2f}"
        )

        net.add_node(
            node,
            label=node,
            title=tooltip,
            size=size,
            color={
                "background": color,
                "border": "#334155",
                "highlight": {
                    "background": color,
                    "border": "#111827"
                },
                "hover": {
                    "background": color,
                    "border": "#111827"
                }
            },
            borderWidth=2,
            font={
                "size": 15,
                "face": "Arial",
                "strokeWidth": 3,
                "strokeColor": "#ffffff"
            }
        )

    # --------------------------------------------------------
    # EDGES
    # --------------------------------------------------------

    for a, b, data in graph.edges(
        data=True
    ):

        strength = int(
            data.get(
                "strength",
                1
            )
        )

        if strength >= 3:

            width = 5

            color = {
                "color": "#64748b",
                "highlight": "#1e293b",
                "hover": "#1e293b"
            }

        elif strength == 2:

            width = 3

            color = {
                "color": "#94a3b8",
                "highlight": "#475569",
                "hover": "#475569"
            }

        else:

            width = 1.5

            color = {
                "color": "#cbd5e1",
                "highlight": "#64748b",
                "hover": "#64748b"
            }

        net.add_edge(
            a,
            b,
            value=strength,
            width=width,
            dashes=(strength == 1),
            title=(
                f"Co-occurrence: {strength}"
            ),
            color=color
        )

    # --------------------------------------------------------
    # GENERATE HTML
    # --------------------------------------------------------

    return net.generate_html()


# ============================================================
# 14. NETWORK TABLE
# ============================================================

def build_network_table(graph):

    if graph is None:

        return None

    rows = []

    for node in sorted(
        graph.nodes,
        key=lambda x:
            graph.nodes[x]["criticality"],
        reverse=True
    ):

        rows.append(
            {
                "Node": node,
                "Unit": CATEGORY_SHORT[
                    graph.nodes[node]["category"]
                ],
                "Role": ROLE_LABELS[
                    graph.nodes[node]["role"]
                ],
                "Occurrences": graph.nodes[node]["count"],
                "Criticality": round(
                    graph.nodes[node]["criticality"],
                    2
                )
            }
        )

    return pd.DataFrame(rows)


# ============================================================
# 15. HTML REPORT EXPORT
# ============================================================

def build_report_html(
    title,
    model_name,
    classification_mode,
    sigma_total,
    W_EU,
    eta,
    loss,
    n_input,
    res_df,
    unit_fig,
    role_tree_fig,
    network_fig,
    net_df,
    text_sections=None,
    run_log_sections=None
):

    generated = time.strftime(
        "%Y-%m-%d %H:%M"
    )

    parts = [

        f"<h1>{html.escape(title)}</h1>",

        (
            f"<p>"
            f"<b>Generated / Ustvarjeno:</b> "
            f"{generated}<br>"
            f"<b>Mode / Način:</b> "
            f"{html.escape(classification_mode)}<br>"
            f"<b>Model:</b> "
            f"{html.escape(model_name or 'Offline dictionary')}<br>"
            f"<b>N:</b> {n_input}"
            f"</p>"
        ),

        (
            "<h2>"
            "Overall results / Skupni rezultati"
            "</h2>"
        ),

        (
            "<div class='result-box'>"
            "<p>"
            "<b>Stress intensity / Stresna intenzivnost:</b> "
            f"{sigma_total:.2f} °S<br>"
            "<b>Rating / Ocena:</b> "
            f"{html.escape(rate_sigma(sigma_total))}<br>"
            "<b>Efficiency / Učinkovitost:</b> "
            f"{eta:.1f}%<br>"
            "<b>Energy loss / Izguba energije:</b> "
            f"{loss:.0f} Kcal<br>"
            "<b>Useful energy / Koristna energija:</b> "
            f"{W_EU:.0f} Kcal"
            "</p>"
            "</div>"
        ),

        (
            "<h2>"
            "Distribution by scientific unit / "
            "Porazdelitev po znanstvenih enotah"
            "</h2>"
        ),

        res_df.to_html(
            index=False,
            border=0,
            classes="report-table",
            justify="left"
        )
    ]

    # --------------------------------------------------------
    # TEXT SECTIONS
    # --------------------------------------------------------

    if text_sections:

        for heading, body in text_sections:

            safe_body = (
                html.escape(
                    str(body)
                ).replace(
                    "\n",
                    "<br>"
                )
            )

            parts.append(
                f"<h2>{html.escape(str(heading))}</h2>"
            )

            parts.append(
                f"<div class='text-section'>"
                f"{safe_body}"
                f"</div>"
            )

    # --------------------------------------------------------
    # PLOTLY VISUALIZATIONS
    # --------------------------------------------------------

    plotly_added = False

    visualizations = [

        (
            "Stress intensity by scientific unit / "
            "Stresna intenzivnost po znanstvenih enotah",
            unit_fig
        ),

        (
            "All classified phrases by role and unit / "
            "Vsi klasificirani izrazi po vlogi in enoti",
            role_tree_fig
        ),

        (
            "Factor and opinion network / "
            "Omrežje dejavnikov in mnenj",
            network_fig
        )
    ]

    for heading, fig in visualizations:

        if fig is None:
            continue

        parts.append(
            f"<h2>{html.escape(heading)}</h2>"
        )

        try:

            plot_html = fig.to_html(
                full_html=False,
                include_plotlyjs=(
                    "cdn"
                    if not plotly_added
                    else False
                ),
                config={
                    "responsive": True,
                    "displaylogo": False
                }
            )

            parts.append(
                plot_html
            )

            plotly_added = True

        except Exception as e:

            parts.append(
                "<p><i>"
                "Visualization could not be embedded "
                "in the HTML report: "
                f"{html.escape(str(e))}"
                "</i></p>"
            )

    # --------------------------------------------------------
    # NETWORK TABLE
    # --------------------------------------------------------

    if (
        net_df is not None
        and not net_df.empty
    ):

        parts.append(
            "<h2>"
            "Critical network nodes / "
            "Kritična vozlišča omrežja"
            "</h2>"
        )

        parts.append(
            net_df.to_html(
                index=False,
                border=0,
                classes="report-table",
                justify="left"
            )
        )

    # --------------------------------------------------------
    # RUN LOG (reproducibility record)
    # Items are (heading, ready-made HTML fragment).
    # --------------------------------------------------------

    if run_log_sections:

        for heading, fragment in run_log_sections:

            parts.append(
                f"<h2>{html.escape(str(heading))}</h2>"
            )

            parts.append(fragment)

    # --------------------------------------------------------
    # COMPLETE HTML
    # --------------------------------------------------------

    return f"""<!doctype html>
<html lang="en">

<head>

<meta charset="UTF-8">

<meta http-equiv="Content-Type"
      content="text/html; charset=UTF-8">

<meta
    name="viewport"
    content="width=device-width, initial-scale=1"
>

<title>{html.escape(title)}</title>

<style>

* {{
    box-sizing: border-box;
}}

body {{
    font-family:
        "Segoe UI",
        "Noto Sans",
        Arial,
        Helvetica,
        sans-serif;

    margin: 0;
    padding: 35px;

    color: #1f2937;
    background: #ffffff;

    line-height: 1.55;

    font-size: 15px;
}}

h1 {{
    color: #111827;
    font-size: 30px;
    margin-bottom: 8px;
}}

h2 {{
    color: #1f2937;
    font-size: 21px;
    margin-top: 42px;
    margin-bottom: 15px;

    border-bottom: 2px solid #e5e7eb;
    padding-bottom: 7px;
}}

p {{
    margin: 8px 0 14px;
}}

.result-box {{
    background: #f8fafc;
    border: 1px solid #dbe3ec;
    border-radius: 12px;
    padding: 16px 20px;
    margin: 15px 0 25px;
}}

.text-section {{
    white-space: normal;
    background: #f8fafc;
    border-left: 4px solid #94a3b8;
    padding: 12px 16px;
    margin: 10px 0 20px;
}}

.report-table {{
    border-collapse: collapse;
    width: 100%;
    margin: 15px 0 30px;
    font-size: 14px;
}}

.report-table th,
.report-table td {{
    border: 1px solid #d1d5db;
    padding: 8px 10px;
    text-align: left;
    vertical-align: top;
}}

.report-table th {{
    background: #f1f5f9;
    font-weight: 700;
}}

.report-table tr:nth-child(even) {{
    background: #f8fafc;
}}

.js-plotly-plot {{
    width: 100% !important;
    margin: 10px 0 35px 0;
}}

.footer {{
    margin-top: 50px;
    padding-top: 15px;
    border-top: 1px solid #e5e7eb;
    color: #64748b;
    font-size: 12px;
}}

@media print {{

    body {{
        padding: 15px;
        font-size: 12px;
    }}

    h1 {{
        font-size: 24px;
    }}

    h2 {{
        font-size: 17px;
        page-break-after: avoid;
    }}

    .js-plotly-plot {{
        page-break-inside: avoid;
    }}

    .report-table {{
        page-break-inside: avoid;
    }}
}}

</style>

</head>

<body>

{''.join(parts)}

<div class="footer">
    Petrič Stress Analysis Pro<br>
    Scientific basis: Karl Petrič, <i>Gaining knowledge through understanding distress and positive factors in social environments</i>, European Review of Applied Sociology, 2025. DOI: 10.2478/eras-2025-0003
</div>

</body>

</html>"""


# ============================================================
# 15b. CLASSIFICATION RUNNER
#
# This is the ONLY place where the AI model is called.
# It runs exclusively after a click on the Action button
# (or on "Complete missing only").
#
# PF, SF and PR answers are sent through ONE shared stream of
# batches, so the system instruction is paid once per batch.
# ============================================================

# ------------------------------------------------------------
# RUN LOG HELPERS (reproducibility record)
#
# Every click on Action = one run with a unique run_id. For each
# run the app records, per expression: role, original row, phrase,
# unit and the SOURCE of the decision (api / cache / prefilter /
# dictionary / missing). Together with the run metadata (full
# prompt, model, parameters, software versions) this allows an
# independent calculation of inter-run agreement (Fleiss' kappa).
# ------------------------------------------------------------

LOG_COLUMNS = [
    "run_id",
    "timestamp_utc",
    "model",
    "prompt_sha256",
    "role",
    "column",
    "original_row",
    "expr_index",
    "phrase",
    "unit",
    "source",
    "answer_text"
]


def utc_now_iso():

    return datetime.now(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def software_versions():

    versions = {
        "python": sys.version.split()[0],
        "platform": platform.platform()
    }

    try:

        from importlib import metadata

        for pkg in (
            "streamlit",
            "pandas",
            "google-genai",
            "pydantic",
            "networkx",
            "pyvis",
            "plotly"
        ):

            try:
                versions[pkg] = metadata.version(pkg)
            except Exception:
                versions[pkg] = "unknown"

    except Exception:
        pass

    return versions


def make_log_rows(
    run_id,
    timestamp,
    model_label,
    prompt_sha,
    role,
    col,
    df,
    non_empty_index,
    per_row_items,
    source_of
):

    """
    One record per classified expression. A response that
    produced no expression still gets ONE record with an empty
    phrase/unit, so the log proves that the row was processed.
    """

    rows = []

    for idx, items in zip(
        non_empty_index,
        per_row_items
    ):

        source = source_of(idx)

        answer_text = str(
            df[col].loc[idx]
        )

        if not items:

            rows.append(
                {
                    "run_id": run_id,
                    "timestamp_utc": timestamp,
                    "model": model_label,
                    "prompt_sha256": prompt_sha,
                    "role": role,
                    "column": str(col),
                    "original_row": int(idx)
                    if isinstance(idx, (int,))
                    or str(idx).lstrip("-").isdigit()
                    else str(idx),
                    "expr_index": 0,
                    "phrase": "",
                    "unit": "",
                    "source": source,
                    "answer_text": answer_text
                }
            )

            continue

        for k, (phrase, category) in enumerate(
            items,
            start=1
        ):

            rows.append(
                {
                    "run_id": run_id,
                    "timestamp_utc": timestamp,
                    "model": model_label,
                    "prompt_sha256": prompt_sha,
                    "role": role,
                    "column": str(col),
                    "original_row": int(idx)
                    if isinstance(idx, (int,))
                    or str(idx).lstrip("-").isdigit()
                    else str(idx),
                    "expr_index": k,
                    "phrase": phrase,
                    "unit": CATEGORY_SHORT.get(
                        category,
                        category
                    ),
                    "source": source,
                    "answer_text": answer_text
                }
            )

    return rows


def append_run_log_file(
    run_id,
    run_meta,
    summary,
    records
):

    """
    Append-only JSON-lines archive on disk (without the original
    answer texts). On Streamlit Cloud the disk is not permanent,
    so the download buttons remain the reliable way to archive.
    """

    try:

        with open(
            RUN_LOG_PATH,
            "a",
            encoding="utf-8"
        ) as f:

            f.write(
                json.dumps(
                    {
                        "type": "run_meta",
                        "run_id": run_id,
                        "meta": run_meta,
                        "summary": summary
                    },
                    ensure_ascii=False
                ) + "\n"
            )

            for r in records:

                clean = {
                    k: v
                    for k, v in r.items()
                    if k != "answer_text"
                }

                clean["type"] = "expression"

                f.write(
                    json.dumps(
                        clean,
                        ensure_ascii=False
                    ) + "\n"
                )

    except Exception:
        pass


def fleiss_kappa(rating_rows, categories):

    """
    rating_rows: list of lists; each inner list holds the unit
    assigned to ONE item by each of the n runs.
    """

    N = len(rating_rows)

    if N == 0:
        return None

    n = len(rating_rows[0])

    if n < 2:
        return None

    counts_per_cat = Counter()

    p_i = []

    for ratings in rating_rows:

        c = Counter(ratings)

        counts_per_cat.update(c)

        p_i.append(
            (
                sum(v * v for v in c.values()) - n
            ) / (n * (n - 1))
        )

    p_bar = sum(p_i) / N

    p_e = sum(
        (counts_per_cat[cat] / (N * n)) ** 2
        for cat in categories
    )

    if p_e >= 1.0:
        return 1.0 if p_bar >= 1.0 else None

    return (p_bar - p_e) / (1.0 - p_e)


def compute_interrun_agreement(runs_records):

    """
    Agreement between runs at the expression level.

    An expression is identified by (role, original_row, phrase).
    Only expressions that were recognised in ALL selected runs can
    be compared directly. Expressions found in only some of the runs
    are a segmentation difference and are reported separately.
    """

    runs = []

    for records in runs_records:

        d = {}

        for r in records:

            if r["phrase"] and r["unit"]:

                d.setdefault(
                    (
                        r["role"],
                        r["original_row"],
                        r["phrase"]
                    ),
                    r["unit"]
                )

        runs.append(d)

    if len(runs) < 2:
        return None

    all_keys = set().union(
        *[set(d) for d in runs]
    )

    shared = [
        k for k in all_keys
        if all(k in d for d in runs)
    ]

    if not all_keys:
        return None

    result = {
        "runs": len(runs),
        "expressions_total": len(all_keys),
        "expressions_in_all_runs": len(shared),
        "coverage": len(shared) / len(all_keys),
        "identical_unit_share": None,
        "changed_unit_share": None,
        "fleiss_kappa": None
    }

    if shared:

        rating_rows = [
            [d[k] for d in runs]
            for k in shared
        ]

        identical = sum(
            1 for row in rating_rows
            if len(set(row)) == 1
        )

        categories = sorted(
            {u for row in rating_rows for u in row}
        )

        result["identical_unit_share"] = (
            identical / len(shared)
        )

        result["changed_unit_share"] = (
            1 - identical / len(shared)
        )

        result["fleiss_kappa"] = fleiss_kappa(
            rating_rows,
            categories
        )

    return result


# ------------------------------------------------------------
# EVALUATION FROM THE RUN LOG (values requested by reviewers)
#
# Everything below is computed ONLY from the run log (expression
# log + run summary), so the same numbers can be reproduced later
# from the exported CSV files.
#
# Only INDEPENDENT model executions enter the evaluation: runs
# that reused cached or dictionary-classified answers, runs with
# missing answers and dictionary-only runs are excluded
# automatically (the reason is shown).
# ------------------------------------------------------------

_T_CRIT_95 = {
    1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447,
    7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179,
    13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110,
    18: 2.101, 19: 2.093, 20: 2.086, 25: 2.060, 30: 2.042
}


def t_critical_95(df_):

    if df_ <= 0:
        return float("nan")

    keys = sorted(_T_CRIT_95)

    if df_ > keys[-1]:
        return 1.96

    lower = [k for k in keys if k <= df_]

    return _T_CRIT_95[lower[-1]]


def _norm_text_cols(expr_df):

    d = expr_df.copy()

    for c in ("phrase", "unit", "role", "source", "run_id"):

        if c in d.columns:

            d[c] = d[c].fillna("").astype(str)

    return d


def classify_runs_for_evaluation(expr_df, summary_df):

    """
    Decides which runs are independent model executions.
    Returns a DataFrame with columns:
    run_id, model, prompt_sha256, included, reason
    """

    d = _norm_text_cols(expr_df)

    sha = (
        d.groupby("run_id")["prompt_sha256"]
        .first()
        .to_dict()
        if "prompt_sha256" in d.columns
        else {}
    )

    rows = []

    for _, r in summary_df.iterrows():

        rid = str(r["run_id"])

        reasons = []

        model = r.get("model")

        if (
            pd.isna(model)
            or str(model).lower() in ("dictionary", "none", "")
        ):
            reasons.append("dictionary run (no model)")

        if float(r.get("answers_cache", 0) or 0) > 0:
            reasons.append("reused cached answers")

        if float(r.get("answers_prefilter", 0) or 0) > 0:
            reasons.append("dictionary pre-filter used")

        if float(r.get("answers_missing", 0) or 0) > 0:
            reasons.append("answers missing")

        if float(r.get("answers_api", 0) or 0) <= 0:
            reasons.append("no API answers")

        rows.append(
            {
                "run_id": rid,
                "model": str(model),
                "prompt_sha256": sha.get(rid, ""),
                "included": not reasons,
                "reason": (
                    "independent model execution"
                    if not reasons
                    else "; ".join(reasons)
                )
            }
        )

    return pd.DataFrame(rows)


def _cohen_kappa(a, b):

    n = len(a)

    if n == 0:
        return None

    po = sum(1 for x, y in zip(a, b) if x == y) / n

    ca = Counter(a)

    cb = Counter(b)

    pe = sum(
        (ca[k] / n) * (cb[k] / n)
        for k in set(ca) | set(cb)
    )

    if pe >= 1.0:
        return 1.0 if po >= 1.0 else None

    return (po - pe) / (1.0 - pe)


def _item_pivot(expr_df, run_ids):

    d = _norm_text_cols(expr_df)

    d = d[
        d["run_id"].isin(run_ids)
        & (d["phrase"] != "")
        & (d["unit"] != "")
    ].copy()

    d["original_row"] = d["original_row"].astype(str)

    d["occ"] = d.groupby(
        ["run_id", "role", "original_row", "phrase"]
    ).cumcount()

    pivot = d.pivot_table(
        index=["role", "original_row", "phrase", "occ"],
        columns="run_id",
        values="unit",
        aggfunc="first"
    )

    return d, pivot


def evaluate_group(
    expr_df,
    summary_df,
    run_ids,
    reference_sigma,
    top_n=25
):

    out = {}

    run_ids = [str(r) for r in run_ids]

    sm = summary_df[
        summary_df["run_id"].astype(str).isin(run_ids)
    ].copy()

    # ----- 1. aggregate stability ---------------------------

    metrics = ["sigma_total"] + [
        c for c in sm.columns
        if c.startswith("sigma_") and c != "sigma_total"
    ] + [
        "efficiency_pct",
        "energy_loss_kcal",
        "useful_energy_kcal",
        "expressions_PF",
        "expressions_SF",
        "expressions_PR"
    ]

    metrics = [m for m in metrics if m in sm.columns]

    rows = []

    for m in metrics:

        v = pd.to_numeric(
            sm[m],
            errors="coerce"
        ).dropna()

        n = len(v)

        mean = float(v.mean()) if n else float("nan")

        sd = float(v.std(ddof=1)) if n > 1 else float("nan")

        rows.append(
            {
                "indicator": m,
                "n_runs": n,
                "mean": mean,
                "sd_sample": sd,
                "min": float(v.min()) if n else float("nan"),
                "max": float(v.max()) if n else float("nan"),
                "range": float(v.max() - v.min()) if n else float("nan"),
                "cv_pct": (
                    sd / mean * 100
                    if n > 1 and mean
                    else float("nan")
                )
            }
        )

    out["stability"] = pd.DataFrame(rows)

    sig = pd.to_numeric(
        sm["sigma_total"],
        errors="coerce"
    ).dropna()

    ratings = sig.map(rate_sigma)

    out["rating_counts"] = (
        ratings.value_counts()
        .rename_axis("rating")
        .reset_index(name="runs")
    )

    # ----- 2. comparison with the reference -----------------

    n = len(sig)

    mean = float(sig.mean())

    sd = float(sig.std(ddof=1)) if n > 1 else float("nan")

    half = (
        t_critical_95(n - 1) * sd / math.sqrt(n)
        if n > 1
        else float("nan")
    )

    diff = mean - reference_sigma

    out["reference"] = pd.DataFrame(
        [
            ("reference overall sigma (deg S)", reference_sigma),
            ("mean of runs (deg S)", mean),
            ("SD of runs", sd),
            ("95% CI of the mean, lower", mean - half),
            ("95% CI of the mean, upper", mean + half),
            ("difference mean - reference", diff),
            (
                "relative difference (% of reference)",
                diff / reference_sigma * 100
                if reference_sigma
                else float("nan")
            ),
            ("reference above all runs", bool(reference_sigma > sig.max())),
            ("reference below all runs", bool(reference_sigma < sig.min())),
            ("rating of reference", rate_sigma(reference_sigma)),
            (
                "rating of runs",
                ", ".join(sorted(set(ratings)))
            ),
        ],
        columns=["quantity", "value"]
    )

    # ----- 3. expression-level agreement --------------------

    d_items, pivot = _item_pivot(expr_df, run_ids)

    total_items = len(pivot)

    shared = pivot.dropna(axis=0, how="any")

    agreement = {
        "runs": len(run_ids),
        "expressions_in_any_run": total_items,
        "expressions_in_all_runs": len(shared),
        "coverage_pct": (
            len(shared) / total_items * 100
            if total_items
            else float("nan")
        )
    }

    cats = sorted(
        {
            u for col in shared.columns
            for u in shared[col].unique()
        }
    )

    def _kappa_rows(frame):

        return [
            list(r)
            for r in frame.itertuples(index=False, name=None)
        ]

    if len(shared) and len(run_ids) >= 2:

        rows_all = _kappa_rows(shared)

        ident = sum(1 for r in rows_all if len(set(r)) == 1)

        agreement["same_unit_in_all_runs_pct"] = (
            ident / len(rows_all) * 100
        )

        agreement["changed_unit_pct"] = (
            100 - agreement["same_unit_in_all_runs_pct"]
        )

        agreement["fleiss_kappa"] = fleiss_kappa(
            rows_all,
            cats
        )

    else:

        agreement["same_unit_in_all_runs_pct"] = float("nan")
        agreement["changed_unit_pct"] = float("nan")
        agreement["fleiss_kappa"] = None

    out["agreement"] = pd.DataFrame(
        list(agreement.items()),
        columns=["quantity", "value"]
    )

    # by role
    role_rows = []

    for role in ("PF", "SF", "PR"):

        part = shared[
            shared.index.get_level_values("role") == role
        ]

        if len(part) == 0:
            continue

        rr = _kappa_rows(part)

        role_rows.append(
            {
                "role": role,
                "expressions_in_all_runs": len(part),
                "same_unit_pct": sum(
                    1 for r in rr if len(set(r)) == 1
                ) / len(rr) * 100,
                "fleiss_kappa": fleiss_kappa(
                    rr,
                    sorted({u for r in rr for u in r})
                )
            }
        )

    out["agreement_by_role"] = pd.DataFrame(role_rows)

    # pairwise Cohen's kappa, % agreement, Jaccard of expression sets
    pair_rows = []

    for i in range(len(run_ids)):

        for j in range(i + 1, len(run_ids)):

            a, b = run_ids[i], run_ids[j]

            if a not in pivot.columns or b not in pivot.columns:
                continue

            both = pivot[[a, b]].dropna()

            present_a = set(pivot[a].dropna().index)

            present_b = set(pivot[b].dropna().index)

            union = present_a | present_b

            la = list(both[a])

            lb = list(both[b])

            pair_rows.append(
                {
                    "run_a": a,
                    "run_b": b,
                    "shared_expressions": len(both),
                    "pct_agreement": (
                        sum(1 for x, y in zip(la, lb) if x == y)
                        / len(la) * 100
                        if la
                        else float("nan")
                    ),
                    "cohen_kappa": _cohen_kappa(la, lb),
                    "jaccard_expression_sets": (
                        len(present_a & present_b) / len(union)
                        if union
                        else float("nan")
                    )
                }
            )

    pairs = pd.DataFrame(pair_rows)

    out["pairwise"] = pairs

    if len(pairs):

        out["pairwise_summary"] = pd.DataFrame(
            [
                ("mean pairwise % agreement", pairs["pct_agreement"].mean()),
                (
                    "mean pairwise Cohen kappa",
                    pd.to_numeric(
                        pairs["cohen_kappa"],
                        errors="coerce"
                    ).mean()
                ),
                (
                    "mean Jaccard of expression sets",
                    pairs["jaccard_expression_sets"].mean()
                ),
            ],
            columns=["quantity", "value"]
        )

    else:

        out["pairwise_summary"] = pd.DataFrame(
            columns=["quantity", "value"]
        )

    # ----- 4. unstable phrases and unit transitions ---------

    unstable = []

    trans = Counter()

    for key, row in shared.iterrows():

        units = list(row)

        if len(set(units)) > 1:

            c = Counter(units)

            unstable.append(
                {
                    "role": key[0],
                    "original_row": key[1],
                    "phrase": key[2],
                    "units_across_runs": "; ".join(
                        f"{u}:{n_}"
                        for u, n_ in c.most_common()
                    )
                }
            )

            for x in range(len(c)):

                for y in range(x + 1, len(c)):

                    pair = sorted(
                        [list(c)[x], list(c)[y]]
                    )

                    trans[" <-> ".join(pair)] += 1

    out["unstable_expressions"] = pd.DataFrame(unstable)

    out["unit_transitions"] = pd.DataFrame(
        [
            {"unit_pair": k, "expressions": v}
            for k, v in trans.most_common()
        ]
    )

    phrase_units = (
        d_items.groupby(["phrase", "unit"])
        .size()
        .reset_index(name="n")
    )

    ph_rows = []

    for phrase, g in phrase_units.groupby("phrase"):

        if len(g) > 1:

            g = g.sort_values("n", ascending=False)

            ph_rows.append(
                {
                    "phrase": phrase,
                    "total_occurrences_all_runs": int(g["n"].sum()),
                    "units": "; ".join(
                        f"{u}:{n_}"
                        for u, n_ in zip(g["unit"], g["n"])
                    )
                }
            )

    out["unstable_phrases"] = (
        pd.DataFrame(ph_rows)
        .sort_values(
            "total_occurrences_all_runs",
            ascending=False
        )
        .reset_index(drop=True)
        if ph_rows
        else pd.DataFrame()
    )

    # ----- 5. network critical nodes ------------------------

    use_w = False

    if "unit_weights" in sm.columns and len(sm):

        use_w = str(
            sm["unit_weights"].iloc[0]
        ).lower() == "true"

    node_tables = {}

    for rid in run_ids:

        part = d_items[d_items["run_id"] == rid]

        fake = {
            role: {"items_by_original_row": defaultdict(list)}
            for role in ROLE_LABELS
        }

        for rec in part.itertuples(index=False):

            if rec.unit not in SHORT_TO_FULL:
                continue

            fake[rec.role]["items_by_original_row"][
                rec.original_row
            ].append(
                (rec.phrase, SHORT_TO_FULL[rec.unit])
            )

        graph = build_network_data(
            fake,
            top_n,
            use_unit_weights=use_w
        )

        table = build_network_table(graph)

        if table is not None and len(table):

            node_tables[rid] = table.set_index("Node")

    net_rows = []

    if len(node_tables) == len(run_ids) and node_tables:

        node_sets = [
            set(t.index) for t in node_tables.values()
        ]

        inter = set.intersection(*node_sets)

        union = set.union(*node_sets)

        identical = 0

        for node in sorted(union):

            present = [
                t.loc[node] for t in node_tables.values()
                if node in t.index
            ]

            occ = [int(p["Occurrences"]) for p in present]

            crit = [float(p["Criticality"]) for p in present]

            same = (
                len(present) == len(node_tables)
                and len(set(occ)) == 1
                and len(set(crit)) == 1
            )

            identical += int(same)

            net_rows.append(
                {
                    "node": node,
                    "runs_present": len(present),
                    "occurrences_min": min(occ),
                    "occurrences_max": max(occ),
                    "criticality_min": min(crit),
                    "criticality_max": max(crit),
                    "identical_in_all_runs": same
                }
            )

        jac = []

        sets = list(node_sets)

        for x in range(len(sets)):

            for y in range(x + 1, len(sets)):

                jac.append(
                    len(sets[x] & sets[y])
                    / len(sets[x] | sets[y])
                )

        out["network_summary"] = pd.DataFrame(
            [
                ("nodes compared per run (top N)", top_n),
                ("nodes in all runs", len(inter)),
                ("nodes in any run", len(union)),
                (
                    "identical node membership in all runs",
                    len(inter) == len(union)
                ),
                (
                    "nodes with identical frequency and criticality "
                    "in all runs",
                    identical
                ),
                (
                    "mean pairwise Jaccard of node sets",
                    sum(jac) / len(jac) if jac else float("nan")
                ),
            ],
            columns=["quantity", "value"]
        )

    else:

        out["network_summary"] = pd.DataFrame(
            columns=["quantity", "value"]
        )

    out["network_nodes"] = pd.DataFrame(net_rows)

    return out


def build_evaluation_zip(
    results,
    runs_table,
    params
):

    import zipfile

    buffer = BytesIO()

    with zipfile.ZipFile(
        buffer,
        "w",
        zipfile.ZIP_DEFLATED
    ) as z:

        z.writestr(
            "00_run_inclusion.csv",
            runs_table.to_csv(index=False).encode("utf-8-sig")
        )

        for i, (name, frame) in enumerate(
            results.items(),
            start=1
        ):

            if isinstance(frame, pd.DataFrame) and len(frame):

                z.writestr(
                    f"{i:02d}_{name}.csv",
                    frame.to_csv(index=False).encode("utf-8-sig")
                )

        z.writestr(
            "README.json",
            json.dumps(
                {
                    "generated_utc": utc_now_iso(),
                    "app_version": APP_VERSION,
                    "parameters": params,
                    "note": (
                        "All values are computed from the run log only. "
                        "Only independent model executions are included. "
                        "Expression identity = role, original row, "
                        "phrase, occurrence number within the row. "
                        "Kappa is computed on expressions present in "
                        "all included runs; other expressions are "
                        "reported through coverage and Jaccard."
                    )
                },
                ensure_ascii=False,
                indent=2
            ).encode("utf-8")
        )

    return buffer.getvalue()


def build_analysis(
    df,
    classification_mode,
    api_key,
    model_name,
    col_pf,
    col_sf,
    col_pr,
    included_shorts,
    batch_size,
    adaptive_batching,
    hybrid_prefilter=False,
    ignore_cache=False,
    call_pause=0.0
):

    analysis = {}

    roles = [
        ("PF", col_pf),
        ("SF", col_sf),
        ("PR", col_pr)
    ]

    use_ai = classification_mode.startswith("AI")

    run_id = (
        datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        + "-"
        + uuid.uuid4().hex[:6]
    )

    started_utc = utc_now_iso()

    meta = {
        "stats": {},
        "missing": {},
        "missing_total": 0,
        "tokens_in": 0,
        "tokens_out": 0,
        "run_id": run_id,
        "started_utc": started_utc
    }

    results = {}

    sources = {}

    if use_ai:

        try:

            client = get_client(
                api_key
            )

        except Exception as e:

            st.error(
                f"Could not initialize Google AI client: {e}"
            )

            return None

        try:

            (
                results,
                missing,
                stats,
                usage,
                sources
            ) = run_ai_classification_merged(
                client,
                model_name,
                df,
                roles,
                included_shorts,
                batch_size,
                "🤖 Classifying answers (positive + stress + suggestions) ...",
                adaptive_batching,
                hybrid_prefilter,
                ignore_cache,
                call_pause
            )

        except Exception as e:

            st.error(
                f"Classification error: {e}"
            )

            return None

        meta["last_error"] = usage.get("last_error")
        meta["error_log"] = usage.get("error_log", [])

        meta["stats"] = stats
        meta["missing"] = missing
        meta["missing_total"] = sum(
            missing.values()
        )
        meta["tokens_in"] = usage["in"]
        meta["tokens_out"] = usage["out"]

    # --------------------------------------------------------
    # Run metadata (everything an independent replication needs)
    # --------------------------------------------------------

    if use_ai:

        system_instruction = build_system_instruction(
            included_shorts
        )

        prompt_sha = hashlib.sha256(
            system_instruction.encode("utf-8")
        ).hexdigest()

        is_g4 = model_name.startswith("gemini-4")

        run_params = {
            "model": model_name,
            "system_instruction": system_instruction,
            "prompt_version": PROMPT_VERSION,
            "response_format": (
                "JSON: rows[{r: '<ROLE>:<row>', "
                "i: [{p: phrase, c: unit code}]}]; "
                "codes: " + json.dumps(
                    CODE_TO_FULL,
                    ensure_ascii=False
                ) + ", N = none"
            ),
            "temperature": None if is_g4 else 0.1,
            "thinking_level": THINKING_LEVEL if is_g4 else None,
            "max_output_tokens_rule": (
                f"min({OUTPUT_TOKEN_CAP}, {OUTPUT_TOKEN_BASE} + "
                f"{OUTPUT_TOKENS_PER_ROW} * rows_in_batch)"
            ),
            "max_retries": MAX_RETRIES,
            "transient_retries": TRANSIENT_RETRIES,
            "auto_resume_passes": AUTO_RESUME_PASSES,
            "call_pause_seconds": call_pause,
            "api_errors_during_run": meta.get("error_log", []),
            "batch_size_max_rows": batch_size,
            "adaptive_batching": adaptive_batching,
            "adaptive_min_rows": ADAPTIVE_MIN_ROWS,
            "adaptive_char_budget": ADAPTIVE_CHAR_BUDGET,
            "roles_processed_together": True,
            "hybrid_prefilter": hybrid_prefilter,
            "prefilter_min_root_len": PREFILTER_MIN_ROOT_LEN,
            "ignore_cache": ignore_cache,
            "normalisation": (
                "phrases lower-cased; whitespace collapsed in the "
                "request payload; cache key = sha256(prompt_version|"
                "model|units|normalised answer text)"
            )
        }

        model_label = model_name

    else:

        system_instruction = ""

        prompt_sha = hashlib.sha256(
            json.dumps(
                CATEGORIES_MAP,
                sort_keys=True,
                ensure_ascii=False
            ).encode("utf-8")
        ).hexdigest()

        run_params = {
            "model": None,
            "dictionary_sha256": prompt_sha,
            "stopwords": len(SLO_STOPWORDS)
        }

        model_label = "dictionary"

    run_params.update(
        {
            "run_id": run_id,
            "app_version": APP_VERSION,
            "classification_mode": classification_mode,
            "included_units": list(included_shorts),
            "columns": {
                "PF": col_pf,
                "SF": col_sf,
                "PR": col_pr
            },
            "software": software_versions()
        }
    )

    log_rows = []

    for role, col in roles:

        if use_ai:

            cls = []
            per_row = []
            per_row_items = []

            non_empty_index = [
                i
                for i, _ in df[col].dropna().items()
            ]

            for idx in non_empty_index:

                items = results.get(
                    f"{role}:{idx}",
                    []
                )

                cls.extend(items)

                per_row.append(
                    [c for _, c in items]
                )

                per_row_items.append(
                    items
                )

            def source_of(idx, role=role):

                return sources.get(
                    f"{role}:{idx}",
                    "missing"
                )

        else:

            try:

                (
                    cls,
                    per_row,
                    per_row_items
                ) = run_offline_classification(
                    df,
                    col,
                    included_shorts
                )

            except Exception as e:

                st.error(
                    f"Classification error for {role}: {e}"
                )

                cls = []
                per_row = []
                per_row_items = []

            non_empty_index = [
                i
                for i, _ in df[col].dropna().items()
            ]

            def source_of(idx):

                return "dictionary"

        # ----------------------------------------------------
        # Preserve original dataframe row IDs for network
        # ----------------------------------------------------

        items_by_original_row = {}

        for index, items in zip(
            non_empty_index,
            per_row_items
        ):

            items_by_original_row[
                index
            ] = items

        log_rows.extend(
            make_log_rows(
                run_id,
                started_utc,
                model_label,
                prompt_sha,
                role,
                col,
                df,
                non_empty_index,
                per_row_items,
                source_of
            )
        )

        analysis[role] = {
            "classified": cls,
            "per_row": per_row,
            "per_row_items": per_row_items,
            "items_by_original_row":
                items_by_original_row,
            "col_name": col
        }

    meta["finished_utc"] = utc_now_iso()
    meta["run"] = run_params
    meta["log_records"] = log_rows

    analysis["_meta"] = meta

    return analysis


# ============================================================
# 15c. STORED FILE HELPERS
#
# The uploaded file is kept as raw bytes in session_state so
# that it survives "Reset session" and does not depend on the
# state of the file_uploader widget.
# ============================================================

def read_stored_dataframe(stored):

    name = stored["name"].lower()

    buffer = BytesIO(stored["bytes"])

    if name.endswith(".xlsx"):

        return pd.read_excel(
            buffer
        )

    if name.endswith(".txt"):

        return pd.read_csv(
            buffer,
            sep="\t",
            engine="python",
            on_bad_lines="skip"
        )

    return pd.read_csv(
        buffer,
        engine="python",
        on_bad_lines="skip"
    )


# ============================================================
# 16. MAIN STREAMLIT APPLICATION
# ============================================================

def main():

    # --------------------------------------------------------
    # SIDEBAR LOGO
    # --------------------------------------------------------

    with st.sidebar:

        components.html(
            SIDEBAR_LOGO_HTML,
            height=760,
            scrolling=False
        )

    # --------------------------------------------------------
    # HEADER AND CENTRAL CONTROL PANEL
    # --------------------------------------------------------

    st.markdown(
        "# 📊 Stress degree and kcal analysis PRO"
    )

    st.caption(
        "Classification with Google Gemini/Gemma models · "
        "5 scientific units "
        "(Social = social + partial social)"
    )

    with st.container(border=True):

        header_left, header_right = st.columns(
            [5, 1],
            vertical_alignment="center"
        )

        with header_left:

            st.markdown(
                "<h3 class='control-panel-title'>⚙️ Analysis control panel</h3>",
                unsafe_allow_html=True
            )

            st.markdown(
                "<p class='control-panel-subtitle'>"
                "Configure classification, analysis scope, visualization "
                "and data input in one central workspace."
                "</p>",
                unsafe_allow_html=True
            )

        with header_right:

            if st.button(
                "🔄 Reset session",
                use_container_width=True
            ):

                reset_app()

        ai_column, analysis_column, data_column = st.columns(
            [1.25, 1, 1],
            gap="large"
        )

        with ai_column:

            st.markdown(
                "<span class='section-label'>🤖 AI Classification (Google)</span>",
                unsafe_allow_html=True
            )

            classification_mode = st.radio(
                "Classification mode",
                [
                    "AI model (Gemini / Gemma)",
                    "Dictionary (offline, no API call)"
                ]
            )

            api_key = None
            model_name = None
            batch_size = 20
            adaptive_batching = True
            hybrid_prefilter = False
            ignore_cache = False
            call_pause = 0.0

            if classification_mode.startswith("AI"):

                api_key = st.text_input(
                    "Google AI API key",
                    type="password",
                    help=(
                        "Get a free key at "
                        "https://aistudio.google.com/apikey"
                    )
                )

                model_name = st.selectbox(
                    "Model",
                    AVAILABLE_MODELS,
                    index=0
                )

                if (
                    model_name
                    != AVAILABLE_MODELS[0]
                ):

                    st.caption(
                        MODEL_NOTES.get(
                            model_name,
                            ""
                        )
                    )

                adaptive_batching = st.checkbox(
                    "Adaptive batching (by text length)",
                    value=True,
                    help=(
                        "Short answers are grouped into large batches "
                        "(up to the maximum below), long answers "
                        "automatically into small batches of about 5-8 rows."
                    )
                )

                batch_size = st.slider(
                    (
                        "Max rows per call (adaptive)"
                        if adaptive_batching
                        else "Batch size (rows per call)"
                    ),
                    0,
                    50,
                    20 if adaptive_batching else 15
                )

                if batch_size == 0:

                    st.warning(
                        "Batch size 0 is not valid for "
                        "an API call; it will be treated as 1."
                    )

                    batch_size = 1

                research_mode = st.checkbox(
                    "Research mode (independent runs for the run log)",
                    value=False,
                    help=(
                        "Forces every answer to be classified by the model: "
                        "the stored cache is ignored and the dictionary "
                        "pre-filter is switched off. Use it for repeated "
                        "executions whose agreement is evaluated from the "
                        "run log. Costs full tokens in every run."
                    )
                )

                hybrid_prefilter = st.checkbox(
                    "Hybrid: dictionary pre-filter for one-word answers",
                    value=False,
                    disabled=research_mode,
                    help=(
                        "Unambiguous one-word answers (dictionary root of "
                        "4+ characters) and answers without letters are "
                        "classified offline and never sent to the model. "
                        "Saves tokens but can reduce accuracy."
                    )
                )

                ignore_cache = st.checkbox(
                    "Ignore stored cache (re-classify everything)",
                    value=False,
                    disabled=research_mode,
                    help=(
                        "By default, answers that were already classified "
                        "with the same model and units are reused for free. "
                        "Tick this only to force a completely fresh run."
                    )
                )

                if research_mode:

                    hybrid_prefilter = False

                    ignore_cache = True

                    st.caption(
                        "🔬 Research mode is on: cache ignored, "
                        "pre-filter off. Every run is an independent "
                        "model execution."
                    )

                call_pause = st.number_input(
                    "Pause between API calls (seconds)",
                    min_value=0.0,
                    max_value=60.0,
                    value=0.0,
                    step=1.0,
                    help=(
                        "Keeps the run under the requests-per-minute limit "
                        "of free API keys (e.g. 4 s ≈ 15 requests per "
                        "minute). On rate-limit errors the app also waits "
                        "and continues automatically."
                    )
                )

                with st.expander("💾 Classification cache"):

                    cache_store = get_cache_store()

                    used_keys = session_cache_keys()

                    st.caption(
                        f"Answers stored/used in this session: "
                        f"{len(used_keys)}. "
                        "Export the cache to reuse it after the server "
                        "restarts (disk is not permanent on Streamlit Cloud)."
                    )

                    export_data = json.dumps(
                        {
                            k: cache_store[k]
                            for k in used_keys
                            if k in cache_store
                        },
                        ensure_ascii=False
                    ).encode("utf-8")

                    st.download_button(
                        "⬇️ Export cache (JSON)",
                        data=export_data,
                        file_name="classification_cache_export.json",
                        mime="application/json",
                        use_container_width=True,
                        disabled=(len(used_keys) == 0)
                    )

                    cache_upload = st.file_uploader(
                        "Import cache (JSON)",
                        type=["json"],
                        key="cache_upload"
                    )

                    if cache_upload is not None:

                        import_sig = (
                            f"{cache_upload.name}_"
                            f"{cache_upload.size}"
                        )

                        if (
                            st.session_state.get(
                                "cache_import_sig"
                            ) != import_sig
                        ):

                            try:

                                imported = json.loads(
                                    cache_upload.getvalue()
                                    .decode("utf-8")
                                )

                                added = 0

                                if isinstance(imported, dict):

                                    for k, v in imported.items():

                                        if valid_cache_entry(v):

                                            cache_store[k] = v

                                            used_keys.add(k)

                                            added += 1

                                    save_cache_store(
                                        cache_store
                                    )

                                st.session_state[
                                    "cache_import_sig"
                                ] = import_sig

                                st.success(
                                    f"Imported {added} cached answers."
                                )

                            except Exception as e:

                                st.error(
                                    f"Could not import cache: {e}"
                                )

                    if st.button(
                        "🧹 Clear cache of this session",
                        use_container_width=True,
                        disabled=(len(used_keys) == 0)
                    ):

                        for k in list(used_keys):

                            cache_store.pop(
                                k,
                                None
                            )

                        used_keys.clear()

                        save_cache_store(
                            cache_store
                        )

                        st.rerun()

            st.divider()

            st.markdown(
                "<span class='section-label'>🧭 Scientific units</span>",
                unsafe_allow_html=True
            )

            included_shorts = st.multiselect(
                "Included scientific units",
                list(CATEGORY_SHORT.values()),
                default=list(
                    CATEGORY_SHORT.values()
                )
            )

            active_categories = [
                SHORT_TO_FULL[s]
                for s in included_shorts
            ]

            if not active_categories:

                active_categories = list(
                    CATEGORIES_MAP.keys()
                )

        with analysis_column:

            st.markdown(
                "<span class='section-label'>🧪 Sample and calculation</span>",
                unsafe_allow_html=True
            )

            n_input = st.number_input(
                "Number of respondents (N)",
                min_value=1,
                value=210
            )

            # No summary handling: every row is a respondent and
            # no cap on F_PR is applied (not part of the paper).
            is_summary = False

            # Method follows Petric (2025): Eq. 3 for C_E and
            # Eq. 6-11 (independent sigma per unit).
            weighting_mode = "paper"
            independent_units = True

            calc_label = st.radio(
                "Unit weighting",
                ["Without unit weights", "With unit weights and Social bonus"],
                index=0
            )

            use_unit_weights = calc_label == "With unit weights and Social bonus"

            st.divider()

            st.markdown(
                "<span class='section-label'>📈 Visualization</span>",
                unsafe_allow_html=True
            )

            chart_mode = st.radio(
                "Distribution display",
                [
                    "Bar chart",
                    "Treemap (colorful)",
                    "Both"
                ]
            )

            network_nodes = st.slider(
                "Number of network nodes",
                min_value=5,
                max_value=50,
                value=25,
                step=1,
                help=(
                    "The most critical factors/opinions "
                    "become the largest nodes."
                )
            )

        with data_column:

            st.markdown(
                "<span class='section-label'>📁 Data input</span>",
                unsafe_allow_html=True
            )

            uploaded_file = st.file_uploader(
                "Upload data",
                type=[
                    "txt",
                    "csv",
                    "xlsx"
                ],
                key="data_file"
            )

            # ------------------------------------------------
            # A newly uploaded file is copied into
            # session_state["stored_file"]. A different file
            # than the stored one drops the stored results and
            # requires a fresh click on Action.
            #
            # If the uploader is empty (e.g. after Reset), the
            # stored file is kept untouched.
            # ------------------------------------------------

            if uploaded_file is not None:

                new_signature = (
                    f"{uploaded_file.name}_"
                    f"{uploaded_file.size}"
                )

                stored_now = st.session_state.get(
                    "stored_file"
                )

                if (
                    stored_now is None
                    or stored_now["signature"] != new_signature
                ):

                    st.session_state["stored_file"] = {
                        "name": uploaded_file.name,
                        "signature": new_signature,
                        "bytes": uploaded_file.getvalue()
                    }

                    st.session_state[
                        "analysis_triggered"
                    ] = False

                    st.session_state.pop(
                        "analysis_cache",
                        None
                    )

            stored_file = st.session_state.get(
                "stored_file"
            )

            has_file = stored_file is not None

            if has_file:

                st.success(
                    f"Loaded: {stored_file['name']}"
                )

                if st.button(
                    "🗑️ Remove file",
                    use_container_width=True
                ):

                    st.session_state.pop(
                        "stored_file",
                        None
                    )

                    st.session_state.pop(
                        "analysis_cache",
                        None
                    )

                    st.session_state[
                        "analysis_triggered"
                    ] = False

                    st.rerun()

            else:

                st.session_state[
                    "analysis_triggered"
                ] = False

                st.session_state.pop(
                    "analysis_cache",
                    None
                )

            with st.container(key="action_btn_container"):

                run_clicked = st.button(
                    "▶️ Action — Run analysis",
                    use_container_width=True,
                    type="primary",
                    disabled=(not has_file)
                )

            if run_clicked:

                st.session_state[
                    "analysis_triggered"
                ] = True

                # A click on Action drops the stored analysis and
                # classifies again. Answers already in the cache
                # are reused for free; only new/changed answers
                # are sent to the model.
                st.session_state.pop(
                    "analysis_cache",
                    None
                )

            if (
                has_file
                and not st.session_state.get(
                    "analysis_triggered",
                    False
                )
            ):

                st.caption(
                    "File loaded. Click **Action** to run "
                    "the analysis."
                )

    # --------------------------------------------------------
    # FILE CHECK
    # --------------------------------------------------------

    if not has_file:

        st.info(
            "📁 Upload a file in the central control panel to start the analysis.",
            icon="ℹ️"
        )

        st.markdown(
            "### 📚 Scientific basis"
        )
        st.markdown(
            "**Petrič, K.** *Gaining knowledge through understanding distress and positive factors in social environments.* "
            "**European Review of Applied Sociology**, 2025-06-03, Journal article. "
            "DOI: [10.2478/eras-2025-0003](https://doi.org/10.2478/eras-2025-0003)"
        )

        return

    if not st.session_state.get(
        "analysis_triggered",
        False
    ):

        st.info(
            "▶️ File loaded. Click the **Action** button "
            "in the central control panel to run the analysis.",
            icon="▶️"
        )

        return

    # --------------------------------------------------------
    # AI SETTINGS CHECK
    # (only when a new classification is actually about to run)
    # --------------------------------------------------------

    needs_classification = (
        st.session_state.get("analysis_cache") is None
    )

    if needs_classification and classification_mode.startswith("AI"):

        if not api_key:

            st.warning(
                "⚠️ Enter a Google AI API key in the central control panel "
                "to use AI classification."
            )

            return

        if model_name == AVAILABLE_MODELS[0]:

            st.warning(
                "⚠️ Select a model in the central control panel."
            )

            return

    # --------------------------------------------------------
    # READ DATA (from the stored copy of the file)
    # --------------------------------------------------------

    try:

        df = read_stored_dataframe(
            stored_file
        )

    except Exception as e:

        st.error(
            f"Error reading the file: {e}"
        )

        return

    # --------------------------------------------------------
    # DATASET VALIDATION
    # --------------------------------------------------------

    if df.empty:

        st.error(
            "The uploaded dataset is empty."
        )

        return

    if len(df.columns) == 0:

        st.error(
            "The uploaded dataset contains no columns."
        )

        return

    target_cols = df.columns.tolist()

    # --------------------------------------------------------
    # COLUMN SELECTION
    # --------------------------------------------------------

    with st.container(border=True):

        st.markdown(
            "### 🧩 Column selection"
        )

        col_pf = st.selectbox(
            "Positive factors (PF)",
            target_cols,
            index=0
        )

        col_sf = st.selectbox(
            "Stress-related factors (SF)",
            target_cols,
            index=min(
                1,
                len(target_cols) - 1
            )
        )

        col_pr = st.selectbox(
            "Suggestions (PR)",
            target_cols,
            index=min(
                2,
                len(target_cols) - 1
            )
        )

    # ========================================================
    # CLASSIFICATION (manual: only after a click on Action)
    #
    # Stored results are ALWAYS reused on reruns. Changing the
    # model, columns, units, batch size, visualization settings,
    # N, weighting etc. never calls the AI model by itself.
    # ========================================================

    current_settings = (
        classification_mode,
        model_name,
        col_pf,
        col_sf,
        col_pr,
        tuple(included_shorts),
        batch_size,
        adaptive_batching,
        hybrid_prefilter
    )

    cached = st.session_state.get(
        "analysis_cache"
    )

    if cached is not None:

        analysis = cached["analysis"]

        run_settings = cached["settings"]

        if run_settings != current_settings:

            st.warning(
                "⚠️ Model, column, unit or batch settings have changed "
                "since the last run. The results below are from the "
                "previous run. Click **Action** to classify again "
                "with the new settings."
            )

        else:

            st.caption(
                "♻️ Showing stored classification results "
                "(no API calls). Click **Action** to classify again."
            )

    else:

        # "Complete missing only" always uses the cache, even if
        # "Ignore stored cache" is ticked.
        complete_missing_once = st.session_state.pop(
            "complete_missing_once",
            False
        )

        ignore_cache_effective = (
            ignore_cache
            and not complete_missing_once
        )

        analysis = build_analysis(
            df,
            classification_mode,
            api_key,
            model_name,
            col_pf,
            col_sf,
            col_pr,
            included_shorts,
            batch_size,
            adaptive_batching,
            hybrid_prefilter,
            ignore_cache_effective,
            call_pause
        )

        if analysis is None:
            return

        run_settings = current_settings

        st.session_state["analysis_cache"] = {
            "settings": current_settings,
            "analysis": analysis
        }

    # Mode and model that were actually used for the results
    run_mode = run_settings[0]
    run_model = run_settings[1]

    # --------------------------------------------------------
    # MISSING ANSWERS (API errors / limits) + token statistics
    # --------------------------------------------------------

    meta = analysis.get(
        "_meta",
        {}
    )

    missing_total = meta.get(
        "missing_total",
        0
    )

    if missing_total > 0:

        missing_detail = ", ".join(
            f"{role}: {n}"
            for role, n in meta.get(
                "missing",
                {}
            ).items()
        )

        st.warning(
            f"⚠️ {missing_total} answers were NOT classified "
            f"({missing_detail}) because of API errors or limits. "
            "The results below are incomplete. Click the button "
            "to classify only the missing answers "
            "(already classified answers are reused from the cache)."
        )

        if meta.get("last_error"):

            st.caption(
                f"Last API error: {meta['last_error']}"
            )

        if st.button(
            "🔁 Complete missing only",
            use_container_width=True
        ):

            st.session_state[
                "complete_missing_once"
            ] = True

            st.session_state.pop(
                "analysis_cache",
                None
            )

            st.rerun()

    # ========================================================
    # GLOBAL CALCULATION
    # ========================================================

    f_pf_agg, _, _ = calculate_fo_real_aggregate(
        analysis["PF"]["classified"],
        n_input
    )

    f_sf_agg, _, _ = calculate_fo_real_aggregate(
        analysis["SF"]["classified"],
        n_input
    )

    f_pr_agg, _, _ = calculate_fo_real_aggregate(
        analysis["PR"]["classified"],
        n_input
    )

    if is_summary:

        f_pr_agg = min(
            f_pr_agg,
            f_sf_agg * 1.5
        )

    sigma_total = sigma_deg(
        f_sf_agg,
        f_pr_agg,
        f_pf_agg
    )

    W_EU, eta, loss = calculate_energy(
        sigma_total
    )

    # ========================================================
    # OVERALL RESULTS
    # ========================================================

    st.markdown(
        "## 🎯 Overall Results"
    )

    m1, m2, m3, m4 = st.columns(4)

    m1.metric(
        "Stress intensity",
        f"{sigma_total:.2f} °S",
        rate_sigma(sigma_total)
    )

    m2.metric(
        "Efficiency",
        f"{eta:.1f} %"
    )

    m3.metric(
        "Energy loss",
        f"{loss:.0f} Kcal"
    )

    m4.metric(
        "Sample (N)",
        n_input
    )

    st.progress(
        min(
            sigma_total / 90.0,
            1.0
        )
    )

    st.caption(
        f"Results computed with: "
        f"{run_model or 'Offline dictionary'}"
    )

    stats = meta.get(
        "stats",
        {}
    )

    if stats or meta.get("tokens_in") or meta.get("tokens_out"):

        st.caption(
            f"Last run — answers from API: {stats.get('api', 0)} · "
            f"from cache: {stats.get('cache', 0)} · "
            f"from dictionary pre-filter: {stats.get('prefilter', 0)} · "
            f"tokens in/out: {meta.get('tokens_in', 0)} / "
            f"{meta.get('tokens_out', 0)}"
        )

    # ========================================================
    # BREAKDOWN BY UNIT
    # ========================================================

    st.divider()

    f_pf_cat = compute_category_factors(
        analysis["PF"]["classified"],
        n_input,
        active_categories,
        weighting_mode
    )

    f_sf_cat = compute_category_factors(
        analysis["SF"]["classified"],
        n_input,
        active_categories,
        weighting_mode
    )

    f_pr_cat = compute_category_factors(
        analysis["PR"]["classified"],
        n_input,
        active_categories,
        weighting_mode
    )

    sig_total_arg = min(
        sigma_argument(
            f_sf_agg,
            f_pr_agg,
            f_pf_agg
        ),
        1.0
    )

    cat_sigmas, _ = compute_category_sigmas(
        f_sf_cat,
        f_pf_cat,
        f_pr_cat,
        sig_total_arg,
        is_summary,
        active_categories,
        use_unit_weights,
        independent_units
    )

    rows = []

    for cat, data in cat_sigmas.items():

        rows.append(
            {
                "Unit": CATEGORY_SHORT[cat],
                "σ (°S)": round(
                    data["sigma"],
                    2
                ),
                "Share (%)": round(
                    data["weight_share"] * 100,
                    1
                )
            }
        )

    # Diagnostics: counts and complexity per role x unit
    diag_rows = []

    for role_name, fac in (
        ("PF", f_pf_cat),
        ("SF", f_sf_cat),
        ("PR", f_pr_cat)
    ):

        for cat, d_ in fac.items():

            diag_rows.append(
                {
                    "Role": role_name,
                    "Unit": CATEGORY_SHORT[cat],
                    "f (all)": d_["fE"],
                    "fr (distinct)": d_["frE"],
                    "C_E used": round(d_["CE"], 3),
                    "rho": round(d_["rho"], 3),
                    "F": round(d_["F"], 4)
                }
            )

    diag_df = pd.DataFrame(diag_rows)

    res_df = (
        pd.DataFrame(rows)
        .sort_values(
            by="σ (°S)",
            ascending=False
        )
    )

    # ========================================================
    # DISTRIBUTION BY SCIENTIFIC UNIT
    # ========================================================

    st.markdown(
        "### Distribution by Scientific Unit"
    )

    with st.expander("Diagnostics: counts, diversity (C_E) and F per role and unit"):
        st.dataframe(diag_df, use_container_width=True)

    col_left, col_right = st.columns(
        [1, 1]
    )

    unit_fig = px.bar(
        res_df,
        x="Unit",
        y="σ (°S)",
        color="σ (°S)",
        color_continuous_scale="Reds",
        height=300,
        title=(
            "Stress intensity by scientific unit"
        )
    )

    with col_left:

        st.dataframe(
            res_df,
            use_container_width=True,
            hide_index=True
        )

    with col_right:

        if chart_mode in (
            "Bar chart",
            "Both"
        ):

            st.plotly_chart(
                unit_fig,
                use_container_width=True
            )

        if chart_mode in (
            "Treemap (colorful)",
            "Both"
        ):

            unit_treemap_fig = px.treemap(
                res_df,
                path=["Unit"],
                values="σ (°S)",
                color="σ (°S)",
                color_continuous_scale="RdYlGn_r",
                height=350,
                title=(
                    "Stress profile by scientific unit"
                )
            )

            st.plotly_chart(
                unit_treemap_fig,
                use_container_width=True
            )

    # ========================================================
    # TREEMAP PF / SF / PR
    # ========================================================

    st.markdown(
        "### 🗺️ Treemap: All Phrases by Role and Unit"
    )

    tree_rows = []

    role_labels = {
        "PF": "Positive",
        "SF": "Stress-related",
        "PR": "Suggestions"
    }

    for role, label in role_labels.items():

        freq = Counter(
            c
            for _, c
            in analysis[role]["classified"]
        )

        for cat, count in freq.items():

            tree_rows.append(
                {
                    "Role": label,
                    "Unit": CATEGORY_SHORT[cat],
                    "Frequency": count
                }
            )

    role_tree_fig = None

    if tree_rows:

        tree_df = pd.DataFrame(
            tree_rows
        )

        role_tree_fig = px.treemap(
            tree_df,
            path=[
                "Role",
                "Unit"
            ],
            values="Frequency",
            color="Frequency",
            color_continuous_scale="Turbo",
            height=450,
            title=(
                "All classified phrases by role and unit"
            )
        )

        st.plotly_chart(
            role_tree_fig,
            use_container_width=True
        )

    else:

        st.caption(
            "There are no classified expressions "
            "to display in the treemap."
        )

    # ========================================================
    # FACTOR / OPINION NETWORK
    # ========================================================

    st.divider()

    st.markdown(
        "## 🕸️ Factor and Opinion Network"
    )

    st.markdown(
        """
        <div class="network-help">
        <b>Interactive network:</b>
        drag individual nodes with the mouse to reposition them.
        Use the mouse wheel to zoom, drag the background to move the
        entire network, and use the navigation controls for additional
        positioning. Larger nodes represent higher criticality.
        </div>
        """,
        unsafe_allow_html=True
    )

    graph = build_network_data(
        analysis,
        network_nodes,
        use_unit_weights=use_unit_weights
    )

    network_fig = build_plotly_network(
        graph
    )

    interactive_network_html = build_pyvis_network(
        graph
    )

    net_df = build_network_table(
        graph
    )

    if interactive_network_html is not None:

        components.html(
            interactive_network_html,
            height=750,
            scrolling=False
        )

        st.caption(
            f"{calc_label}. Node size = criticality. "
            "Strong links are thick solid lines, "
            "moderate links are thinner solid lines, "
            "and weak links are dashed. "
            "Links represent co-occurrence in the same "
            "respondent answer. "
            "Nodes can be freely moved with the mouse."
        )

        with st.expander(
            "Critical Nodes / Opinions"
        ):

            if net_df is not None:

                st.dataframe(
                    net_df,
                    use_container_width=True,
                    hide_index=True
                )

    else:

        st.info(
            "No classified factors/opinions are available "
            "for the network."
        )

    # ========================================================
    # QUALITATIVE REVIEW
    # ========================================================

    with st.expander(
        "🔍 Classification Details for Words/Phrases"
    ):

        t1, t2, t3 = st.tabs(
            [
                "🟢 Positive",
                "🔴 Stress-related",
                "🔵 Suggestions"
            ]
        )

        for tab, role in zip(
            [t1, t2, t3],
            ["PF", "SF", "PR"]
        ):

            with tab:

                freq = Counter(
                    category
                    for _, category
                    in analysis[role]["classified"]
                )

                if freq:

                    st.table(
                        pd.DataFrame(
                            [
                                {
                                    "Unit":
                                        CATEGORY_SHORT.get(
                                            category,
                                            category
                                        ),
                                    "Frequency":
                                        count
                                }
                                for category, count
                                in freq.items()
                            ]
                        )
                    )

                else:

                    st.caption(
                        "No classified expressions."
                    )

                st.markdown(
                    "**Examples of classified phrases:**"
                )

                sample = (
                    analysis[role]["classified"][:40]
                )

                if sample:

                    sample_df = pd.DataFrame(
                        [
                            {
                                "Phrase": phrase,
                                "Unit":
                                    CATEGORY_SHORT[
                                        category
                                    ]
                            }
                            for phrase, category
                            in sample
                        ]
                    )

                    st.dataframe(
                        sample_df,
                        use_container_width=True,
                        hide_index=True
                    )

                else:

                    st.caption(
                        "No examples available."
                    )

    # ========================================================
    # RUN LOG (reproducibility record)
    #
    # Every Action click is one run. The log keeps, per
    # expression, the role, original row, phrase, unit and the
    # source of the decision, plus full run metadata. It allows
    # an independent calculation of inter-run agreement.
    # ========================================================

    st.divider()

    st.markdown(
        "## 📜 Run log (reproducibility record)"
    )

    run_id = meta.get("run_id")

    run_logs = st.session_state.setdefault(
        "run_logs",
        {}
    )

    # Filled when the reviewer evaluation is computed; used by the
    # HTML report.
    report_eval = None

    removed_ids = st.session_state.setdefault(
        "removed_run_ids",
        set()
    )

    if run_id and run_id not in removed_ids:

        summary = {
            "run_id": run_id,
            "started_utc": meta.get("started_utc"),
            "finished_utc": meta.get("finished_utc"),
            "mode": run_mode,
            "model": run_model or "dictionary",
            "N": n_input,
            "unit_weights": use_unit_weights,
            "sigma_total": round(sigma_total, 4),
            "efficiency_pct": round(eta, 3),
            "energy_loss_kcal": round(loss, 2),
            "useful_energy_kcal": round(W_EU, 2),
        }

        for cat_name, d_ in cat_sigmas.items():

            summary[
                f"sigma_{CATEGORY_SHORT[cat_name]}"
            ] = round(d_["sigma"], 4)

        for role_name in ("PF", "SF", "PR"):

            summary[
                f"expressions_{role_name}"
            ] = len(
                analysis[role_name]["classified"]
            )

        summary["answers_api"] = stats.get("api", 0)
        summary["answers_cache"] = stats.get("cache", 0)
        summary["answers_prefilter"] = stats.get("prefilter", 0)
        summary["answers_missing"] = missing_total
        summary["tokens_in"] = meta.get("tokens_in", 0)
        summary["tokens_out"] = meta.get("tokens_out", 0)

        run_meta_full = dict(meta.get("run", {}))
        run_meta_full["started_utc"] = meta.get("started_utc")
        run_meta_full["finished_utc"] = meta.get("finished_utc")
        run_meta_full["N"] = n_input
        run_meta_full["unit_weights"] = use_unit_weights
        run_meta_full["weighting_mode"] = weighting_mode
        run_meta_full["independent_units"] = independent_units

        is_new_run = run_id not in run_logs

        run_logs[run_id] = {
            "meta": run_meta_full,
            "summary": summary,
            "records": meta.get("log_records", [])
        }

        if is_new_run:

            append_run_log_file(
                run_id,
                run_meta_full,
                summary,
                meta.get("log_records", [])
            )

    st.caption(
        f"Runs recorded in this session: {len(run_logs)}. "
        "Each Action click creates a new run. The log survives "
        "'Reset session'. Download it after every important run "
        "(server disk is not permanent). "
        f"Append-only archive on disk: {RUN_LOG_PATH}."
    )

    if run_logs:

        include_text = st.checkbox(
            "Include original answer text in the expression log",
            value=False,
            help=(
                "Off by default: the survey material is confidential. "
                "Turn on only if the log stays inside the research team."
            )
        )

        ordered_ids = sorted(run_logs)

        summary_df = pd.DataFrame(
            [run_logs[r]["summary"] for r in ordered_ids]
        )

        expr_df = pd.DataFrame(
            [
                rec
                for r in ordered_ids
                for rec in run_logs[r]["records"]
            ],
            columns=LOG_COLUMNS
        )

        if not include_text:

            expr_df = expr_df.drop(
                columns=["answer_text"]
            )

        st.dataframe(
            summary_df,
            use_container_width=True,
            hide_index=True
        )

        cached_runs = [
            r for r in ordered_ids
            if run_logs[r]["summary"].get("answers_cache", 0)
            + run_logs[r]["summary"].get("answers_prefilter", 0)
            > 0
        ]

        if cached_runs:

            st.warning(
                "⚠️ Some runs reuse cached or dictionary-classified "
                "answers (column 'source' in the expression log). "
                "Such runs are NOT independent executions of the model "
                "and are excluded from the reviewer evaluation "
                "automatically. For repeated-execution experiments "
                "switch on **Research mode** (or tick 'Ignore stored "
                "cache' and keep the pre-filter off) before clicking "
                "Action. "
                f"Affected runs: {', '.join(cached_runs)}"
            )

            if st.button(
                "🗑️ Remove these runs from the log",
                use_container_width=True
            ):

                for r in cached_runs:

                    run_logs.pop(r, None)

                    removed_ids.add(r)

                st.rerun()

        d1, d2, d3 = st.columns(3)

        d1.download_button(
            "⬇️ Expression log (CSV)",
            data=expr_df.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="run_log_expressions.csv",
            mime="text/csv",
            use_container_width=True
        )

        d2.download_button(
            "⬇️ Run summary (CSV)",
            data=summary_df.to_csv(
                index=False
            ).encode("utf-8-sig"),
            file_name="run_log_summary.csv",
            mime="text/csv",
            use_container_width=True
        )

        d3.download_button(
            "⬇️ Run metadata (JSON)",
            data=json.dumps(
                {
                    r: run_logs[r]["meta"]
                    for r in ordered_ids
                },
                ensure_ascii=False,
                indent=2
            ).encode("utf-8"),
            file_name="run_log_metadata.json",
            mime="application/json",
            use_container_width=True
        )

        st.caption(
            "Metadata contains the complete classification prompt, "
            "model identifier, parameters, batching rules, "
            "normalisation, column names and software versions. "
            "Expression log columns: run, time, model, prompt hash, "
            "role, column, original row (0-based dataframe index), "
            "expression number, phrase, unit, source "
            "(api / cache / prefilter / dictionary / missing). "
            "Expressions the model labelled 'None' are not logged."
        )

        with st.expander(
            "📊 Evaluation for reviewers (computed from the run log)"
        ):

            ev_source = st.radio(
                "Data source",
                [
                    "Current session log",
                    "Uploaded log files (CSV)"
                ],
                horizontal=True
            )

            ev_expr = None
            ev_sum = None

            if ev_source == "Current session log":

                ev_expr = expr_df.copy()
                ev_sum = summary_df.copy()

            else:

                up_expr = st.file_uploader(
                    "Expression log (CSV)",
                    type=["csv"],
                    key="ev_expr_upload"
                )

                up_sum = st.file_uploader(
                    "Run summary (CSV)",
                    type=["csv"],
                    key="ev_sum_upload"
                )

                if up_expr is not None and up_sum is not None:

                    try:

                        ev_expr = pd.read_csv(
                            BytesIO(up_expr.getvalue())
                        )

                        ev_sum = pd.read_csv(
                            BytesIO(up_sum.getvalue())
                        )

                        need_e = {
                            "run_id", "role", "original_row",
                            "phrase", "unit", "prompt_sha256"
                        }

                        need_s = {
                            "run_id", "model", "sigma_total",
                            "answers_api", "answers_cache",
                            "answers_prefilter", "answers_missing"
                        }

                        if (
                            not need_e.issubset(ev_expr.columns)
                            or not need_s.issubset(ev_sum.columns)
                        ):

                            st.error(
                                "The files do not look like the exported "
                                "expression log and run summary."
                            )

                            ev_expr = None
                            ev_sum = None

                    except Exception as e:

                        st.error(f"Could not read the files: {e}")

                        ev_expr = None
                        ev_sum = None

                else:

                    st.caption(
                        "Upload both files exported from this app."
                    )

            if ev_expr is not None and ev_sum is not None:

                ev_c1, ev_c2 = st.columns(2)

                ref_sigma = ev_c1.number_input(
                    "Reference (manual) overall σ, °S",
                    value=29.48,
                    step=0.01,
                    format="%.3f"
                )

                ev_top_n = ev_c2.slider(
                    "Critical network nodes compared (top N)",
                    5,
                    50,
                    25
                )

                runs_tab = classify_runs_for_evaluation(
                    ev_expr,
                    ev_sum
                )

                st.markdown(
                    "**Run inclusion** (only independent model "
                    "executions are evaluated)"
                )

                st.dataframe(
                    runs_tab,
                    use_container_width=True,
                    hide_index=True
                )

                ok = runs_tab[runs_tab["included"]].copy()

                if ok.empty:

                    st.info(
                        "No independent model executions in the log yet."
                    )

                else:

                    ok["config"] = (
                        ok["model"] + " | " + ok["prompt_sha256"].str[:10]
                    )

                    configs = sorted(ok["config"].unique())

                    chosen_cfg = st.selectbox(
                        "Configuration (model | prompt hash)",
                        configs
                    )

                    chosen_runs = list(
                        ok[ok["config"] == chosen_cfg]["run_id"]
                    )

                    if len(configs) > 1:

                        st.caption(
                            "Runs with a different model or prompt are "
                            "never mixed in one evaluation."
                        )

                    if len(chosen_runs) < 2:

                        st.info(
                            "At least two independent runs with the same "
                            "model and prompt are needed."
                        )

                    else:

                        if "N" in ev_sum.columns and ev_sum[
                            ev_sum["run_id"].astype(str).isin(
                                [str(r) for r in chosen_runs]
                            )
                        ]["N"].nunique() > 1:

                            st.warning(
                                "Runs were registered with different "
                                "N values; σ values are not comparable."
                            )

                        res = evaluate_group(
                            ev_expr,
                            ev_sum,
                            chosen_runs,
                            ref_sigma,
                            ev_top_n
                        )

                        def _show(title, key, fmt=True):

                            frame = res.get(key)

                            if frame is None or len(frame) == 0:
                                return

                            st.markdown(f"**{title}**")

                            st.dataframe(
                                frame,
                                use_container_width=True,
                                hide_index=True
                            )

                        report_eval = {
                            "res": res,
                            "runs_tab": runs_tab,
                            "config": chosen_cfg,
                            "runs": chosen_runs,
                            "ref": ref_sigma,
                            "top_n": ev_top_n,
                            "source": ev_source
                        }

                        st.success(
                            f"Evaluated {len(chosen_runs)} independent runs."
                        )

                        _show(
                            "1. Aggregate stability across runs",
                            "stability"
                        )
                        _show(
                            "Rating category of the overall σ",
                            "rating_counts"
                        )
                        _show(
                            "2. Comparison with the reference",
                            "reference"
                        )
                        _show(
                            "3. Expression-level agreement (all runs)",
                            "agreement"
                        )
                        _show(
                            "Agreement by role",
                            "agreement_by_role"
                        )
                        _show(
                            "Pairwise agreement summary",
                            "pairwise_summary"
                        )
                        _show(
                            "Pairwise agreement (run pairs)",
                            "pairwise"
                        )
                        _show(
                            "4. Unit transitions between runs",
                            "unit_transitions"
                        )
                        _show(
                            "Phrases with more than one unit "
                            "(across all runs)",
                            "unstable_phrases"
                        )
                        _show(
                            "Unstable expressions (same expression, "
                            "different unit)",
                            "unstable_expressions"
                        )
                        _show(
                            "5. Critical network nodes: stability",
                            "network_summary"
                        )
                        _show(
                            "Network nodes across runs",
                            "network_nodes"
                        )

                        st.download_button(
                            "⬇️ Evaluation tables (ZIP of CSV files)",
                            data=build_evaluation_zip(
                                res,
                                runs_tab,
                                {
                                    "configuration": chosen_cfg,
                                    "runs": chosen_runs,
                                    "reference_sigma": ref_sigma,
                                    "network_top_n": ev_top_n
                                }
                            ),
                            file_name="run_log_evaluation.zip",
                            mime="application/zip",
                            use_container_width=True
                        )

        if st.button(
            "🧹 Remove previous runs from the log (keep current)",
            use_container_width=True
        ):

            for r in list(run_logs):

                if r != run_id:
                    run_logs.pop(r)

            st.rerun()

    # ========================================================
    # HTML REPORT EXPORT
    # ========================================================

    st.divider()

    st.markdown(
        "## 💾 Save report"
    )

    st.caption(
        "The HTML report contains all calculations, tables, "
        "text and interactive Plotly visualizations. "
        "Slovenian and English characters "
        "(č, š, ž, Č, Š, Ž) are fully supported."
    )

    report_title = (
        f"Stress degree and kcal analysis PRO — Report ({calc_label})"
    )

    # --------------------------------------------------------
    # RUN LOG SECTIONS FOR THE REPORT
    # --------------------------------------------------------

    def _frame_html(frame):

        return frame.to_html(
            index=False,
            border=0,
            classes="report-table",
            justify="left",
            na_rep="",
            float_format=lambda x: f"{x:.4g}"
        )

    run_log_sections = []

    if run_id and run_id in run_logs:

        cur = run_logs[run_id]

        cur_meta = cur["meta"]

        cur_sum = cur["summary"]

        run_log_sections.append(
            (
                "Run log (reproducibility record)",
                (
                    "<p>Each click on Action creates one run with a unique "
                    "identifier. For every classified expression the run "
                    "log records the run, time, model, prompt hash, role, "
                    "column, original row (0-based dataframe index), "
                    "expression number, phrase, unit and the source of the "
                    "decision (api / cache / prefilter / dictionary / "
                    "missing). The metadata contain the complete "
                    "classification prompt, model identifier, parameters, "
                    "batching rules, normalisation, column names and "
                    "software versions. Expressions that the model labelled "
                    "'None' are not logged. The expression log, run summary "
                    "and run metadata are available as CSV/JSON exports "
                    "from the application.</p>"
                    f"<p><b>Run in this report:</b> "
                    f"{html.escape(str(run_id))}<br>"
                    f"<b>Started (UTC):</b> "
                    f"{html.escape(str(cur_meta.get('started_utc')))}<br>"
                    f"<b>Finished (UTC):</b> "
                    f"{html.escape(str(cur_meta.get('finished_utc')))}<br>"
                    f"<b>Application version:</b> "
                    f"{html.escape(str(cur_meta.get('app_version')))}<br>"
                    f"<b>Answers from API / cache / pre-filter / missing:</b> "
                    f"{cur_sum.get('answers_api', 0)} / "
                    f"{cur_sum.get('answers_cache', 0)} / "
                    f"{cur_sum.get('answers_prefilter', 0)} / "
                    f"{cur_sum.get('answers_missing', 0)}<br>"
                    f"<b>Independent model execution:</b> "
                    + (
                        "yes"
                        if (
                            cur_sum.get('answers_cache', 0) == 0
                            and cur_sum.get('answers_prefilter', 0) == 0
                            and cur_sum.get('answers_missing', 0) == 0
                            and cur_sum.get('answers_api', 0) > 0
                        )
                        else "no (cached, pre-filtered, dictionary or "
                        "incomplete answers)"
                    )
                    + "</p>"
                )
            )
        )

        param_rows = []

        for k, v in cur_meta.items():

            if k in ("system_instruction", "software"):
                continue

            param_rows.append(
                {
                    "parameter": k,
                    "value": (
                        json.dumps(v, ensure_ascii=False)
                        if isinstance(v, (dict, list))
                        else str(v)
                    )
                }
            )

        run_log_sections.append(
            (
                "Run parameters",
                _frame_html(pd.DataFrame(param_rows))
            )
        )

        software = cur_meta.get("software", {})

        if software:

            run_log_sections.append(
                (
                    "Software versions",
                    _frame_html(
                        pd.DataFrame(
                            [
                                {"component": k, "version": str(v)}
                                for k, v in software.items()
                            ]
                        )
                    )
                )
            )

        if cur_meta.get("system_instruction"):

            run_log_sections.append(
                (
                    "Classification prompt (complete)",
                    "<pre style='white-space:pre-wrap;background:#f8fafc;"
                    "border:1px solid #dbe3ec;border-radius:8px;"
                    "padding:12px 14px;font-size:13px;'>"
                    + html.escape(
                        cur_meta["system_instruction"]
                    )
                    + "</pre>"
                )
            )

        run_log_sections.append(
            (
                "Runs recorded in this session",
                _frame_html(
                    pd.DataFrame(
                        [
                            run_logs[r]["summary"]
                            for r in sorted(run_logs)
                        ]
                    )
                )
            )
        )

    if report_eval is not None:

        ev = report_eval["res"]

        run_log_sections.append(
            (
                "Evaluation of repeated executions (from the run log)",
                (
                    "<p>Computed only from the run log. Only independent "
                    "model executions of one configuration are included "
                    "(runs that reused cached or dictionary-classified "
                    "answers are excluded automatically). "
                    f"<b>Configuration:</b> "
                    f"{html.escape(str(report_eval['config']))}<br>"
                    f"<b>Runs evaluated:</b> {len(report_eval['runs'])}<br>"
                    f"<b>Reference overall σ:</b> "
                    f"{report_eval['ref']:.3f} °S<br>"
                    f"<b>Data source:</b> "
                    f"{html.escape(str(report_eval['source']))}</p>"
                    "<p>Expression identity = role, original row, phrase "
                    "and occurrence number within the row. Kappa is "
                    "computed on expressions present in all included runs; "
                    "expressions found in only some runs are reflected in "
                    "the coverage and Jaccard figures.</p>"
                )
            )
        )

        for title, key in (
            ("Run inclusion", None),
            ("Aggregate stability across runs", "stability"),
            ("Rating category of the overall σ", "rating_counts"),
            ("Comparison with the reference", "reference"),
            ("Expression-level agreement (all runs)", "agreement"),
            ("Agreement by role", "agreement_by_role"),
            ("Pairwise agreement summary", "pairwise_summary"),
            ("Pairwise agreement (run pairs)", "pairwise"),
            ("Unit transitions between runs", "unit_transitions"),
            (
                "Phrases with more than one unit (across all runs)",
                "unstable_phrases"
            ),
            ("Critical network nodes: stability", "network_summary"),
            ("Network nodes across runs", "network_nodes"),
        ):

            frame = (
                report_eval["runs_tab"]
                if key is None
                else ev.get(key)
            )

            if frame is None or len(frame) == 0:
                continue

            if key == "unstable_phrases":
                frame = frame.head(40)

            run_log_sections.append(
                (
                    title,
                    _frame_html(frame)
                )
            )

    html_report = build_report_html(
        report_title,
        run_model,
        run_mode,
        sigma_total,
        W_EU,
        eta,
        loss,
        n_input,
        res_df,
        unit_fig,
        role_tree_fig,
        network_fig,
        net_df,
        run_log_sections=run_log_sections,
        text_sections=[
            (
                "Method",
                (
                    "PF = positive factors; "
                    "SF = stress-related factors; "
                    "PR = suggestions/opinions. "
                    "The network is based on co-occurrence "
                    "of classified expressions within the "
                    "same respondent answer."
                )
            ),
            (
                "Network interpretation",
                (
                    "Node size represents criticality. "
                    "Stress-related expressions receive "
                    "the highest role weight, followed by "
                    "suggestions/opinions and positive factors. "
                    f"Network unit weights: {'on' if use_unit_weights else 'off'}. "
                    "The interactive application network allows "
                    "nodes to be freely repositioned with the mouse."
                )
            )
        ]
    )

    # --------------------------------------------------------
    # HTML DOWNLOAD
    # --------------------------------------------------------

    st.download_button(
        "⬇️ Save Complete Report as HTML",
        data=html_report.encode(
            "utf-8"
        ),
        file_name=(
            "petric_stress_analysis_report.html"
        ),
        mime="text/html; charset=utf-8",
        use_container_width=True
    )


# ============================================================
# 17. APPLICATION ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()
