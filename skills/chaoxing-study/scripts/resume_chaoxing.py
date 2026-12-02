"""Read an existing Chaoxing checkpoint and corresponding local evidence."""
import argparse
import hashlib
import json
import re
from pathlib import Path


def read_object(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected an object in {path.name}")
    return data


def fields(record, names):
    if not isinstance(record, dict):
        return {}
    return {k: record[k] for k in names if k in record
            and isinstance(record[k], (str, int, float, bool)) and "://" not in str(record[k])}


def in_run(root, name):
    if not isinstance(name, str) or Path(name).name != name or not name.endswith(".json"):
        raise ValueError("Expected a JSON filename in the selected run directory")
    path = (root / name).resolve()
    if path.parent != root or not path.is_file():
        raise ValueError(f"Missing local evidence: {name}")
    return path


def counts(progress):
    if "completed_points" in progress and "total_points" in progress:
        completed, total = progress["completed_points"], progress["total_points"]
    else:
        end = progress.get("catalog_verified")
        ratio = re.fullmatch(r"(\d+)\s*/\s*(\d+)", str(end))
        if ratio:
            completed, total = map(int, ratio.groups())
        else:
            start = re.fullmatch(r"\d+\s*/\s*(\d+)", str(progress.get("catalog_start")))
            if type(end) is not int or not start:
                return None
            completed, total = end, int(start[1])
    if type(completed) is not int or type(total) is not int or not 0 <= completed <= total or total == 0:
        return None
    return {"completed": completed, "total": total}


def reviewed(root, section):
    if not re.fullmatch(r"\d+(?:\.\d+)+", section):
        raise ValueError("Expected a numerical section such as 1.1")
    path = in_run(root, "node-receipt-" + section.replace(".", "-") + ".json")
    row = read_object(path)
    if str(row.get("section") or row.get("node")) != section:
        raise ValueError("Section in the receipt differs from the requested section")
    submission = row.get("submission") or {}
    result = row.get("result") or {}
    if not isinstance(submission, dict) or not isinstance(result, dict):
        raise ValueError("Unrecognised receipt")
    if submission.get("confirmed") is True and (result.get("page") == "selectWorkQuestionYiPiYue"
                                                or (row.get("platform_verdict") or {}).get("quiz_task_point")):
        score = result.get("score", submission.get("score"))
    elif isinstance(row.get("submit_confirmation"), str) and "成绩" in row["submit_confirmation"]:
        score = (row.get("quiz") or {}).get("score")
    else:
        raise ValueError("No recorded graded result for this section")
    if isinstance(score, bool) or not re.fullmatch(r"\d+(?:\.\d+)?", str(score)):
        raise ValueError("Receipt contains no readable grade")
    return {"file": path.name, "section": section, "score": float(score),
            "attempts": submission.get("attempts", submission.get("attempts_used"))}


def catalog_node(root, inventory, course, current):
    """Only match a saved chapter if it belongs to the selected course and node."""
    path = in_run(root, inventory["file"])
    data = read_object(path)
    if not data.get("course_key") or data["course_key"] != course:
        return {"file": path.name, "match": "course-unverified"}
    target = str(current.get("section", ""))
    kid = current.get("kid", current.get("chapter_id"))
    candidates = [row for row in data.get("nodes", []) if isinstance(row, dict)
                  and str(row.get("section", "")) == target and target
                  and (kid is None or str(row.get("kid", "")) == str(kid))]
    if len(candidates) != 1:
        return {"file": path.name, "match": "unresolved"}
    return {"file": path.name, "captured_at": data.get("captured_at"), "match": "saved-node",
            "node": fields(candidates[0], ("section", "kid", "pending"))}


def inspect_checkpoint(path, confirm_chaoxing=False, review_section=None):
    path = (path / "state.json" if path.is_dir() else path).resolve()
    if path.name != "state.json":
        raise ValueError("Select the original run directory or its state.json")
    state = read_object(path)
    platform = state.get("platform")
    if platform not in ("chaoxing", "学习通"):
        if platform or not confirm_chaoxing or not state.get("course_key"):
            raise ValueError("Not an identified Chaoxing checkpoint")
    root = path.parent
    current = state.get("current") or {}
    if not isinstance(current, dict):
        raise ValueError("Unrecognised current node")
    course = current.get("course_key") or state.get("course_key") or current.get("course") or state.get("course")
    position = fields(current, ("section", "node", "kid", "chapter_id", "chapterId", "t", "currentTime",
                                "state", "status", "video_state", "quiz"))
    if "section" not in position and state.get("section") is not None:
        position["section"] = state["section"]
    attempt = state.get("active_attempt")
    if isinstance(attempt, dict):
        attempt = fields(attempt, ("attempt_id", "id", "status", "section", "started", "deadline", "remaining_seconds"))
    elif attempt is not None:
        attempt = {"recorded": True}
    pause = state.get("pause_reason") or state.get("pauseReason") or state.get("paused")
    if not pause and (state.get("goal_status") == "paused" or state.get("phase") == "stopped-by-user"):
        pause = state.get("phase") or "paused"
    progress = counts(state.get("progress") or {})
    if pause:
        action = "preserve-pause"
    elif attempt is not None:
        action = "inspect-original-attempt"
    elif state.get("done") is True or (progress and progress["completed"] == progress["total"]):
        action = "verify-recorded-completion"
    else:
        action = "verify-course-node-and-attempt"
    alias = str(state.get("account_alias") or "")
    # Some legacy aliases contain a phone number. Keep cross-file matching local and pseudonymous.
    account_ref = hashlib.sha256(alias.encode()).hexdigest()[:16] if alias else None
    report = {"evidence": "local-record", "live_verified": False, "checkpoint": str(path),
              "course": course, "account_ref": account_ref,
              "task": state.get("task_id"), "position": position, "progress": progress,
              "recorded_authorization": fields(state.get("authorization"), ("read", "play", "answer", "submit",
                  "retake", "scope", "submit_scope", "read_completed_review", "completed_video_replay")),
              "attempt_recorded_field": "active_attempt" in state, "active_attempt": attempt,
              "pause": pause or None, "next_read": action}
    report.update(fields(state, ("next_action", "updated_at", "updated_date")))
    # A completed quiz review and the most recently paused video may be in different sections.
    last_video = state.get("last_video")
    if isinstance(last_video, dict):
        playback = fields(last_video, ("section", "time", "duration", "paused", "muted", "rate"))
        playback.update(fields(last_video.get("media_key"), ("chapter_id", "object_id")))
        if playback:
            report["last_video"] = playback
    inventory = state.get("pending_inventory")
    if not pause and action == "verify-course-node-and-attempt" and isinstance(inventory, dict) and inventory.get("file"):
        report["saved_directory"] = catalog_node(root, inventory, course, current)
    if review_section:
        report["graded_receipt"] = reviewed(root, review_section)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path, help="Original run directory or state.json")
    parser.add_argument("--confirm-chaoxing", action="store_true", help="For verified, unlabelled legacy snapshots")
    parser.add_argument("--review-section", help="Read this chapter's saved grading receipt, e.g. 1.1")
    args = parser.parse_args()
    try:
        print(json.dumps(inspect_checkpoint(args.checkpoint, args.confirm_chaoxing, args.review_section),
                         ensure_ascii=False, indent=2))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
