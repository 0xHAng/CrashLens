"""Directory-based Android UI regression testing on a dedicated emulator."""
import argparse
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

SDK = Path(os.environ.get("ANDROID_HOME", Path.home() / "Library/Android/sdk"))


def tool(name):
    path = shutil.which(name)
    if path:
        return path
    options = sorted(SDK.glob("*/" + name)) + sorted(SDK.glob("build-tools/*/" + name))
    if not options:
        raise RuntimeError(f"Missing {name}. Check ANDROID_HOME or PATH.")
    return str(options[-1])


def command(*args, binary=False, timeout=25):
    result = subprocess.run(args, capture_output=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).decode(errors="replace")[-1000:])
    return result.stdout if binary else result.stdout.decode(errors="replace").strip()


def crash_for(log, package):
    # Split multi-process crash buffer before matching the application identity.
    for block in re.split(r"(?=^FATAL EXCEPTION:|^\*\*\* \*\*\* \*\*\*)", log, flags=re.M):
        if not block.startswith(("FATAL EXCEPTION:", "*** *** ***")):
            continue
        if re.search(r"(?:^Process: |>>> )" + re.escape(package) +
                     r"(?::[\w.]+)?(?:, PID:| <<<)", block, re.M):
            return block.strip()
    return ""


def action(step):
    if not isinstance(step, dict) or len(step) != 1:
        raise ValueError("Each step needs one action")
    key, value = next(iter(step.items()))
    if key in ("tap", "expect") and isinstance(value, str) and value:
        return key, value
    if key == "text" and isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9.]{1,80}", value):
        return key, value
    if key == "key" and value in ("BACK", "ENTER", "DEL"):
        return key, value
    if key == "swipe" and value in ("up", "down"):
        return key, value
    raise ValueError(f"Invalid step: {step}")


def locate(xml, package, label):
    root = ET.fromstring(xml[:xml.index("</hierarchy>") + 12])
    for node in root.iter("node"):
        if node.get("package") != package:
            continue
        if label.casefold() in [node.get(k, "").casefold() for k in ("text","resource-id","content-desc")]:
            x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
            return (x + right) // 2, (y + bottom) // 2
    raise ValueError(f"Control not found: {label}")


def report(folder, data):
    esc = html.escape
    (folder / "report.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    cards = "".join(f'<article><img src="{row["image"]}"><p>{esc(row["step"])}</p></article>'
                    for row in data["steps"])
    page = f"""<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>CrashLens Android</title>
<style>body{{margin:4% auto;padding:0 5%;max-width:1100px;color:#153b39;background:#f1f8f6;font:16px/1.6 system-ui}}
section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:16px}}
article{{background:white;border-radius:14px;padding:12px}}img{{width:100%;max-width:320px}}
pre{{padding:20px;background:#102c30;color:#e3f5f2;white-space:pre-wrap;overflow-wrap:anywhere;border-radius:12px}}
span{{color:#b73b31}}.PASS{{color:#007c65}}</style>
<b>CRASHLENS　/　ANDROID</b><h1><span class="{data['status']}">{data['status']}</span> · {esc(data['apk'])}</h1>
<p>{esc(data['package'])}　·　{esc(data['device'])}　·　{data['time']}</p>
<h2>检测结果</h2><pre>{esc(data['detail'] or '未观察到目标应用崩溃，已完成指定步骤。')}</pre>
<h2>界面与操作记录</h2><section>{cards}</section></html>"""
    (folder / "index.html").write_text(page, encoding="utf8")


