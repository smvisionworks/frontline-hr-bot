"""Stage 2b: fine-tune AfroXLMR-base (a multilingual transformer that saw
isiZulu in pre-training) on the intent data, and evaluate it exactly like
the baseline so the numbers are comparable.

Why this model: TF-IDF only knows words/pieces that appear in OUR 300
messages. AfroXLMR has read a lot of isiZulu and English already, so it may
know that "iholo" and "salary" mean similar things even if our data never
pairs them. The question is whether that helps on 300 examples, or whether
a 270M-parameter model just memorises them.

Usage:  .venv\\Scripts\\python scripts/finetune.py [epochs]
Writes: results/finetune.md and models/afroxlmr/
"""
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch.optim import AdamW
from transformers import (AutoModelForSequenceClassification, AutoTokenizer,
                          get_linear_schedule_with_warmup)

sys.path.insert(0, str(Path(__file__).parent))
from baseline import LANGS, load, report  # noqa: E402

MODEL = "Davlan/afro-xlmr-base"
EPOCHS = int(sys.argv[1]) if len(sys.argv) > 1 else 8
BATCH = 16
LR = 3e-5
MAX_LEN = 48
SEED = 0


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def predict(model, tok, texts):
    model.eval()
    probs = []
    with torch.no_grad():
        for i in range(0, len(texts), 32):
            enc = tok(texts[i:i + 32], padding=True, truncation=True,
                      max_length=MAX_LEN, return_tensors="pt")
            probs.append(torch.softmax(model(**enc).logits, dim=-1))
    return torch.cat(probs).numpy()


def main():
    set_seed(SEED)
    X_train, y_train, _ = load("data/messages.csv")
    X_test, y_test, test_rows = load("data/test.csv")
    labels = sorted(set(y_train))
    label_id = {l: i for i, l in enumerate(labels)}

    print(f"loading {MODEL} (first run downloads ~1.1 GB)...", flush=True)
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModelForSequenceClassification.from_pretrained(
        MODEL, num_labels=len(labels),
        id2label=dict(enumerate(labels)), label2id=label_id)

    y = torch.tensor([label_id[l] for l in y_train])
    steps = EPOCHS * ((len(X_train) + BATCH - 1) // BATCH)
    opt = AdamW(model.parameters(), lr=LR, weight_decay=0.01)
    sched = get_linear_schedule_with_warmup(opt, int(0.1 * steps), steps)

    start = time.time()
    for epoch in range(1, EPOCHS + 1):
        model.train()
        order = torch.randperm(len(X_train)).tolist()
        total = 0.0
        for i in range(0, len(order), BATCH):
            idx = order[i:i + BATCH]
            enc = tok([X_train[j] for j in idx], padding=True, truncation=True,
                      max_length=MAX_LEN, return_tensors="pt")
            loss = model(**enc, labels=y[idx]).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad()
            total += loss.item() * len(idx)
        acc = (predict(model, tok, X_test).argmax(1)
               == np.array([label_id[l] for l in y_test])).mean()
        print(f"epoch {epoch}/{EPOCHS}  train loss {total / len(X_train):.3f}  "
              f"test acc {acc:.0%}  ({time.time() - start:.0f}s)", flush=True)

    probs = predict(model, tok, X_test)
    pred = [labels[i] for i in probs.argmax(1)]
    conf = probs.max(1)
    by_lang = {l: [0, 0] for l in LANGS}
    for r, p in zip(test_rows, pred):
        by_lang[r["language"]][0] += p == r["intent"]
        by_lang[r["language"]][1] += 1
    errors = [(r["text"], r["language"], r["intent"], p, c)
              for r, p, c in zip(test_rows, pred, conf) if p != r["intent"]]
    right = [c for p, t, c in zip(pred, y_test, conf) if p == t]
    from sklearn.metrics import accuracy_score, f1_score
    result = {
        "name": "afroxlmr-base fine-tuned", "cv": None,
        "acc": accuracy_score(y_test, pred), "f1": f1_score(y_test, pred, average="macro"),
        "by_lang": by_lang, "errors": errors,
        "mean_conf_right": float(np.mean(right)),
        "mean_conf_wrong": float(np.mean([e[4] for e in errors])) if errors else float("nan"),
    }

    Path("models").mkdir(exist_ok=True)
    model.save_pretrained(f"models/afroxlmr_e{EPOCHS}"); tok.save_pretrained(f"models/afroxlmr_e{EPOCHS}")
    Path("results").mkdir(exist_ok=True)
    text = report([result], len(X_train), len(X_test)).replace(
        "# Stage 2 baseline results", "# Stage 2 fine-tuned AfroXLMR results")
    text += (f"\nSettings: {EPOCHS} epochs, batch {BATCH}, lr {LR}, seed {SEED}, "
             f"CPU training time {time.time() - start:.0f}s.\n")
    Path(f"results/finetune_e{EPOCHS}.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
