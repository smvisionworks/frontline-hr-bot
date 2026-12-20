# Intent labels

Every message gets exactly ONE intent. If you can't decide, that disagreement
is useful data: write it down in `notes` instead of guessing.

| Intent            | The worker wants to...                                  | Example                                   |
|-------------------|---------------------------------------------------------|-------------------------------------------|
| `leave_balance`   | know how many leave days they have left                 | "how many leave days do I have"           |
| `leave_request`   | take leave on specific days                             | "I want leave on 20 Dec"                  |
| `sick_report`     | say they are sick / can't come in                       | "I'm sick, can't come today"              |
| `payslip_request` | get a copy of a payslip                                 | "send me my March payslip"                |
| `pay_query`       | question or complain about the amount / date of pay     | "my pay is short this month"              |
| `shift_query`     | ask about OR change their shift / roster                | "what time do I start tomorrow"           |
| `other`           | greetings, thanks, off-topic, or anything not above     | "hello", "thanks", "who is my manager"    |

## Rules for tricky cases

1. **Sick + leave:** "I'm sick, can I take leave" -> `sick_report`. Being sick is
   the urgent fact; HR handles it differently from planned leave.
2. **Payslip because pay looks wrong:** "my pay is short, send payslip" ->
   `pay_query`. The complaint is what needs a human.
3. **Greeting + question:** "hi, how much leave do I have" -> label the question
   (`leave_balance`), not the greeting.
4. **Too vague to act on:** "I have a problem" -> `other`.

## Language tag

- `en` - English only
- `zu` - isiZulu only. If an English word like "leave" or "payslip" appears
  (even with an isiZulu prefix, e.g. "i-payslip"), tag it `mixed`.
- `mixed` - both languages in one message

## Columns in messages.csv

`id, text, intent, language, reviewed, notes`

- `reviewed` - `yes` once YOU have checked the text is natural and the label is right.
  Anything Claude wrote in isiZulu starts as `no`: fix the wording if it's not how people really type.
- `notes` - optional, e.g. why a label was hard.

## Test set (important)

Do NOT just split this file at random later. Write the test set yourself in
`data/test.csv`, from scratch, without looking at the training messages.
Otherwise the test set copies the training style and the scores look better
than the bot really is.
