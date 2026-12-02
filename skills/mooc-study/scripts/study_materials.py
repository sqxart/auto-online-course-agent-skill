"""Export a reviewed question bank or a set of source-checked revision cards."""
import argparse
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from subtitle_evidence import EvidenceError, describe_span, load_corpus


UNPUBLISHED_KEY = re.compile(
    r"(?:(?:本题|该题|老师|教师|系统|平台)?(?:暂未|暂不|尚未|仍未|未|不)"
    r"(?:公开|公布|显示|展示|开放|提供|发布|设置|可见|可查看)(?:本题)?(?:标准答案|正确答案|答案)?"
    r"|暂无(?:标准答案|正确答案|答案)?|仅教师可见|(?:标准答案|正确答案|答案)?已隐藏)"
)


def read_json(path):
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"{path.name}: expected a JSON object")
    return value


def text_field(obj, key, required=False):
    if not isinstance(obj, dict):
        raise ValueError(f"Expected an object with {key}")
    value = obj.get(key)
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()):
        raise ValueError(f"Expected text for {key}")
    return value.strip()


def records(obj, key):
    value = obj.get(key)
    if not isinstance(value, list) or not value or not all(isinstance(item, dict) for item in value):
        raise ValueError(f"Expected a non-empty list of records in {key}")
    return value


def score_field(question, key):
    value = question.get(key)
    if value is not None and (type(value) not in (float, int) or not math.isfinite(value) or value < 0):
        raise ValueError(f"Invalid {key}")
    return value


def bank_question(question):
    stem = text_field(question, "stem", required=True)
    options = question.get("options", [])
    if not isinstance(options, list):
        raise ValueError(f"Invalid options for {stem}")
    options = [{"key": text_field(option, "key"), "text": text_field(option, "text", required=True)}
               for option in options]
    answer = text_field(question, "my_answer") or None
    printed = text_field(question, "correct") or None
    if printed and UNPUBLISHED_KEY.fullmatch(re.sub(r"[\s（）()【】。！!]", "", printed)):
        printed = None
    mark = text_field(question, "mark").split()
    score, maximum = score_field(question, "score"), score_field(question, "max_score")
    if maximum is not None and score is not None and score > maximum:
        raise ValueError(f"Score exceeds the per-question maximum for {stem}")
    verified = ("marking_dui" in mark or (maximum and score == maximum))
    if "marking_cuo" in mark or (score is not None and maximum and score < maximum):
        verified = False
    question_type = text_field(question, "qtype_text")
    # A full-credit essay is an accepted response, not a uniquely correct key.
    objective = any(label in question_type for label in ("单选", "多选", "判断"))
    derived = answer if verified and objective else None
    return {"stem": stem, "type": question_type, "options": options, "my_answer": answer,
            "score": score, "max_score": maximum, "correct": printed or derived,
            "correct_source": "page" if printed else ("graded_response" if derived else None)}


def export_bank(captures):
    course = None
    account = None
    sections = []
    seen = set()
    for path in captures:
        capture = read_json(path)
        if capture.get("kind") != "quiz-bank-capture" or capture.get("page") not in (
                "selectWorkQuestionYiPiYue", "graded-result"):
            raise ValueError(f"{path.name}: expected a completed, graded quiz result")
        fields = capture.get("fields") or {}
        if not isinstance(fields, dict) or capture.get("pagination_suspected") or fields.get("submit_button"):
            raise ValueError(f"{path.name}: unfinished or incomplete result")
        name = text_field(capture, "course", required=True)
        if course is not None and course != name:
            raise ValueError(f"{path.name}: course does not match {course}")
        course = name
        alias = text_field(capture, "account")
        if account and alias and alias != account:
            raise ValueError(f"{path.name}: account differs between captures")
        if alias:
            account = alias
        section = text_field(capture, "section", required=True)
        meta = capture.get("meta") or {}
        if not isinstance(meta, dict):
            raise ValueError(f"{path.name}: invalid meta")
        items = [bank_question(question) for question in records(capture, "questions")]
        count = meta.get("question_count")
        if count is not None and (type(count) is not int or count != len(items)):
            raise ValueError(f"{path.name}: incomplete question count")
        attempt = meta.get("attempt")
        if attempt is not None and (type(attempt) is not int or attempt < 1):
            raise ValueError(f"{path.name}: invalid attempt")
        # Multiple quizzes in a single section may have separate work IDs.
        quiz = text_field(capture, "work_id")
        identity = (section, quiz, attempt)
        if identity in seen:
            raise ValueError(f"{path.name}: duplicate section, quiz and attempt")
        seen.add(identity)
        sections.append({"section": section, "title": text_field(capture, "section_title"),
                         "quiz": quiz, "attempt": attempt, "questions": items})
    bank = {"kind": "quiz-bank", "course": course, "sections": sections}
    lines = [f"# {course} · 课程题库"]
    sources = {"page": "平台公布", "graded_response": "据本题批阅确认"}
    for section in sections:
        title = section["title"] or section["section"]
        attempt = section["attempt"]
        lines += ["", f"## {title}" + (f"（第 {attempt} 次作答）" if attempt else "")]
        for question in section["questions"]:
            lines += ["", f"### {question['stem']}", ""]
            for option in question["options"]:
                lines.append(f"- {option['key']} {option['text']}".strip())
            lines += ["", f"我的答案：{question['my_answer'] or '未显示'}"]
            if question["score"] is not None:
                lines += ["", f"本题得分：{question['score']}"]
            source = question["correct_source"]
            lines += ["", f"答案（{sources[source]}）：{question['correct']}" if source else "答案：待核实"]
    return {"bank.json": json.dumps(bank, ensure_ascii=False, indent=2) + "\n",
            "bank.md": "\n".join(lines) + "\n"}


