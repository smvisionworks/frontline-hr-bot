"""Intent + language classifier used by the bot, plus the two safety layers
from stage 3:

1. Family rule: the models learned "sick" -> sick_report, even when the sick
   person is the worker's child. That is family responsibility leave under
   the BCEA, so a sick_report that mentions a family member is re-routed to
   leave_request. Confidence can't catch this (the model is confidently
   wrong), so it needs a rule the model can't override.
2. Escalation: harassment, injuries on duty and resignations always go to a
   human, whatever the model says. A wrong auto-reply there does real harm.

Everything else is answered automatically only if the model's confidence is
at least THRESHOLD (chosen in results/stage3.md); below that, HR takes over.
"""
import csv
import re
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parent.parent
TRAIN_FILE = ROOT / "data" / "messages.csv"

# Chosen from the cross-validated table in results/stage3.md: at 0.45 about
# 1 in 20 automatic answers is wrong (vs 1 in 10 at 0.35), at the cost of
# sending ~30% of messages to HR. Re-pick this once real messages exist.
THRESHOLD = 0.45

FAMILY = re.compile(
    r"\b(child|children|kid|kids|son|daughter|baby|wife|husband|mother|mom|mum|"
    r"father|dad|granny|gran|grandmother|grandfather|brother|sister|uncle|aunt|"
    r"family|funeral|ingane|izingane|umntwana|indodana|indodakazi|umkami|"
    r"umkoskama|umyeni|umama|ubaba|ugogo|umkhulu|umfowethu|udadewethu|"
    r"umalume|umngcwabo|emngcwabeni|kushone)\b")

ESCALATE = {
    "harassment or abuse": re.compile(
        r"harass|abus|bully|shout|threat|hlukunyez|hlukumez"),
    "injury on duty": re.compile(
        r"injur|hurt .*at work|on duty|accident|ngilimele|ngilimale|fainted"),
    "resignation": re.compile(r"resign|\bquit\b|ukuyeka umsebenzi"),
    "safety problem": re.compile(r"safety|unsafe|danger"),
}


def build_pipeline():
    return make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True),
        LogisticRegression(C=10, max_iter=2000, random_state=0))


def apply_rules(text, intent, confidence):
    """Return (intent, handover, reason) after the stage 3 rules."""
    text = text.lower()
    for reason, pattern in ESCALATE.items():
        if pattern.search(text):
            return intent, True, reason
    if intent == "sick_report" and FAMILY.search(text):
        return "leave_request", False, "family responsibility"
    if confidence < THRESHOLD:
        return intent, True, "low confidence"
    return intent, False, None


class Classifier:
    def __init__(self, train_file=TRAIN_FILE):
        with open(train_file, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        texts = [r["text"].lower() for r in rows]
        self.intent_model = build_pipeline().fit(texts, [r["intent"] for r in rows])
        self.lang_model = build_pipeline().fit(texts, [r["language"] for r in rows])

    def classify(self, text):
        clean = text.lower().strip()
        probs = self.intent_model.predict_proba([clean])[0]
        best = probs.argmax()
        model_intent = self.intent_model.classes_[best]
        confidence = float(probs[best])
        intent, handover, reason = apply_rules(clean, model_intent, confidence)
        return {
            "intent": intent,
            "model_intent": model_intent,
            "confidence": round(confidence, 2),
            "language": self.lang_model.predict([clean])[0],
            "handover": handover,
            "reason": reason,
        }
