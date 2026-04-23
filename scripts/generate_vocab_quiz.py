#!/usr/bin/env python3
"""Generate a standalone English vocabulary quiz HTML file."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path


CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
POS_TOKEN = (
    r"(?:n|v|vt|vi|a|ad|adj|adv|prep|conj|pron|det|art|aux|modal|interj|int|num|abbr|phr|phrase|pl|sing)"
)
POS_RE = re.compile(
    rf"^(?P<word>.+?)\s+/?(?P<pos>{POS_TOKEN}\.?(?:\s*/\s*{POS_TOKEN}\.?)*)(?:\s+|$)(?P<rest>.*)$",
    re.IGNORECASE,
)
LEADING_MARK_RE = re.compile(r"^\s*(?:[-*•]+|\(?\d+[\).、.：:]?|\d+\s+)\s*")
SPACE_RE = re.compile(r"\s+")


@dataclass
class Entry:
    word: str
    pos: list[str] = field(default_factory=list)
    en: list[str] = field(default_factory=list)
    zh: list[str] = field(default_factory=list)

    def add(self, pos: str, en_text: str, zh_text: str) -> None:
        if pos and pos not in self.pos:
            self.pos.append(pos)
        if en_text and en_text not in self.en:
            self.en.append(en_text)
        if zh_text and zh_text not in self.zh:
            self.zh.append(zh_text)


def read_text(path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "big5"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(encoding="utf-8", errors="replace")


def clean_line(line: str) -> str:
    line = line.strip()
    line = LEADING_MARK_RE.sub("", line)
    return SPACE_RE.sub(" ", line).strip()


def normalize_word(word: str) -> str:
    word = word.strip(" \t:：;；,，")
    return SPACE_RE.sub(" ", word)


def split_en_zh(rest: str) -> tuple[str, str]:
    match = CJK_RE.search(rest)
    if not match:
        return rest.strip(" ;；,，"), ""
    en_text = rest[: match.start()].strip(" ;；,，")
    zh_text = rest[match.start() :].strip(" ;；,，")
    return en_text, zh_text


def primary_definition(en_text: str) -> str:
    parts = re.split(r"\s*[;；]\s*", en_text)
    for part in parts:
        part = part.strip()
        if part:
            return part
    return en_text.strip()


def parse_vocab(path: Path) -> tuple[list[dict], list[dict], dict]:
    entries: dict[str, Entry] = {}
    failed: list[dict] = []
    raw_count = 0

    for line_number, raw_line in enumerate(read_text(path).splitlines(), start=1):
        line = clean_line(raw_line)
        if not line or not re.search(r"[A-Za-z]", line):
            continue

        raw_count += 1
        match = POS_RE.match(line)
        if not match:
            failed.append({"line": line_number, "text": raw_line.strip()})
            continue

        word = normalize_word(match.group("word"))
        pos = match.group("pos").replace(" ", "")
        rest = match.group("rest").strip()
        if not word or not rest:
            failed.append({"line": line_number, "text": raw_line.strip()})
            continue

        rest = rest.replace("~", word)
        en_text, zh_text = split_en_zh(rest)
        en_text = SPACE_RE.sub(" ", en_text).strip()
        zh_text = SPACE_RE.sub(" ", zh_text).strip()

        if not en_text and not zh_text:
            failed.append({"line": line_number, "text": raw_line.strip()})
            continue

        key = word.casefold()
        if key not in entries:
            entries[key] = Entry(word=word)
        entries[key].add(pos=pos, en_text=en_text, zh_text=zh_text)

    vocab = []
    for index, entry in enumerate(entries.values(), start=1):
        full_en = "; ".join(entry.en).strip()
        vocab.append(
            {
                "id": index,
                "word": entry.word,
                "answer": entry.word,
                "pos": "/".join(entry.pos) if entry.pos else "",
                "prompt": primary_definition(full_en),
                "en": full_en,
                "zh": "；".join(entry.zh).strip() or "暂无中文释义",
                "difficulty": difficulty(entry.word, full_en),
            }
        )

    stats = {
        "raw_entries": raw_count,
        "parsed_entries": len(vocab),
        "failed_lines": len(failed),
        "duplicates_merged": max(0, raw_count - len(vocab) - len(failed)),
    }
    return vocab, failed, stats


def difficulty(word: str, en_text: str) -> str:
    definition_words = len(re.findall(r"[A-Za-z]+", en_text))
    score = len(word.replace(" ", "")) + definition_words
    if score <= 12:
        return "easy"
    if score <= 24:
        return "medium"
    return "hard"


def safe_output_path(input_path: Path, output: str | None) -> Path:
    if output:
        return Path(output).expanduser().resolve()
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", input_path.stem).strip("_") or "vocab"
    return input_path.with_name(f"vocab_quiz_{stem}.html").resolve()


def build_html(vocab: list[dict], source_name: str, stats: dict) -> str:
    data_json = json.dumps(
        {"source": source_name, "stats": stats, "vocab": vocab},
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("</", "<\\/")

    template = """<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>词汇自学挑战 - __SOURCE_NAME__</title>
  <style>
    :root {{
      --bg: #f7f4ec;
      --ink: #1e2732;
      --muted: #697281;
      --panel: #fffefa;
      --line: #ded7c8;
      --blue: #2f66d0;
      --green: #20815f;
      --red: #c83d32;
      --gold: #d28b24;
      --shadow: 0 18px 48px rgba(39, 50, 63, .14);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      min-height: 100vh;
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: var(--ink);
      background:
        radial-gradient(circle at 18% 12%, rgba(47, 102, 208, .13), transparent 32%),
        linear-gradient(135deg, #fbf8ef 0%, #eef5f1 52%, #f8efe9 100%);
    }}
    button, input {{ font: inherit; }}
    .shell {{
      width: min(1180px, calc(100% - 32px));
      margin: 0 auto;
      padding: 28px 0 36px;
    }}
    header {{
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 18px;
      align-items: end;
      margin-bottom: 18px;
    }}
    h1 {{
      margin: 0 0 8px;
      font-size: clamp(28px, 4vw, 48px);
      line-height: 1.02;
      letter-spacing: 0;
    }}
    .subtitle {{ color: var(--muted); margin: 0; max-width: 720px; }}
    .stats {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      justify-content: flex-end;
    }}
    .pill {{
      min-height: 38px;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 8px 12px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: rgba(255, 254, 250, .82);
      color: var(--muted);
      white-space: nowrap;
    }}
    .pill strong {{ color: var(--ink); }}
    .progress-wrap {{
      height: 12px;
      border: 1px solid var(--line);
      border-radius: 999px;
      background: rgba(255,255,255,.55);
      overflow: hidden;
      margin-bottom: 18px;
    }}
    .progress-bar {{
      width: 0%;
      height: 100%;
      background: linear-gradient(90deg, var(--green), var(--blue));
      transition: width .35s ease;
    }}
    main {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) 320px;
      gap: 18px;
      align-items: start;
    }}
    .quiz, .side, .summary, .done {{
      border: 1px solid var(--line);
      background: rgba(255, 254, 250, .9);
      box-shadow: var(--shadow);
      border-radius: 8px;
    }}
    .quiz {{
      min-height: 520px;
      padding: clamp(20px, 4vw, 36px);
      position: relative;
      overflow: hidden;
    }}
    .round-label {{
      color: var(--blue);
      font-weight: 800;
      margin-bottom: 18px;
    }}
    .definition {{
      font-size: clamp(25px, 4.1vw, 44px);
      line-height: 1.16;
      margin: 0 0 16px;
      max-width: 880px;
    }}
    .hintline {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      color: var(--muted);
      margin-bottom: 28px;
    }}
    .answer-row {{
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 10px;
      align-items: center;
      margin-bottom: 18px;
    }}
    input {{
      width: 100%;
      min-height: 58px;
      border: 2px solid #c8c1b2;
      border-radius: 8px;
      padding: 0 16px;
      background: #fff;
      color: var(--ink);
      outline: none;
      font-size: 20px;
    }}
    input:focus {{ border-color: var(--blue); box-shadow: 0 0 0 4px rgba(47, 102, 208, .12); }}
    .btn {{
      min-height: 58px;
      border: 0;
      border-radius: 8px;
      padding: 0 18px;
      background: var(--blue);
      color: #fff;
      font-weight: 800;
      cursor: pointer;
    }}
    .btn.secondary {{ background: #2f3845; }}
    .btn.ghost {{
      background: transparent;
      color: var(--ink);
      border: 1px solid var(--line);
    }}
    .feedback {{
      min-height: 92px;
      border-radius: 8px;
      padding: 14px 16px;
      border: 1px solid transparent;
      background: rgba(255,255,255,.55);
    }}
    .feedback.good {{ border-color: rgba(32,129,95,.4); background: rgba(32,129,95,.09); }}
    .feedback.bad {{ border-color: rgba(200,61,50,.38); background: rgba(200,61,50,.08); }}
    .feedback-title {{ font-weight: 900; margin-bottom: 6px; }}
    .answer-word {{ font-weight: 900; color: var(--red); }}
    .side {{ padding: 16px; }}
    .side h2 {{ margin: 0 0 10px; font-size: 18px; }}
    details {{ border-top: 1px solid var(--line); padding-top: 10px; }}
    summary {{ cursor: pointer; font-weight: 800; color: var(--blue); }}
    .wrong-list {{
      display: grid;
      gap: 8px;
      max-height: 380px;
      overflow: auto;
      padding-right: 4px;
      margin-top: 12px;
    }}
    .wrong-item {{
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      background: #fff;
    }}
    .wrong-item strong {{ display: block; }}
    .wrong-item span {{ color: var(--muted); font-size: 14px; }}
    .mini-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 14px; }}
    .mini {{
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      background: #fff;
    }}
    .mini b {{ display: block; font-size: 24px; }}
    .summary, .done {{
      display: none;
      padding: clamp(22px, 5vw, 42px);
      text-align: center;
      min-height: 520px;
      align-content: center;
    }}
    .summary h2, .done h2 {{ margin: 0 0 12px; font-size: clamp(28px, 4vw, 44px); }}
    .summary p, .done p {{ color: var(--muted); font-size: 18px; }}
    .celebrate {{
      font-size: 56px;
      margin-bottom: 10px;
      animation: pop 1.2s ease infinite alternate;
    }}
    .confetti {{
      position: absolute;
      width: 8px;
      height: 14px;
      top: -20px;
      border-radius: 2px;
      animation: fall 1.5s linear forwards;
    }}
    @keyframes pop {{ from {{ transform: scale(.96); }} to {{ transform: scale(1.04); }} }}
    @keyframes fall {{ to {{ transform: translateY(620px) rotate(360deg); opacity: 0; }} }}
    @media (max-width: 860px) {{
      header, main {{ grid-template-columns: 1fr; }}
      .stats {{ justify-content: flex-start; }}
      .answer-row {{ grid-template-columns: 1fr; }}
      .btn {{ width: 100%; }}
    }}
  </style>
