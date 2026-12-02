"""Inspect an original MOOC/SPOC checkpoint or verify its catalogue using the original runner."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import parse_qs, urlsplit


def read_json(file):
    return json.loads(file.read_text(encoding="utf-8-sig"))


def roots():
    home = Path.home()
    workspace = home / ".zcode" / "workspace" / "default"
    local_app = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
    archived = Path(os.environ.get("COURSE_RUNNER_ARCHIVE", local_app / "CourseSkills" / "archive"))
    candidates = [workspace / "mooc-agent-skill", workspace / "auto-online-course-agent-skill",
                  archived / "zcode" / "auto-online-course", home / ".config" / "mimocode" / "skills" / "auto-online-course"]
    if os.environ.get("MOOC_RUNNER_ROOT"):
        candidates.insert(0, Path(os.environ["MOOC_RUNNER_ROOT"]))
    found = []
    for path in dict.fromkeys(p.resolve() for p in candidates):
        if (path / "courses").is_dir():
            keys = sorted(p.parent.name for p in (path / "runs").glob("*/state.json")
                          if (path / "courses" / (p.parent.name + ".json")).is_file())
            found.append({"root": str(path), "course_keys_with_checkpoints": keys})
    return found


def recorded_later(before, after):
    try:
        return datetime.fromisoformat(after.replace("Z", "+00:00")) > datetime.fromisoformat(before.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return False


def binding(config):
    url = urlsplit(config["courseUrl"])
    route = re.fullmatch(r"/(?:(spoc|mooc)/)?learn/([A-Za-z0-9_-]+)/?(?:content/?)?", url.path)
    if (config.get("platform") != "icourse163" or url.scheme != "https"
            or url.hostname not in ("www.icourse163.org", "icourse163.org") or not route):
        raise ValueError("需要中国大学 MOOC 或校内 SPOC 的原课程学习入口。")
    term_id = parse_qs(url.query).get("tid", [""])[0]
    return ("spoc" if route[1] == "spoc" else "mooc", route[2], term_id or str(config.get("term", "")))


def matrix(state):
    rows = state.get("matrix")
    if rows is None:
        return {}
    if not isinstance(rows, list):
        raise ValueError("原课程目录格式不受支持。")
    result = {}
    for row in rows:
        key = str(row.get("cid") or "")
        if not key or key in result or type(row.get("learned")) is not bool:
            raise ValueError("目录缺少可核对的唯一课件标识或完成标记。")
        result[key] = row["learned"]
    return result


def pause_reason(state):
    for key in ("frozen", "user_paused", "paused_by_user"):
        if state.get(key) is True:
            return key
    for key in ("pauseReason", "pause_reason", "paused", "phase", "goal_status", "status"):
        value = state.get(key)
        if key in ("phase", "goal_status", "status") and str(value).lower() not in (
                "paused", "frozen", "stopped", "stopped-by-user", "user-paused", "suspended"):
            continue
        if value and value != "done":
            return value
    return None


def record(root, key):
    if not re.fullmatch(r"[\w.-]+", key) or key in (".", ".."):
        raise ValueError("课程键应为原 courses 目录中的单个配置文件名（去掉 .json）。")
    config_path = root / "courses" / f"{key}.json"
    run_dir = root / "runs" / key
    config = read_json(config_path)
    kind = binding(config)
    state = read_json(run_dir / "state.json")
    if state.get("course") != config.get("name") or not config.get("name"):
        raise ValueError("配置与断点课程名称不一致。")
    runner = root / "platforms" / "icourse163" / ("runner-spoc.mjs" if kind[0] == "spoc" else "runner.mjs")
    return config, state, kind, run_dir, runner


def summarize(root, key):
    config, state, kind, run, runner = record(root, key)
    rows = matrix(state)
    summary = {"course_key": key, "course_title": config["name"], "course_route": kind[0],
               "saved_at": state.get("updatedAt"), "completed": sum(rows.values()), "total": len(rows),
               "coursework_complete": bool(rows) and all(rows.values()),
               "pause": pause_reason(state),
               "evidence": "historical", "course_config": str(root / "courses" / f"{key}.json"),
               "checkpoint": str(run / "state.json"), "runner": str(runner) if runner.is_file() else None,
               "assessment_records": [], "same_term_later": []}
    if state.get("active_attempt"):
        summary["original_attempt_recorded"] = True
    for file in sorted(run.glob("quiz-*-fill-result.json")):
        receipt = read_json(file)
        submit = receipt.get("submit") or {}
        result_url = str(submit.get("url") or "") if isinstance(submit, dict) else ""
        page = str(submit.get("text") or "") if isinstance(submit, dict) else ""
        observed = "quizscore" in result_url or bool(re.search(r"提交成功|本次作答已提交", page))
        summary["assessment_records"].append({"file": file.name, "at": receipt.get("at"),
                                               "submission_evidence": observed})
    recon = run / "assessment-recon.json"
    if recon.is_file():
        attempts = read_json(recon)
        value = attempts.get("inProgress")
        if isinstance(value, list):
            summary["attempt_snapshot"] = {"at": attempts.get("at"), "in_progress_count": len(value),
                                           "record": str(recon)}
    for other in (root / "runs").glob("*/state.json"):
        other_key = other.parent.name
        if other_key == key or not (root / "courses" / f"{other_key}.json").is_file():
            continue
        try:
            _, later, other_kind, _, _ = record(root, other_key)
            newer = matrix(later)
            if (kind == other_kind and kind[2] and rows and rows.keys() <= newer.keys()
                    and recorded_later(state.get("updatedAt"), later.get("updatedAt"))):
                summary["same_term_later"].append({"course_key": other_key, "at": later["updatedAt"],
                                                  "completed": sum(newer.values()), "total": len(newer)})
        except (OSError, KeyError, ValueError):
            continue
    return summary


def compare_checkpoint(root, key, checkpoint):
    """Relate a legacy standalone snapshot to the selected course without rewriting either."""
    config, selected, kind, _, _ = record(root, key)
    earlier = read_json(checkpoint)
    name = earlier.get("course")
    if isinstance(name, str) and name.startswith("https://"):
        matching_identity = binding(dict(config, courseUrl=name)) == kind
    else:
        matching_identity = name == config["name"] if name else None
    if matching_identity is False:
        raise ValueError("独立快照记录的课程与所选原课程不匹配。")
    old, current = matrix(earlier), matrix(selected)
    if not old or not old.keys() <= current.keys():
        raise ValueError("原课件标识不能全部对应；保留快照，重新核对课程。")
    return {"evidence": "historical", "snapshot": str(checkpoint), "course_key": key,
            "matched_units": len(old), "completed_then": sum(old.values()),
            "completed_in_selected_checkpoint": sum(current[k] for k in old),
            "explicit_course_identity_match": matching_identity,
            "assessment_fields": list(earlier["assessments"]) if isinstance(earlier.get("assessments"), dict) else []}


def log_markers(path):
    """Read only the runner's established profile binding and optional numeric account marker."""
    profiles, users = set(), set()
    if path.is_file():
        with path.open(encoding="utf-8-sig", errors="replace") as stream:
            for line in stream:
                match = re.search(r"\bprofile=(.+?)(?:\s+(?:runDir|runDir=|course=).*)?$", line.rstrip())
                if match:
                    profiles.add(Path(match[1].strip()).resolve())
                match = re.search(r"\bsession valid userId=(\d+)\b", line)
                if match:
                    users.add(match[1])
    return profiles, users


