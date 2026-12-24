"""Checks, publishes and restores the dashboard. Usage: publish.py check|sync|restore|install|uninstall [--force]"""
import fcntl
import hashlib
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "sync"))
from engine import WorkbookError, build, read_aliases  # noqa: E402

INPUTS, STATE = ROOT / "inputs", ROOT / "state"
BUILD, HISTORY, STATUS = STATE / "build", STATE / "history", STATE / "status.json"
REPORT, CONFIG = ROOT / "Latest check report.txt", ROOT / "config.json"
LABEL = "com.heylido.cupcake-sync"
PLIST = Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"
LOG_NAME = re.compile(r"cupcakes?[ _-]*log\.xlsx", re.I)
KEEP_VERSIONS = 20


def notify(message):
    print(message)
    script = 'on run argv\ndisplay notification (item 1 of argv) with title "Cupcake dashboard 🧁"\nend run'
    subprocess.run(["osascript", "-e", script, message], capture_output=True)


def load_status():
    return json.loads(STATUS.read_text()) if STATUS.exists() else {}


def save_status(**changes):
    status = {**load_status(), **changes}
    temporary = STATUS.with_suffix(".tmp")
    temporary.write_text(json.dumps(status, indent=2, ensure_ascii=False))
    temporary.replace(STATUS)


def find_workbook():
    matches = [p for p in INPUTS.glob("*.xlsx") if LOG_NAME.fullmatch(p.name)] if INPUTS.exists() else []
    if not matches:
        raise WorkbookError("No file called 'Cupcake Log.xlsx' was found in the inputs folder.")
    if len(matches) > 1:
        raise WorkbookError("There are several cupcake logs in the inputs folder. Please keep only one: "
                            + ", ".join(sorted(p.name for p in matches)))
    return matches[0]


def read_stable(path):
    """Excel may still be writing: wait until two looks at the file agree."""
    for _ in range(15):
        before = path.stat()
        content = path.read_bytes()
        time.sleep(1)
        after = path.stat()
        if (before.st_mtime_ns, before.st_size) == (after.st_mtime_ns, after.st_size):
            return content
    raise WorkbookError("The Excel file is still being saved. It will be tried again shortly.")


def load_inputs():
    path = find_workbook()
    content, config_text = read_stable(path), CONFIG.read_text(encoding="utf-8")
    alias_file = INPUTS / "aliases.csv"
    alias_text = alias_file.read_text(encoding="utf-8-sig") if alias_file.exists() else ""
    digest = hashlib.sha256(b"\0".join([content, config_text.encode(), alias_text.encode()])).hexdigest()
    try:
        config = json.loads(config_text)
    except json.JSONDecodeError as error:
        raise WorkbookError(f"config.json has a typing mistake near line {error.lineno}.") from error
    return path, content, config, read_aliases(alias_text), digest


def write_report(path, issues, summary, headline):
    lines = ["CUPCAKE DASHBOARD CHECK", f"{datetime.now():%d %b %Y, %H:%M}", "", headline, ""]
    if summary:
        lines += [f"File: {path.name}", f"Rows counted: {summary['rows']}", f"Cupcakes counted: {summary['cupcakes']}", ""]
        lines += [f"  {c['name']} ({c['term']}): {c['hunters']} hunters, {c['total']} cupcakes" for c in summary["classes"]] + [""]
    for level, title in (("error", "NOT COUNTED, please fix in Excel"), ("warning", "PLEASE CHECK"), ("info", "FOR INFORMATION")):
        found = [message for kind, message in issues if kind == level]
        if found:
            lines += [f"{title} ({len(found)})"] + [f"  - {m}" for m in found] + [""]
    if not any(kind != "info" for kind, _ in issues) and summary:
        lines.append("No data problems found.")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def make_site(files, target=BUILD):
    """Static site: shared assets, one folder per class, and JSON holding public fields only."""
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(ROOT / "web", target, ignore=shutil.ignore_patterns(".DS_Store"))
    version = hashlib.sha256(b"".join(p.read_bytes() for p in sorted((ROOT / "web/assets").iterdir()) if p.is_file())).hexdigest()[:10]
    template = (ROOT / "web/index.html").read_text(encoding="utf-8").replace("{{version}}", version)
    (target / "index.html").write_text(template.replace("{{base}}", "./").replace("{{class}}", ""), encoding="utf-8")
    for name, data in files.items():
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for item in files["data/index.json"]["classes"]:
        folder = target / item["slug"]
        folder.mkdir()
        (folder / "index.html").write_text(template.replace("{{base}}", "../").replace("{{class}}", item["slug"]), encoding="utf-8")
    (target / ".nojekyll").touch()


def push_site(config):
    """Replaces the site branch with one fresh commit, so removed names do not linger in its history."""
    settings = config["publish"]
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"}
    owner = settings["repository"].split("/")[0]
    shutil.rmtree(BUILD / ".git", ignore_errors=True)
    commands = [
        ["init", "-q", "-b", settings["branch"]],
        ["add", "-A"],
        ["-c", f"user.name={owner}", "-c", f"user.email={owner}@users.noreply.github.com", "-c", "commit.gpgsign=false",
         "commit", "-q", "-m", "Update cupcake dashboard"],
        ["-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential",
         "push", "-q", "--force", f"https://github.com/{settings['repository']}.git", settings["branch"]],
    ]
    for command in commands:
        result = subprocess.run(["git", *command], cwd=BUILD, env=env, capture_output=True, text=True, timeout=120)
        if result.returncode:
            raise ConnectionError(result.stderr.strip()[-400:] or "git failed")


