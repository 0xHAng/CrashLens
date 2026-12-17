"""Run a directory of trusted CLI regression cases on macOS or Linux."""
import argparse
import html
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time
from collections import Counter

FATAL = {signal.SIGSEGV, signal.SIGABRT, signal.SIGBUS, signal.SIGILL,
         signal.SIGFPE, signal.SIGTRAP}


def classify(rc, err, timed_out, python):
    if timed_out:
        return "TIMEOUT", "Time limit exceeded"
    if rc < 0:
        try:
            name = signal.Signals(-rc).name
        except ValueError:
            name = f"Signal {-rc}"
        return ("CRASH" if -rc in FATAL else "SIGNAL"), name
    if rc == 0:
        return "PASS", ""
    if python and "Traceback (most recent call last):" in err:
        return "CRASH", err.strip().splitlines()[-1]
    return "EXIT", f"Exit code {rc}"


def tail(stream):
    size = stream.tell()
    stream.seek(max(0, size - 16384))
    return ("[truncated]\n" if size > 16384 else "") + stream.read().decode(errors="replace")


def run(root, entry, data, limit):
    python = entry.suffix == ".py"
    cmd = [sys.executable, "-B", str(entry)] if python else [str(entry)]
    start = time.monotonic()
    timed_out = False
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(cmd, cwd=root, stdin=subprocess.PIPE, stdout=out,
                                stderr=err, start_new_session=True)
        try:
            proc.communicate(data, timeout=limit)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
        stdout, stderr = tail(out), tail(err)
    status, detail = classify(proc.returncode, stderr, timed_out, python)
    return dict(status=status, detail=detail, returncode=proc.returncode,
                ms=round(1000 * (time.monotonic() - start)), stdout=stdout, stderr=stderr)


def report(folder, result):
    (folder / "report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    esc = html.escape
    body = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CrashLens · 测试报告</title><style>
body{max-width:900px;margin:5vh auto;padding:0 5%;background:#f3f6fa;color:#162b45;
font:16px/1.65 system-ui}h1{letter-spacing:-1px}details{background:white;padding:18px;
margin:12px 0;border-radius:12px}summary{cursor:pointer;overflow-wrap:anywhere}
b{color:#995300}.CRASH{color:#be2545}.PASS{color:#00725b}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#132840;color:#edf6ff;padding:14px}
small{color:#526782}a{color:#14569e}</style><h1>CrashLens · 测试报告</h1>"""
    body += f"<p>{esc(result['target'])} / {esc(result['entry'])}</p>"
    body += f"<h2>{len(result['cases'])} 个用例 · {result['counts'].get('CRASH',0)} 次崩溃 · {result['groups']} 组崩溃特征</h2>"
    for row in result["cases"]:
        status = row["status"]
        opened = "" if status == "PASS" else " open"
        body += f"""<details{opened}><summary><b class="{status}">{status} {row['group']}</b>
        &nbsp; {esc(row['name'])} &nbsp; <small>{row['ms']} ms · 返回值 {row['returncode']}</small>
        <br>{esc(row['detail'])}</summary><a href="{row['input']}">查看原始输入</a>"""
        for key in ("stdout", "stderr"):
            if row[key]:
                body += f"<pre>{key}\n{esc(row[key])}</pre>"
        body += "</details>"
    (folder / "index.html").write_text(body + "</html>", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--entry", help="relative program path")
    parser.add_argument("--cases", type=Path)
    parser.add_argument("--timeout", type=float, default=2)
    parser.add_argument("--out", type=Path, default=Path("reports"))
    args = parser.parse_args()
    root = args.directory.resolve()
    if not root.is_dir() or not 0 < args.timeout <= 86400:
        parser.error("Expected a directory and timeout in (0, 86400].")
    names = [args.entry] if args.entry else ["main.py", "main", "run"]
    entry = next((root / n for n in names if (root / n).is_file()), None)
    if not entry or root not in entry.resolve().parents:
        parser.error("No valid entry in directory. Specify --entry.")
    cases = args.cases or root / "cases"
    paths = sorted(p for p in cases.glob("*") if p.is_file() and not p.name.startswith("."))
    if not paths and (args.cases or cases.exists()):
        parser.error("Empty or invalid cases directory.")
    args.out.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="run-", dir=args.out))
    rows, groups = [], {}
    print(f"CrashLens  /  {root.name}  /  {entry.name}")
    for i, path in enumerate(paths or [None], 1):
        data = path.read_bytes() if path else b""
        name = path.name if path else "empty stdin"
        saved = f"input-{i:03}.txt"
        (folder / saved).write_bytes(data)
        row = run(root, entry, data, args.timeout)
        row.update(name=name, input=saved, group="")
        if row["status"] == "CRASH":
            frames = re.findall(r'File "([^"]+)", line (\d+)', row["stderr"])
            key = (row["detail"].split(":")[0], tuple(frames[-1:]))
            row["group"] = groups.setdefault(key, f"#{len(groups)+1}")
        rows.append(row)
        print(f"{row['status']:8} {name!r:22} {row['group']} {ascii(row['detail'])[1:-1]}", flush=True)
    counts = dict(Counter(r["status"] for r in rows))
    report(folder, dict(target=root.name, entry=str(entry.relative_to(root)),
                        timeout=args.timeout, counts=counts, groups=len(groups), cases=rows))
    print(f"\n{len(rows)} cases | {counts.get('PASS',0)} passed | {counts.get('CRASH',0)} crashes | {len(groups)} crash groups")
    print("Report:", folder / "index.html")
    return int(counts.get("PASS", 0) != len(rows))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print(f"Cannot run: {exc}", file=sys.stderr)
        sys.exit(2)
