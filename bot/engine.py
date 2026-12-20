"""The bot: turns a classified message plus (fake) payroll data into a reply,
and puts anything a person must see into the HR inbox.

Replies are in isiZulu when the message was isiZulu or mixed. The isiZulu
reply wording was written by Claude and still needs a native speaker's check.
"""
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from bot.classifier import Classifier

DATA_FILE = Path(__file__).resolve().parent / "fake_data.json"

DAYS = {"en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "zu": ["uMsombuluko", "uLwesibili", "uLwesithathu", "uLwesine",
               "uLwesihlanu", "uMgqibelo", "iSonto"]}

GREETING = re.compile(r"^(hi|hello|hey|good (morning|afternoon|evening)|howzit|sawubona|"
                      r"sanibonani|kunjani|unjani|ngiyanibingelela|molo)\b")
THANKS = re.compile(r"^(ok|okay|cool|thanks?|thank you|sharp|sho|yebo|kulungile|"
                    r"ngiyabonga|👍)")
SHIFT_CHANGE = re.compile(r"swap|change|move|extra|late|shintsh")
PAYDAY = re.compile(r"\bwhen\b|nini|payday|ngumhla")
PAY_PROBLEM = re.compile(r"short|less|missing|wrong|didnt|not |deduct|late|why|shoda|kancane|"
                         r"kungani|ayika|ayinge|ayifakwa|alifika|angikaholelwa")

T = {
    "en": {
        "greeting": "Hi {name}! I can help with your leave balance, leave requests, "
                    "reporting sick, payslips, pay questions and shifts. What do you need?",
        "thanks": "Pleasure, {name}!",
        "leave_balance": "{name}, you have {annual} annual leave days, {sick} sick leave "
                         "days and {family} family responsibility days left.",
        "leave_request": "I've sent your leave request to your supervisor, {name}. You have "
                         "{annual} annual leave days left. You'll get the answer here.",
        "leave_none": "You have no annual leave days left, {name}, so I've sent your "
                      "request to HR to talk about unpaid leave.",
        "family": "I'm sorry to hear that, {name}. I've logged this as family "
                  "responsibility leave (you have {family} days left) and told your "
                  "supervisor. HR may ask for proof, like a doctor's note or a death "
                  "certificate.",
        "sick_report": "Get well soon, {name}. I've told your supervisor you're off sick. "
                       "If you're off for more than 2 days in a row, please send a photo "
                       "of your doctor's note here.",
        "payslip_request": "Here is your payslip for {month}, {name}:\nGross: R{gross}\n"
                           "Deductions: R{ded} ({ded_list})\nNet pay: R{net}\n"
                           "(In the real bot the PDF would be attached here.)",
        "pay_query": "Your last pay ({date}) was R{net} after R{ded} in deductions "
                     "({ded_list}). Next payday is {payday}. I've also asked the payroll "
                     "team to check your question. They'll reply here.",
        "payday": "The next payday is {payday}, {name}.",
        "shift_query": "Your next shifts, {name} ({site}):\n{lines}",
        "shift_change": "\nI've passed your change request to your supervisor.",
        "off": "off",
        "handover": "I can't answer that myself, so I've passed your message to HR. "
                    "Someone will reply to you here.",
        "low_confidence": "Sorry, I'm not sure I understood. I've sent your message to HR "
                          "and someone will reply here. You can also ask me about your "
                          "leave balance, payslip or shifts, or report sick.",
        "escalate": "Thank you for telling us, {name}. This is important, so I've passed "
                    "it straight to an HR person, who will contact you today.",
        "unknown": "I can't find this number in our system, so I've passed your message "
                   "to HR. Someone will contact you.",
    },
    "zu": {
        "greeting": "Sawubona {name}! Ngingakusiza nge-leave esele, ukucela i-leave, "
                    "ukubika ukugula, ama-payslip, imibuzo ngeholo nama-shift. Udingani?",
        "thanks": "Ngiyajabula ukukusiza, {name}!",
        "leave_balance": "{name}, usenamalanga angu-{annual} e-annual leave, angu-{sick} "
                         "e-sick leave, nangu-{family} e-family responsibility leave.",
        "leave_request": "Isicelo sakho se-leave ngisithumele kumphathi wakho, {name}. "
                         "Usenamalanga angu-{annual} e-annual leave. Impendulo uzoyithola lapha.",
        "leave_none": "Awusenawo amalanga e-annual leave, {name}, ngakho isicelo sakho "
                      "ngisithumele ku-HR ukuze nixoxe nge-unpaid leave.",
        "family": "Ngiyaxolisa ukuzwa lokho, {name}. Lokhu ngikubhale njenge-family "
                  "responsibility leave (usenamalanga angu-{family}) futhi ngitshele "
                  "umphathi wakho. I-HR ingacela ubufakazi, njengencwadi kadokotela "
                  "noma isitifiketi sokufa.",
        "sick_report": "Sengathi ungalulama masinyane, {name}. Ngitshele umphathi wakho "
                       "ukuthi uyagula. Uma ungekho emsebenzini izinsuku ezingaphezu "
                       "kwezimbili zilandelana, sicela uthumele isithombe sencwadi "
                       "kadokotela lapha.",
        "payslip_request": "Nansi i-payslip yakho ka-{month}, {name}:\nIholo eliphelele: "
                           "R{gross}\nOkudonsiwe: R{ded} ({ded_list})\nOkungene: R{net}\n"
                           "(Ku-bot yangempela i-PDF ibizonamathiselwa lapha.)",
        "pay_query": "Iholo lakho lokugcina ({date}) laba ngu-R{net} ngemuva kokudonswa "
                     "kuka-R{ded} ({ded_list}). Usuku olulandelayo lokuhola ngu-{payday}. "
                     "Ngicele ithimba le-payroll ukuthi libheke umbuzo wakho, "
                     "lizokuphendula lapha.",
        "payday": "Usuku olulandelayo lokuhola ngu-{payday}, {name}.",
        "shift_query": "Ama-shift akho alandelayo, {name} ({site}):\n{lines}",
        "shift_change": "\nIsicelo sakho sokushintsha ngisidlulisele kumphathi wakho.",
        "off": "awusebenzi",
        "handover": "Angikwazi ukuphendula lokho, ngakho umlayezo wakho ngiwudlulisele "
                    "ku-HR. Umuntu uzokuphendula lapha.",
        "low_confidence": "Uxolo, angiqiniseki ukuthi ngikuzwile. Umlayezo wakho "
                          "ngiwuthumele ku-HR, umuntu uzokuphendula lapha. Ungangibuza "
                          "nange-leave esele, i-payslip noma ama-shift, noma ubike "
                          "ukuthi uyagula.",
        "escalate": "Siyabonga ngokusitshela, {name}. Lokhu kubalulekile, ngakho "
                    "ngikudlulisele ngqo kumuntu we-HR ozokuthinta namuhla.",
        "unknown": "Angiyitholi le nombolo ohlelweni lwethu, ngakho umlayezo wakho "
                   "ngiwudlulisele ku-HR. Umuntu uzokuthinta.",
    },
}