def export_cards(plan_path):
    plan = read_json(plan_path)
    course = text_field(plan, "course", required=True)
    lines = [f"# {course} · 知识点与复习卡"]
    card_count = 0
    for section in records(plan, "sections"):
        title = text_field(section, "section", required=True)
        lines += ["", f"## {title}"]
        missing = text_field(section, "missing")
        if missing:
            if section.get("cards"):
                raise ValueError(f"{title}: missing material also has cards")
            lines += ["", f"待补材料：{missing}"]
            continue
        source = Path(text_field(section, "source", required=True))
        if source.suffix.lower() not in {".srt", ".vtt", ".txt"}:
            raise ValueError(f"{title}: expected local SRT, VTT or text")
        corpus = load_corpus(plan_path.parent / source)
        cues = corpus["cues"]
        for card in records(section, "cards"):
            prompt = text_field(card, "prompt", required=True)
            answer = text_field(card, "answer", required=True)
            quote = text_field(card, "quote", required=True)
            first, last = card.get("first"), card.get("last")
            if type(first) is not int or type(last) is not int or not 1 <= first <= last <= len(cues):
                raise ValueError(f"{title}: invalid source segment for {prompt}")
            selected = cues[first - 1:last]
            original = " ".join(cue["text"] for cue in selected)
            if "".join(quote.split()) not in "".join(original.split()):
                raise ValueError(f"{title}: quote does not occur in the cited segment for {prompt}")
            location = describe_span(selected[0], selected[-1])
            lines += ["", f"### {prompt}", "", answer, "", f"> {quote}", "",
                      f"出处：{source.name} · {location}"]
            card_count += 1
    if not card_count:
        raise ValueError("No source-backed cards available")
    return {"knowledge.md": "\n".join(lines) + "\n"}


def publish(target, files):
    """Publish a complete set together; an unchanged retry uses the existing set."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as scratch:
        ready = Path(scratch) / "ready"
        ready.mkdir()
        for name, body in files.items():
            (ready / name).write_bytes(body.encode("utf-8"))
        try:
            ready.rename(target)
        except OSError:
            if not target.is_dir():
                raise
            for name in files:
                current = target / name
                if not current.is_file() or current.read_bytes() != (ready / name).read_bytes():
                    raise ValueError(f"{target} contains a different export; use a new output directory")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    bank = commands.add_parser("bank", help="Export previously graded result captures")
    bank.add_argument("captures", nargs="+", type=Path)
    cards = commands.add_parser("cards", help="Build revision cards from a source-checked plan")
    cards.add_argument("plan", type=Path)
    for command in (bank, cards):
        command.add_argument("--out", type=Path, required=True, help="Directory for this export")
    args = parser.parse_args()
    try:
        files = export_bank(args.captures) if args.command == "bank" else export_cards(args.plan)
        publish(args.out, files)
    except (ValueError, OSError, EvidenceError) as error:
        parser.exit(2, f"{error}\n")
    print("\n".join(str(args.out / name) for name in files))


if __name__ == "__main__":
    main()