</head>
<body>
  <script id="quiz-data" type="application/json">__DATA_JSON__</script>
  <div class="shell">
    <header>
      <div>
        <h1>词汇自学挑战</h1>
        <p class="subtitle" id="sourceLine"></p>
      </div>
      <div class="stats">
        <div class="pill">已掌握 <strong id="masteredText">0/0</strong></div>
        <div class="pill">连对 <strong id="streakText">0</strong></div>
        <div class="pill">错题 <strong id="wrongText">0</strong></div>
      </div>
    </header>

    <div class="progress-wrap" aria-label="progress">
      <div class="progress-bar" id="progressBar"></div>
    </div>

    <main>
      <section class="quiz" id="quizPanel">
        <div class="round-label" id="roundLabel"></div>
        <p class="definition" id="definitionText"></p>
        <div class="hintline">
          <span id="posText"></span>
          <span id="questionCount"></span>
          <span id="difficultyText"></span>
        </div>
        <div class="answer-row">
          <input id="answerInput" autocomplete="off" spellcheck="false" placeholder="输入对应单词">
          <button class="btn" id="submitBtn">提交</button>
        </div>
        <div class="feedback" id="feedbackBox"></div>
      </section>

      <section class="summary" id="summaryPanel">
        <h2 id="summaryTitle"></h2>
        <p id="summaryText"></p>
        <button class="btn secondary" id="nextRoundBtn">下一轮</button>
      </section>

      <section class="done" id="donePanel">
        <div class="celebrate">完成</div>
        <h2>全部攻克</h2>
        <p id="doneText"></p>
        <button class="btn secondary" id="restartBtn">再来一遍</button>
      </section>

      <aside class="side">
        <div class="mini-grid">
          <div class="mini"><b id="roundNo">1</b><span>当前轮次</span></div>
          <div class="mini"><b id="timeText">00:00</b><span>学习时间</span></div>
        </div>
        <details open>
          <summary>错题表</summary>
          <div class="wrong-list" id="wrongList"></div>
        </details>
      </aside>
    </main>
  </div>

  <script>
    const payload = JSON.parse(document.getElementById('quiz-data').textContent);
    const vocab = payload.vocab;
    const byId = new Map(vocab.map(item => [item.id, item]));
    const goodLines = ['太棒了！', '稳！', '记得真牢！', '继续保持这个状态！'];
    const badLines = ['没关系，记住它就是你的了！', '错一次，下次就能记得更牢！', '现在补上，下一轮就稳了。'];
    const summaryLines = ['这一轮很扎实，继续推进。', '节奏很好，短轮练习最适合巩固。', '错题已经被抓出来了，下一轮专门拿下它们。'];

    let pool = shuffle(vocab.map(item => item.id));
    let wrong = new Set();
    let mastered = new Set();
    let currentRound = [];
    let questionIndex = 0;
    let roundNumber = 1;
    let reviewRound = 0;
    let roundCorrect = 0;
    let roundAnswered = 0;
    let streak = 0;
    let mode = 'learning';
    let awaitingNext = false;
    let startTime = Date.now();
    let timer = null;

    const el = {
      sourceLine: document.getElementById('sourceLine'),
      masteredText: document.getElementById('masteredText'),
      streakText: document.getElementById('streakText'),
      wrongText: document.getElementById('wrongText'),
      progressBar: document.getElementById('progressBar'),
      quizPanel: document.getElementById('quizPanel'),
      summaryPanel: document.getElementById('summaryPanel'),
      donePanel: document.getElementById('donePanel'),
      roundLabel: document.getElementById('roundLabel'),
      definitionText: document.getElementById('definitionText'),
      posText: document.getElementById('posText'),
      questionCount: document.getElementById('questionCount'),
      difficultyText: document.getElementById('difficultyText'),
      answerInput: document.getElementById('answerInput'),
      submitBtn: document.getElementById('submitBtn'),
      feedbackBox: document.getElementById('feedbackBox'),
      wrongList: document.getElementById('wrongList'),
      roundNo: document.getElementById('roundNo'),
      timeText: document.getElementById('timeText'),
      summaryTitle: document.getElementById('summaryTitle'),
      summaryText: document.getElementById('summaryText'),
      nextRoundBtn: document.getElementById('nextRoundBtn'),
      doneText: document.getElementById('doneText'),
      restartBtn: document.getElementById('restartBtn')
    };

    function shuffle(items) {
      const arr = [...items];
      for (let i = arr.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [arr[i], arr[j]] = [arr[j], arr[i]];
      }
      return arr;
    }

    function norm(value) {
      return value.trim().toLowerCase().replace(/[’‘]/g, "'").replace(/\\s+/g, ' ');
    }

    function pickLine(lines) {
      return lines[Math.floor(Math.random() * lines.length)];
    }

    function startRound() {
      if (pool.length === 0 && wrong.size === 0) {
        showDone();
        return;
      }
      mode = pool.length > 0 ? 'learning' : 'review';
      if (mode === 'learning') {
        currentRound = pool.splice(0, 5);
      } else {
        reviewRound += 1;
        currentRound = shuffle([...wrong]).slice(0, 5);
      }
      questionIndex = 0;
      roundCorrect = 0;
      roundAnswered = 0;
      awaitingNext = false;
      el.summaryPanel.style.display = 'none';
      el.donePanel.style.display = 'none';
      el.quizPanel.style.display = 'block';
      renderQuestion();
      renderStats();
    }

    function renderQuestion() {
      const item = byId.get(currentRound[questionIndex]);
      el.roundLabel.textContent = mode === 'learning'
        ? `第 ${roundNumber} 轮 · 新词练习`
        : `第 ${roundNumber} 轮 · 错题复习 ${reviewRound}`;
      el.definitionText.textContent = item.prompt || item.en || item.zh;
      el.posText.textContent = item.pos ? `词性：${item.pos}` : '词性：未标注';
      el.questionCount.textContent = `本轮 ${questionIndex + 1}/${currentRound.length}`;
      el.difficultyText.textContent = `难度：${item.difficulty}`;
      el.answerInput.value = '';
      el.answerInput.disabled = false;
      el.submitBtn.textContent = '提交';
      el.feedbackBox.className = 'feedback';
      el.feedbackBox.innerHTML = '读英文解释，写出词汇表里的对应单词。';
      el.answerInput.focus();
    }

    function submitAnswer() {
      if (awaitingNext) {
        nextQuestion();
        return;
      }
      const item = byId.get(currentRound[questionIndex]);
      const userAnswer = norm(el.answerInput.value);
      if (!userAnswer) {
        el.feedbackBox.className = 'feedback bad';
        el.feedbackBox.innerHTML = '<div class="feedback-title">先写一个答案再提交。</div>';
        return;
      }

      const accepted = [item.answer, item.word].map(norm);
      const correct = accepted.includes(userAnswer);
      roundAnswered += 1;
      el.answerInput.disabled = true;
      awaitingNext = true;
      el.submitBtn.textContent = questionIndex + 1 >= currentRound.length ? '看总结' : '下一题';

      if (correct) {
        roundCorrect += 1;
        streak += 1;
        mastered.add(item.id);
        wrong.delete(item.id);
        el.feedbackBox.className = 'feedback good';
        const streakLine = streak >= 3 ? `<br><strong>连对 ${streak} 题，手感很好。</strong>` : '';
        el.feedbackBox.innerHTML = `<div class="feedback-title">${pickLine(goodLines)}</div>${htmlText(item.word)}${streakLine}`;
        if (streak >= 3) burst();
      } else {
        streak = 0;
        wrong.add(item.id);
        mastered.delete(item.id);
        el.feedbackBox.className = 'feedback bad';
        el.feedbackBox.innerHTML = `<div class="feedback-title">${pickLine(badLines)}</div>
          正确答案：<span class="answer-word">${htmlText(item.word)}</span><br>
          中文：${htmlText(item.zh)}<br>
          英文：${htmlText(item.en || item.prompt)}`;
      }
      renderStats();
    }

    function nextQuestion() {
      if (questionIndex + 1 >= currentRound.length) {
        showSummary();
        return;
      }
      questionIndex += 1;
      awaitingNext = false;
      renderQuestion();
    }

    function showSummary() {
      const rate = roundAnswered ? Math.round((roundCorrect / roundAnswered) * 100) : 0;
      el.quizPanel.style.display = 'none';
      el.summaryPanel.style.display = 'grid';
      el.summaryTitle.textContent = `本轮正确率 ${rate}%`;
      el.summaryText.textContent = `${pickLine(summaryLines)} 本轮 ${roundCorrect}/${roundAnswered}，当前错题 ${wrong.size} 个。`;
      roundNumber += 1;
      renderStats();
    }

    function showDone() {
      clearInterval(timer);
      el.quizPanel.style.display = 'none';
      el.summaryPanel.style.display = 'none';
      el.donePanel.style.display = 'grid';
      el.doneText.textContent = `全部单词都已答对，用时 ${formatTime(Date.now() - startTime)}。`;
      burst(60);
      renderStats();
    }

    function renderStats() {
      const total = vocab.length;
      const masteredCount = mastered.size;
      el.masteredText.textContent = `${masteredCount}/${total}`;
      el.streakText.textContent = String(streak);
      el.wrongText.textContent = String(wrong.size);
      el.roundNo.textContent = String(roundNumber);
      el.progressBar.style.width = total ? `${Math.round((masteredCount / total) * 100)}%` : '0%';
      if (wrong.size === 0) {
        el.wrongList.innerHTML = '<div class="wrong-item"><strong>暂无错题</strong><span>保持这个状态。</span></div>';
      } else {
        el.wrongList.innerHTML = [...wrong].map(id => {
          const item = byId.get(id);
          return `<div class="wrong-item"><strong>${htmlText(item.word)}</strong><span>${htmlText(item.zh)}</span></div>`;
        }).join('');
      }
    }

    function htmlText(value) {
      return String(value ?? '').replace(/[&<>"']/g, ch => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
      }[ch]));
    }

    function formatTime(ms) {
      const totalSeconds = Math.floor(ms / 1000);
      const minutes = String(Math.floor(totalSeconds / 60)).padStart(2, '0');
      const seconds = String(totalSeconds % 60).padStart(2, '0');
      return `${minutes}:${seconds}`;
    }

    function burst(count = 24) {
      const colors = ['#2f66d0', '#20815f', '#c83d32', '#d28b24', '#7f5ab6'];
      for (let i = 0; i < count; i++) {
        const piece = document.createElement('span');
        piece.className = 'confetti';
        piece.style.left = `${Math.random() * 100}%`;
        piece.style.background = colors[i % colors.length];
        piece.style.animationDelay = `${Math.random() * .3}s`;
        el.quizPanel.appendChild(piece);
        setTimeout(() => piece.remove(), 1800);
      }
    }

    function restart() {
      pool = shuffle(vocab.map(item => item.id));
      wrong = new Set();
      mastered = new Set();
      roundNumber = 1;
      reviewRound = 0;
      streak = 0;
      startTime = Date.now();
      clearInterval(timer);
      timer = setInterval(() => {
        el.timeText.textContent = formatTime(Date.now() - startTime);
      }, 1000);
      startRound();
    }

    el.sourceLine.textContent = `${payload.source} · ${vocab.length} 个词条 · 每轮最多 5 题`;
    el.submitBtn.addEventListener('click', submitAnswer);
    el.nextRoundBtn.addEventListener('click', startRound);
    el.restartBtn.addEventListener('click', restart);
    el.answerInput.addEventListener('keydown', event => {
      if (event.key === 'Enter') submitAnswer();
    });

    if (vocab.length === 0) {
      el.definitionText.textContent = '没有解析到可用词条。';
      el.answerInput.disabled = true;
      el.submitBtn.disabled = true;
    } else {
      timer = setInterval(() => {
        el.timeText.textContent = formatTime(Date.now() - startTime);
      }, 1000);
      startRound();
    }
  </script>
</body>
</html>
"""
    template = template.replace("{{", "{").replace("}}", "}")
    return template.replace("__SOURCE_NAME__", html.escape(source_name)).replace("__DATA_JSON__", data_json)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vocab_file", help="Path to a vocabulary .txt/.md file")
    parser.add_argument("--output", "-o", help="Output .html path")
    args = parser.parse_args(argv)

    input_path = Path(args.vocab_file).expanduser().resolve()
    if not input_path.exists():
        print(f"Input file not found: {input_path}", file=sys.stderr)
        return 2

    vocab, failed, stats = parse_vocab(input_path)
    output_path = safe_output_path(input_path, args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(build_html(vocab, input_path.name, stats), encoding="utf-8")

    print(f"Output: {output_path}")
    print(f"Raw entries: {stats['raw_entries']}")
    print(f"Parsed entries: {stats['parsed_entries']}")
    print(f"Duplicates merged: {stats['duplicates_merged']}")
    print(f"Unparsed lines: {stats['failed_lines']}")
    if failed:
        print("Skipped lines:")
        for item in failed[:20]:
            print(f"  line {item['line']}: {item['text']}")
        if len(failed) > 20:
            print(f"  ... {len(failed) - 20} more")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