def guard_writing_runner(runner, output, source):
    """Guard the recognised SPOC runner's own signed-in branch before it opens coursework."""
    login = "log('session valid userId=' + await page.evaluate(() => window.webUser.id));"
    imports = {"import { chromium } from 'playwright-core';":
               "import { createRequire } from 'node:module';\nconst {chromium} = createRequire("
               + json.dumps(runner.as_uri()) + ")('playwright-core');",
               "'./official-seek.mjs'": json.dumps((runner.parent / "official-seek.mjs").as_uri())}
    if runner.name != "runner-spoc.mjs" or source.count(login) != 1 or any(source.count(s) != 1 for s in imports):
        raise ValueError("此原 Runner 无可绑定账号的登录分支；在显示原账号的宿主页面继续本次任务。")
    code = source.replace(login, """
  const currentOwner = String(await page.evaluate(() => window.webUser.id));
  if (currentOwner !== process.env.MOOC_EXPECTED_ACCOUNT) {
    state.paused = 'account-mismatch'; saveState(); await ctx.close(); return;
  }
  log('session valid userId=' + currentOwner);
""")
    for original, replacement in imports.items():
        code = code.replace(original, replacement)
    path = output / "coursework-runner.mjs"
    path.write_text(code, encoding="utf-8")
    return path


