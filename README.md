# Frontline HR assistant (work in progress)

A WhatsApp-style HR assistant for South African frontline workers. It
answers leave, pay, payslip and shift questions, and hands over to a human
when it isn't confident.

The hard part: real messages are short, misspelt and often mix isiZulu and
English. This project measures how well different models handle that, per
language, instead of reporting one overall score.

## Status

- [ ] Stage 1 - labelled dataset (`data/`)
- [ ] Stage 2 - baseline vs fine-tuned multilingual model
- [ ] Stage 3 - evaluation per language + confidence threshold for handover
- [ ] Stage 4 - chat bot with fake payroll data

## How it was built

Built by Siyabonga Mthethwa with Claude Code as a coding agent. Design
decisions, dataset labelling and evaluation are mine; see commit history.

## Run

    python scripts/check_data.py
