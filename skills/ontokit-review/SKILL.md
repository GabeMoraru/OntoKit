---
name: ontokit-review
description: Walk the person through the assumed and unknown facts in an OntoKit bundle so they can confirm, correct or remove each one.
argument-hint: "[bundle] [process]"
disable-model-invocation: true
license: MIT
---

# Review assumed facts

Follow the `ontokit` skill: its rules and its write loop.

Limit the review to the bundle and process the person gave, if any.

1. **Collect** the concepts, steps and links that aren't confirmed, plus all open questions and anything past its `stale_after` date. `ontokit read <bundle>` lists them under "Not confirmed yet". With review off, these are mostly earlier guesses and estimates. If there are none, say so and go through the open questions.
2. **Group them by process**, and present 5 to 10 at a time as plain sentences. Give each step one sentence with its links folded in: who does it, what it uses, reads and writes, and what comes next. For example: "The receiving clerk counts goods against the PO on paper, about 25 minutes a truck, and posting the receipt comes next. Source: receiving walkthrough." Confirming the sentence confirms the step and the links it mentions. If the person wants to go faster, show a whole process as one compact numbered list and let them confirm it in one answer, such as "all yes except 4". They still see every fact they confirm.
3. **For each one**, the person can confirm, correct, remove or skip it. Confirmed and corrected facts get `status: confirmed`, and an entry in `verified` when you know the person's role or name; a confirmed link then needs no status of its own when what it's written on is confirmed too. Answered open questions are removed, and the facts they settle are updated. A question that starts "Correction from" was left in the viewer: make the change it asks for, then remove it. Assumptions have no status: show them once so the person can correct them, and don't count them.
4. **Run the write loop** after each batch.
5. **Finish** with the progress so far, such as "42 of 60 facts confirmed, 3 open questions left."