def snapshot(files):
    HISTORY.mkdir(parents=True, exist_ok=True)
    name = f"{datetime.now():%Y-%m-%d_%H%M%S_%f}.json"
    (HISTORY / name).write_text(json.dumps(files, ensure_ascii=False), encoding="utf-8")
    for old in sorted(HISTORY.glob("*.json"))[:-KEEP_VERSIONS]:
        old.unlink()
    return name


def sync(force=False):
    status, digest = load_status(), None
    try:
        path, content, config, aliases, digest = load_inputs()
        if digest == status.get("digest") and not status.get("lastError") and not force:
            return 0
        if digest == status.get("held") and not force:
            return 0  # a restore is active until the Excel file changes
        files, issues, summary = build(content, config, aliases)
        previous = {c["name"] for c in status.get("classes", [])}
        for name in sorted(previous - {c["name"] for c in summary["classes"]}):
            issues.append(("warning", f"{name} was on the dashboard before but is no longer in the Excel file."))
        make_site(files)
        push_site(config)
    except (WorkbookError, KeyError, UnicodeDecodeError) as error:
        message = str(error) if isinstance(error, WorkbookError) else f"A setting or file could not be read: {error}"
        write_report(None, [], None, f"NOT PUBLISHED: {message}\nStudents still see the last good version.")
        if message != status.get("lastError") or force:
            notify(f"Not published. {message}")
        save_status(lastError=message)
        return 1
    except (ConnectionError, subprocess.TimeoutExpired, OSError) as error:
        print(error)
        if status.get("lastError") != "offline":
            notify("Could not reach GitHub. It will try again automatically.")
        save_status(lastError="offline")
        return 1
    name = snapshot(files)
    save_status(digest=digest, held=None, lastError=None, current=name, classes=summary["classes"],
                lastPublished=datetime.now().astimezone().isoformat(timespec="seconds"))
    write_report(path, issues, summary, f"PUBLISHED to {config['publish']['url']}")
    problems = sum(kind != "info" for kind, _ in issues)
    notify(f"Published {summary['cupcakes']} cupcakes." + (f" {problems} rows or items to check in the report." if problems else " Students can refresh in about a minute."))
    return 0


def check():
    try:
        path, content, config, aliases, _ = load_inputs()
        files, issues, summary = build(content, config, aliases)
    except WorkbookError as error:
        write_report(None, [], None, f"PROBLEM: {error}")
        print(REPORT.read_text())
        return 1
    make_site(files, STATE / "preview")
    write_report(path, issues, summary, "CHECK ONLY: nothing was published.")
    print(REPORT.read_text())
    last = load_status().get("lastPublished")
    print(f"Last successful publish: {last or 'never'}")
    return 0


def restore():
    versions = sorted(p.name for p in HISTORY.glob("*.json"))
    current = load_status().get("current")
    earlier = [v for v in versions if current is None or v < current]
    if not earlier:
        print("There is no earlier version to restore.")
        return 1
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    files = json.loads((HISTORY / earlier[-1]).read_text(encoding="utf-8"))
    make_site(files)
    try:
        push_site(config)
    except (ConnectionError, subprocess.TimeoutExpired) as error:
        print(f"Could not reach GitHub, so nothing changed. {error}")
        return 1
    try:
        held = load_inputs()[4]
    except (WorkbookError, OSError):
        held = load_status().get("digest")
    save_status(current=earlier[-1], digest=None, held=held, classes=files["data/index.json"]["classes"], lastError=None)
    notify(f"Restored the version from {earlier[-1][:15].replace('_', ' ')}. Auto-sync resumes when you next save the Excel file.")
    return 0


def install():
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    watched = [INPUTS, CONFIG] + [p for p in INPUTS.glob("*.xlsx") if LOG_NAME.fullmatch(p.name)]
    PLIST.write_bytes(plistlib.dumps({
        "Label": LABEL,
        "ProgramArguments": [sys.executable, str(ROOT / "sync/publish.py"), "sync"],
        "WatchPaths": [str(p) for p in watched],
        "StartInterval": 600,  # retries after being offline or asleep
        "RunAtLoad": True,
        "ProcessType": "Background",
        "EnvironmentVariables": {"PYTHONDONTWRITEBYTECODE": "1", "LANG": "en_US.UTF-8"},
        "StandardOutPath": str(STATE / "sync.log"),
        "StandardErrorPath": str(STATE / "sync.log"),
    }))
    domain = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", f"{domain}/{LABEL}"], capture_output=True)
    time.sleep(1)
    result = subprocess.run(["launchctl", "bootstrap", domain, str(PLIST)], capture_output=True, text=True)
    print("Auto-sync is on." if result.returncode == 0 else f"Auto-sync could not start: {result.stderr}")
    return result.returncode


def uninstall():
    subprocess.run(["launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}"], capture_output=True)
    PLIST.unlink(missing_ok=True)
    print("Auto-sync is off. The dashboard stays online with its last data.")
    return 0


def main():
    STATE.mkdir(exist_ok=True)
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "install":
        return install()
    if command == "uninstall":
        return uninstall()
    with open(STATE / "lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if command == "sync":
            return sync(force="--force" in sys.argv)
        if command in ("check", "restore"):
            return {"check": check, "restore": restore}[command]()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
