---
name: english-vocab-quiz
description: Generate a local single-file interactive English vocabulary self-study quiz from uploaded word-list files. Use when the user provides a Comprehensive English vocabulary table/list with word, part of speech, English definition, and Chinese meaning, or says prompts such as "用这个词汇表生成自学网页", "生成词汇自学网页", "做综合英语词汇练习", or asks for a browser-based fill-in-the-word quiz from a vocabulary file.
---

# English Vocab Quiz

## Workflow

Use `scripts/generate_vocab_quiz.py` for the whole job whenever possible. It parses the vocabulary file, prints parsing statistics, and writes a local HTML quiz with embedded CSS, JavaScript, and vocabulary JSON.

```bash
python3 /path/to/english-vocab-quiz/scripts/generate_vocab_quiz.py <vocab-file>
```

Use `--output <file.html>` only when the user requests a specific destination. Default output is `vocab_quiz_<input-stem>.html` beside the input file.

## Input Expectations

Prefer `.txt` or `.md` files with one vocabulary entry per line:

```text
account v. to explain the reason or cause of sth. 解释原因；说明
```

The parser also tolerates leading numbers/bullets, tabular spacing, duplicate words, and common part-of-speech markers such as `n.`, `v.`, `vt.`, `vi.`, `adj.`, `adv.`, `prep.`, `conj.`, `phr.`, and `abbr.`.

Parsing rules:

- Use the first part-of-speech marker as the split point between word and definition.
- Split English and Chinese definitions at the first CJK character.
- Expand `~` inside definitions to the parsed word or phrase.
- Use the first semicolon-separated English definition as the quiz prompt while keeping the full English definition in feedback.
- Merge duplicate words case-insensitively, preserving distinct parts of speech and meanings.
- Report unparsed lines; do not invent missing words or definitions.

## Output Behavior

The generated page must be standalone: no server, no network, no external libraries. It must embed only vocabulary parsed from the provided file.

Quiz behavior:

- Show up to 5 questions per round.
- Prompt with the English definition and part of speech; require the learner to type the matching word.
- Judge answers case-insensitively after trimming whitespace and normalizing repeated spaces.
- Mark wrong answers immediately, show the correct word, Chinese meaning, and full English definition, then add the item to the wrong-word table.
- Continue through the full vocabulary pool first.
- After the pool is exhausted, randomly drill wrong words in rounds of up to 5 until every wrong word is answered correctly.
- Show progress, streak, round summaries, encouragement messages, a collapsible wrong-word table, total time, and a completion screen.

## Delivery

After running the script, report:

- Output HTML path.
- Total parsed entries and duplicate merge count.
- Any unparsed lines, with a short note that those lines were skipped.
- How to open the file: double-click it or open it in a browser.