def test(directory, output, serial=None, emit=print):
    files = list(directory.glob("*.apk"))
    if len(files) != 1:
        raise ValueError("Select a directory containing exactly one APK")
    apk = files[0]
    plan = directory / "steps.json"
    steps = json.loads(plan.read_text(encoding="utf8")) if plan.exists() else []
    if not isinstance(steps, list):
        raise ValueError("steps.json must be an array")
    actions = [action(step) for step in steps]
    info = command(tool("aapt"), "dump", "badging", apk)
    names = [re.search("^" + k + ": name='([A-Za-z0-9_.$]+)'", info, re.M)
             for k in ("package", "launchable-activity")]
    if not all(names):
        raise ValueError("APK has no supported launcher activity")
    package, activity = [m[1] for m in names]
    adb = tool("adb")
    available = re.findall(r"^(emulator-\d+)\s+device\b", command(adb, "devices"), re.M)
    if serial is None and len(available) == 1:
        serial = available[0]
    if serial not in available:
        raise ValueError("Select one running emulator with --serial emulator-5554")
    def device(*args, **kw):
        return command(adb, "-s", serial, *map(str, args), **kw)

    emit(f"Device  {serial}  /  Android {device('shell','getprop','ro.build.version.release')}")
    emit(f"Install  {apk.name}  /  {package}")
    if "Success" not in device("install", "-r", apk.resolve(), timeout=120):
        raise RuntimeError("Installation failed")
    output.mkdir(exist_ok=True, parents=True)
    folder = Path(tempfile.mkdtemp(prefix="android-", dir=output))
    data = dict(apk=apk.name, package=package, device=serial, steps=[], status="PASS",
                detail="", time=time.strftime("%Y-%m-%d %H:%M:%S"))
    def snapshot(label):
        name = f"step-{len(data['steps']):02}.png"
        (folder / name).write_bytes(device("exec-out", "screencap", "-p", binary=True))
        data["steps"].append(dict(step=label, image=name, time=time.strftime("%H:%M:%S")))

    start = device("shell", "date", "+%s.%3N")
    def crash():
        return crash_for(device("logcat", "-b", "crash", "-d", "-T", start, "-v", "raw"), package)

    try:
        emit("Launch  " + activity)
        launch = device("shell", "am", "start", "-S", "-W", "-n",
                        "'" + package + "/" + activity + "'")
        if "Status: ok" not in launch:
            raise RuntimeError(launch)
        time.sleep(1.2)
        snapshot("00  Launch")
        for i, (key, value) in enumerate(actions, 1):
            if crash():
                break
            label = f"{i:02}  {key.upper()}  {value}"
            data["last_action"] = label
            emit(label)
            if key in ("expect", "tap"):
                xml = device("exec-out", "uiautomator", "dump", "/dev/tty")
                x, y = locate(xml, package, value)
            if key == "expect":
                emit("    OK")
            else:
                focus = device("shell", "dumpsys", "window")
                if not any("mCurrentFocus=" in line and re.search(r"\s" + re.escape(package) + "/", line) for line in focus.splitlines()):
                    raise RuntimeError("Target has lost focus")
                if key == "tap":
                    device("shell", "input", "tap", x, y)
                elif key == "swipe":
                    width, height = map(int, re.findall(r"(\d+)x(\d+)", device("shell","wm","size"))[-1])
                    y = height // 4 if value == "down" else height * 3 // 4
                    device("shell", "input", "swipe", width//2, y, width//2, height-y, 400)
                else:
                    device("shell", "input", "keyevent" if key == "key" else "text", value)
            time.sleep(.65)
            snapshot(label)
        time.sleep(1)
        if not device("shell", "pidof", package, "||", "true"):
            data.update(status="EXIT", detail="Process exited without a matching crash.")
    except (ValueError, RuntimeError, ET.ParseError, subprocess.TimeoutExpired) as exc:
        data.update(status="FAILED", detail=data.get("last_action", "Launch") + ": " + str(exc))
    try:
        trace = crash()
    except (RuntimeError, subprocess.TimeoutExpired) as exc:
        trace = ""
        data.update(status="FAILED", detail=str(exc))
    if trace:
        data.update(status="CRASH", detail=trace)
        snapshot("Crash detected")
    report(folder, data)
    emit(data["status"] + "  " + data["detail"][:500])
    emit("Report  " + str(folder / "index.html"))
    return data["status"], folder


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("directory", type=Path)
    p.add_argument("--out", type=Path, default=Path("reports"))
    p.add_argument("--serial")
    args = p.parse_args()
    try:
        status, _ = test(args.directory, args.out, args.serial)
        sys.exit(int(status != "PASS"))
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as exc:
        p.error(str(exc))