def run_legacy(root, key, profile, output, scan_only):
    config, state, kind, old_run, runner = record(root, key)
    known = matrix(state)
    if not known or not runner.is_file() or not profile.is_dir():
        raise ValueError("需原课件矩阵、对应的原 Runner 和已登录的专用浏览器目录。")
    profiles, old_users = log_markers(old_run / "runner.log")
    if len(profiles) != 1 or profile.resolve() not in profiles or len(old_users) > 1:
        raise ValueError("原运行日志无法将本次 profile 唯一绑定到该课程；请用宿主已登录页面核对账号及学期。")
    source = runner.read_text(encoding="utf-8-sig")
    if "process.argv.includes('--scan-only')" not in source or "process.env.MOOC_RUN_DIR" not in source:
        raise ValueError("这份旧 Runner 没有隔离输出的目录扫描入口。请用宿主课程目录核验。")
    output = output.resolve()
    if output == root or root in output.parents or output == profile or profile in output.parents:
        raise ValueError("请在原课程资料和 profile 之外提供新的私有扫描目录。")
    node = shutil.which("node")
    if not node:
        raise ValueError("原 Runner 需要可用的 Node.js。")
    output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ)
    for name in ("MOOC_PHONE", "COURSE_JSON", "MOOC_RUN_DIR", "MOOC_PROFILE_DIR", "MOOC_EXPECTED_ACCOUNT", "MOOC_VIDEO_POLICY"):
        env.pop(name, None)
    env.update(MOOC_PROFILE_DIR=str(profile.resolve()), MOOC_RUN_DIR=str(output))
    if not scan_only:
        if len(old_users) != 1:
            raise ValueError("原记录未绑定唯一账号，不启动完整 Runner。")
        runner = guard_writing_runner(runner, output, source)
        env["MOOC_EXPECTED_ACCOUNT"] = next(iter(old_users))
        env["MOOC_VIDEO_POLICY"] = (config.get("settings") or {}).get("videoPolicy") or "seek-first"
    command = [node, str(runner), "--course", str(root / "courses" / f"{key}.json")]
    if scan_only:
        command.append("--scan-only")
    proc = subprocess.run(command,
                          env=env, cwd=output, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    fresh_file = output / "state.json"
    if proc.returncode or not fresh_file.is_file():
        raise ValueError("原 Runner 未返回目录。核对浏览器是否已被占用、运行依赖及已登录会话。")
    fresh = read_json(fresh_file)
    new = matrix(fresh)
    stopped = fresh.get("pauseReason") or fresh.get("paused")
    if stopped not in (None, False, "done") or not new:
        raise ValueError(f"扫描未取得有效目录（{stopped or 'empty'}）；保留原断点，需在宿主中核验登录或平台提示。")
    _, live_users = log_markers(output / "runner.log")
    if old_users and old_users != live_users:
        raise ValueError("运行回执的账号匹配失败；此目录不能用来继续原任务。")
    if fresh.get("course") != config["name"] or not known.keys() & new.keys():
        raise ValueError("新目录与断点没有可核验的同一门课件，需核对学期与账号。")
    return {"course": config["name"], "route": kind[0],
            "evidence": "live-catalogue" if scan_only else "coursework-run",
            "completed": sum(new.values()), "total": len(new), "common_units": len(known.keys() & new.keys()),
            "new_units": len(new.keys() - known.keys()), "removed_units": len(known.keys() - new.keys()),
            "old_completed": sum(known.values()), "old_total": len(known),
            "profile_matched": True, "account_marker_matched": bool(old_users),
            "scan_receipt": str(fresh_file)}


def resume(root, key, profile, out, full_coursework=False):
    """Resume coursework only, after the actual platform catalogue has been reconciled."""
    if out.exists():
        raise ValueError("续跑需要一个新的任务目录。")
    saved = summarize(root, key)
    if saved["pause"]:
        return {"action": "preserve-pause", "checkpoint": saved}
    if saved.get("original_attempt_recorded") or saved.get("attempt_snapshot", {}).get("in_progress_count"):
        return {"action": "inspect-original-attempt", "checkpoint": saved}
    checked = run_legacy(root, key, profile, out / "catalogue", True)
    if checked["completed"] == checked["total"]:
        return {"action": "already-complete", "catalogue": checked}
    if not full_coursework:
        return {"action": "catalogue-restored", "catalogue": checked}
    if not checked["account_marker_matched"] or checked["removed_units"]:
        return {"action": "verify-and-continue-in-current-host", "catalogue": checked}
    executed = run_legacy(root, key, profile, out / "coursework", False)
    return {"action": "resumed-coursework", "run": executed,
            "catalogue": run_legacy(root, key, profile, out / "verified", True)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("roots", "list", "inspect", "scan", "resume"))
    parser.add_argument("root", type=Path, nargs="?", help="Selected original runner workspace or its intact archive")
    parser.add_argument("course", nargs="?", help="Original course configuration basename")
    parser.add_argument("--profile", type=Path, help="Existing dedicated profile bound in the original runner log")
    parser.add_argument("--out", type=Path, help="New private scan directory outside the original runner")
    parser.add_argument("--checkpoint", type=Path, help="Optional standalone legacy state.json to inspect")
    parser.add_argument("--execute-configured-coursework", action="store_true",
                        help="User authorised the entire coursework scope of this original configuration")
    args = parser.parse_args()
    if args.action == "roots":
        print(json.dumps(roots(), ensure_ascii=False, indent=2))
        return
    if not args.root:
        parser.error("指定原运行根，或用 roots 查看本机可选来源。")
    root = args.root.resolve()
    try:
        if not (root / "courses").is_dir():
            raise ValueError("未找到原运行根的 courses 目录；选择原工作区或保留目录结构的运行档案。")
        if args.checkpoint and args.action != "inspect":
            raise ValueError("--checkpoint 只用于核对旧独立快照；执行时使用已绑定的原课程。")
        if args.execute_configured_coursework and args.action != "resume":
            raise ValueError("--execute-configured-coursework 只适用于已获相应授权的 resume。")
        if args.action == "list":
            result = []
            for f in sorted((root / "runs").glob("*/state.json")):
                if (root / "courses" / (f.parent.name + ".json")).is_file():
                    result.append(summarize(root, f.parent.name))
        elif not args.course:
            raise ValueError("请指定原课程键。")
        elif args.action == "inspect":
            result = summarize(root, args.course)
            if args.checkpoint:
                result["standalone"] = compare_checkpoint(root, args.course, args.checkpoint)
        elif args.profile and args.out:
            profile = args.profile.resolve()
            result = (resume(root, args.course, profile, args.out, args.execute_configured_coursework) if args.action == "resume"
                      else run_legacy(root, args.course, profile, args.out, True))
        else:
            raise ValueError("现场核验需要 --profile 和 --out。")
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
