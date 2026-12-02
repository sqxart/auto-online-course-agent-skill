# 课程题库与复习卡

用户要整理某门课的已批阅测验、总结知识点或制作复习卡时读本页。两条流程可单独执行。把本次课程材料放在私有任务目录，交付生成的文件及覆盖章节。

以下 PowerShell 命令在本次私有任务目录中运行。先把 $skillRoot 设为宿主本次返回的技能根目录，输入与输出路径均以任务目录为基准。

## 从已批阅结果导出题库

1. 优先使用本次课程已经保存的批阅结果。需要补采时，从当前宿主公开的课程目录进入标明「已批阅」「查看结果」的记录。若目录只提供「开始」「继续作答」或「重做」，跳过该项，在交付说明中列出缺口。
2. 学习通包内的 `scripts/collect_reviewed_quiz.js` 可从已批阅结果帧读取可见内容，传入与目录一致的 course、section 和可选 section_title、work_id。MOOC 或只支持截图的宿主按下面格式记录可见批阅字段。同节多份测验用 work_id 区分，先收齐本次结果的所有分页。已保存的 DSH quiz-bank-capture 也可直接作为输入。

~~~json
{
  "kind": "quiz-bank-capture",
  "page": "graded-result",
  "course": "示例课",
  "section": "1.2",
  "section_title": "浮力",
  "meta": {"question_count": 1, "attempt": 1},
  "questions": [{
    "qtype_text": "判断题", "stem": "浮力方向竖直向上。",
    "options": [], "my_answer": "对", "correct": null, "score": 2, "max_score": 2
  }]
}
~~~

仅在可见结果页确认该题得分和该题满分时填 score 和 max_score。有平台明确公布的答案时填 correct，未公布留 null。多个测验位于同一节时为各次结果保留可区分的 work_id。核对课程、题量、题干、选项顺序和作答次数；题目含公式或图片时，先核对并转录其必要内容。

~~~powershell
python -X utf8 "$skillRoot/scripts/study_materials.py" bank result-1.json result-2.json --out bank
~~~

交付 bank.md 和 bank.json。每题都区分「我的答案」、平台公布答案和从本题明确判对或满分确认的客观题答案。批阅未给足依据的题保留「待核实」。分数使用每题的实际显示值。

## 从字幕或已有转写制作知识点与复习卡

1. 对齐本次课程、章节和媒体。收集已有 SRT、逐段文本或受支持的 VTT；只有本地音视频时按[无字幕转写](transcription.md)处理。将同一节的多个媒体分别列入计划。缺少材料的节用 missing 记录原因。
2. 逐节阅读字幕或转写，提炼定义、判断条件、容易混淆的区别。每张卡片写一个可自测的问题、一段有依据的答案和一段支持答案的原话。先人工或由模型核对原话是否足以支持答案；脚本负责检查引用位置和原话是否相符。
3. 将计划存为 UTF-8 JSON，每个 source 相对计划文件或使用本地绝对路径。first 和 last 为从 1 起算的字幕条序号或纯文本的非空行序号，两端都包含。quote 可跨相邻条目。

~~~json
{
  "course": "示例课",
  "sections": [
    {"section": "1.2 浮力", "source": "lesson.srt", "cards": [{
      "prompt": "浮力的方向是什么？", "answer": "竖直向上。",
      "first": 1, "last": 1, "quote": "浮力方向竖直向上"
    }]},
    {"section": "1.3 实验", "missing": "该节尚无字幕或转写"}
  ]
}
~~~

~~~powershell
python -X utf8 "$skillRoot/scripts/study_materials.py" cards cards.json --out revision
~~~

交付 knowledge.md。每张卡都附有原话和时间段或原始文本行号，缺材料的节保留在文档中。修正内容后重新导出到新目录，交付修订后的路径。