def rand(x):
    return f"{x:,.2f}".replace(",", " ")


class Bot:
    def __init__(self, data_file=DATA_FILE, classifier=None, today=None):
        data = json.loads(Path(data_file).read_text(encoding="utf-8"))
        self.workers = data["workers"]
        self.payday = data["payday"]
        self.classifier = classifier or Classifier()
        self.today = today or date.today()
        self.inbox = []

    def _to_inbox(self, phone, text, kind, detail=None):
        w = self.workers.get(phone)
        self.inbox.append({
            "time": datetime.now().strftime("%H:%M"),
            "phone": phone,
            "worker": f"{w['name']} {w['surname']}" if w else "unknown number",
            "message": text, "kind": kind, "detail": detail,
        })

    def _shift_lines(self, w, lang):
        lines = []
        for i in range(7):
            d = self.today + timedelta(days=i)
            day = f"{DAYS[lang][d.weekday()]} {d.day:02d}/{d.month:02d}"
            s = w["shift"]
            when = f"{s['start']}-{s['end']}" if d.weekday() in s["days"] else T[lang]["off"]
            lines.append(f"{day}: {when}")
        return "\n".join(lines)

    def handle(self, phone, text):
        result = self.classifier.classify(text)
        lang = "zu" if result["language"] in ("zu", "mixed") else "en"
        t = T[lang]
        w = self.workers.get(phone)
        if not w:
            self._to_inbox(phone, text, "handover", "unknown number")
            return {"reply": t["unknown"], "debug": result}

        clean = text.lower().strip()
        pay = w["last_pay"]
        ded = sum(pay["deductions"].values())
        fields = {
            "name": w["name"], "site": w["site"], **w["leave"],
            "month": pay["month"], "date": pay["date"], "payday": self.payday,
            "gross": rand(pay["gross"]), "ded": rand(ded), "net": rand(pay["gross"] - ded),
            "ded_list": ", ".join(f"{k} R{rand(v)}" for k, v in pay["deductions"].items()),
        }
        intent, reason = result["intent"], result["reason"]

        if reason and reason != "low confidence" and result["handover"]:
            self._to_inbox(phone, text, "urgent", reason)
            reply = t["escalate"]
        elif result["handover"]:
            self._to_inbox(phone, text, "handover", f"low confidence ({result['confidence']})")
            reply = t["low_confidence"]
        elif reason == "family responsibility":
            self._to_inbox(phone, text, "family responsibility leave")
            reply = t["family"]
        elif intent == "leave_request":
            if w["leave"]["annual"] == 0:
                self._to_inbox(phone, text, "leave request", "no annual leave left")
                reply = t["leave_none"]
            else:
                self._to_inbox(phone, text, "leave request")
                reply = t["leave_request"]
        elif intent == "sick_report":
            self._to_inbox(phone, text, "sick report")
            reply = t["sick_report"]
        elif intent == "pay_query" and PAYDAY.search(clean) and not PAY_PROBLEM.search(clean):
            reply = t["payday"]  # just asking the date: no need to bother payroll
        elif intent == "pay_query":
            self._to_inbox(phone, text, "payroll check")
            reply = t["pay_query"]
        elif intent == "shift_query":
            reply = t["shift_query"]
            fields["lines"] = self._shift_lines(w, lang)
            if SHIFT_CHANGE.search(clean):
                self._to_inbox(phone, text, "shift change")
                reply += t["shift_change"]
        elif intent in ("leave_balance", "payslip_request"):
            reply = t[intent]
        elif GREETING.search(clean):
            reply = t["greeting"]
        elif THANKS.search(clean):
            reply = t["thanks"]
        else:
            self._to_inbox(phone, text, "handover", "not something the bot handles")
            reply = t["handover"]

        return {"reply": reply.format(**fields), "debug": result}
