# English Vocab Quiz Agent Skill

这是一个用于“综合英语”词汇自学的 Codex Agent Skill。每次提供词汇表文件后，它会生成一个本地可打开的互动网页，用英文释义作为题干，让学习者填写对应单词，并自动追踪错题直到全部掌握。

## 适用场景

- 你有一份 `.txt` 或 `.md` 词汇表。
- 每行包含：单词、词性、英文解释、中文解释。
- 你希望把词汇表快速变成本地刷题网页。

示例词条：

```text
account v. to explain the reason or cause of sth. 解释原因；说明
expose /v. to enable sb. to see or experience new things 使接触；使体验
essence n. the most important quality of sth. 本质；精髓
```

## 生成的网页功能

- 单文件 HTML，双击即可在浏览器打开。
- 每轮最多 5 题。
- 题目给出英文释义和词性提示，要求填写对应单词。
- 判题时忽略大小写和首尾空格。
- 答错后立即显示正确答案、中文解释和英文解释。
- 答错词会进入错题表。
- 完整词库轮完后，自动进入错题复习。
- 错题答对后从错题表移除。
- 直到所有词都答对后显示通关页。
- 包含进度条、连对计数、轮次总结、学习时间和鼓励语。

## 安装方式

将本仓库作为一个 skill 放到 Codex 的 skills 目录中：

```bash
git clone https://github.com/merlinxdyang/english_vocabulary.git ~/.codex/skills/english-vocab-quiz
```

之后在 Codex 中可以这样使用：

```text
用这个词汇表生成自学网页
```

也可以显式调用：

```text
Use $english-vocab-quiz to generate a local quiz page from this vocabulary file.
```

## 命令行使用

Skill 内置脚本也可以直接运行：

```bash
python3 scripts/generate_vocab_quiz.py /path/to/综合英语词汇.txt
```

默认会在词汇表同目录生成：

```text
vocab_quiz_<原文件名>.html
```

如果要指定输出位置：

```bash
python3 scripts/generate_vocab_quiz.py /path/to/综合英语词汇.txt --output /path/to/vocab_quiz.html
```

## 解析规则

脚本会尽量稳定地解析常见综合英语词汇表格式：

- 使用第一个词性标记作为切分点，例如 `n.`、`v.`、`vt.`、`vi.`、`adj.`、`adv.`、`prep.`、`conj.`、`phr.`。
- 兼容 `expose /v.` 这类词性前带斜杠的写法。
- 从第一个汉字处切分英文解释和中文解释。
- `~` 会替换为当前词条单词。
- 英文解释中有分号时，优先用第一个解释作为题干，完整解释保留在反馈中。
- 重复单词会合并解释。
- 无法解析的行会在命令行输出中列出，不会被编造进题库。

## 文件结构

```text
.
├── SKILL.md
├── README.md
├── agents/
│   └── openai.yaml
└── scripts/
    └── generate_vocab_quiz.py
```

## 注意事项

- 生成的 HTML 不需要联网，也不需要本地服务器。
- 词汇数据会直接嵌入 HTML 文件中。
- 学习进度只保存在当前页面运行状态中，刷新页面会重新开始。
- 建议不要把个人课程词汇表或生成后的 HTML 提交到公开仓库。
