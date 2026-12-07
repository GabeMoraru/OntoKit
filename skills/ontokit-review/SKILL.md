---
name: ontokit-review
description: Walk the person through the assumed and unknown facts in an OntoKit process map so they can confirm, correct or remove each one.
argument-hint: "[file] [area]"
disable-model-invocation: true
license: MIT
---

# Review assumed facts

Follow the `ontokit` skill: its rules and its write loop.

Limit the review to the file and area the person gave, if any.

1. **Collect** the elements and links that have no status or `status: unknown`, plus all open questions. If an area was given, keep only that process, using `parent`. With review off, these are mostly earlier guesses and estimates. If there are none, say so and go through the open questions.
2. **Group them by process**, and present 5 to 10 at a time as plain sentences. Give each element one sentence with its links folded in: for a step, who does it, what it uses, reads and writes, and what comes next. For example: "The warehouse team picks orders by hand from a printed list, about 400 a day, and packing comes next. Source: ops call." Confirming the sentence confirms the element and the links it mentions. If the person wants to go faster, show a whole process as one compact numbered list and let them confirm it in one answer, such as "all yes except 4". They still see every fact they confirm.
3. **For each one**, the person can confirm, correct, remove or skip it. Confirmed and corrected facts get `status: confirmed`. Answered open questions are removed, and the facts they settle are updated. Rules, goals and assumptions have no status: show them once so the person can correct them, and don't count them.
4. **Run the write loop** after each batch.
5. **Finish** with the progress so far, such as "42 of 60 facts confirmed, 3 open questions left."
