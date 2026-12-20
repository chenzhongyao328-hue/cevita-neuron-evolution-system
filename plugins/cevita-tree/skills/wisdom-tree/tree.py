"""Cevita Wisdom Tree 0.7.1. Local, project-scoped, standard library only."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from contextlib import closing
from datetime import datetime, timezone

VERSION = "0.7.1"
ROLES = {
    "general": ([1, 2, 10], "核对最新决定、偏好和未解决的纠正。", "Check the latest decision, preferences and unresolved corrections."),
    "sales": ([7, 1, 5], "核对报价版本、币种、有效期和下一次跟进日期。", "Check quote version, currency, expiry and next follow-up date."),
    "teacher": ([3, 4, 6], "查找上次易错点，设计一道检验理解的新题。", "Find a previous misconception and test it with a new question."),
    "designer": ([2, 6, 5], "对照已确认的视觉规范，复查最小屏幕上的可读性。", "Check the approved style and readability on the smallest screen."),
    "developer": ([8, 10, 9], "重现旧问题，运行回归测试，确认回退办法。", "Reproduce the issue, run the regression test and check rollback."),
    "manager": ([7, 1, 9], "找出未决事项，核对负责人、截止日和审批范围。", "Identify open decisions, owners, deadlines and approval scope."),
    "research": ([3, 4, 10], "核对资料日期，标明相互矛盾的证据。", "Check publication dates and flag conflicting evidence."),
}

def clean(value):
    value = value.strip()
    if not value or len(value) > 600 or re.search(r"[\x00-\x1f]|-----BEGIN .*PRIVATE KEY|[\w.+-]+@[\w.-]+\.\w+|(?:password|api[_ -]?key|token|密码|密钥)\s*[:=：]|\b(?:sk-|ghp_|github_pat_)[\w-]{8,}", value, re.I):
        raise ValueError("Use a short, non-sensitive, single-line summary.")
    return value

def parser():
    p = argparse.ArgumentParser()
    p.add_argument("--version", action="version", version=VERSION)
    sub = p.add_subparsers(dest="op", required=True)
    for op in ("save", "plan", "verify", "tree", "forget"):
        q = sub.add_parser(op)
        q.add_argument("project", type=clean)
        if op in ("save", "verify", "forget"):
            q.add_argument("key", type=clean)
        if op == "save":
            q.add_argument("text", type=clean)
            q.add_argument("--source", required=True, type=clean)
            q.add_argument("--branch", type=int, choices=range(1, 11), default=1)
            q.add_argument("--check", action="store_true")
        if op in ("verify", "forget"):
            q.add_argument("revision", type=int)
        if op == "verify":
            q.add_argument("result", choices=["pass", "fail"])
            q.add_argument("evidence", type=clean)
        if op == "plan":
            q.add_argument("--role", choices=ROLES, default="general")
            q.add_argument("--task", type=clean, default=None)
            q.add_argument("--all", action="store_true", help="Include older notes from this project")
    return p

def run(a, root):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    with closing(sqlite3.connect(root / "memory.sqlite", timeout=8)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS entries(
            project TEXT, key TEXT, revision INTEGER, branch INTEGER, text TEXT, source TEXT,
            status TEXT, evidence TEXT, updated TEXT, PRIMARY KEY(project,key))""")
        db.execute("CREATE TABLE IF NOT EXISTS revisions(id INTEGER PRIMARY KEY AUTOINCREMENT)")
        if a.op in ("save", "verify", "forget"):
            db.execute("BEGIN IMMEDIATE")
            identity = (a.project, a.key)
            old = db.execute("SELECT * FROM entries WHERE project=? AND key=?", identity).fetchone()
            if a.op == "save":
                check = a.check or a.branch == 10
                if old and (old["text"], old["source"], old["branch"], old["status"] != "note") == (a.text, a.source, a.branch, check):
                    return {"unchanged": True, "revision": old["revision"]}
                if old and old["status"] != "note" and not check:
                    raise ValueError("Keep --check when revising a check.")
                rev = db.execute("INSERT INTO revisions DEFAULT VALUES").lastrowid
                db.execute("INSERT OR REPLACE INTO entries VALUES(?,?,?,?,?,?,?,?,?)",
                           (*identity, rev, a.branch, a.text, a.source, "pending" if check else "note", "", now))
                return {"revision": rev, "superseded": old["revision"] if old else None}
            if not old or old["revision"] != a.revision:
                raise ValueError("Missing or outdated revision. Run plan again.")
            if a.op == "forget":
                db.execute("DELETE FROM entries WHERE project=? AND key=?", identity)
                return {"removed": True}
            if old["status"] == "note":
                raise ValueError("Only checks accept evidence.")
            db.execute("UPDATE entries SET status=?,evidence=?,updated=? WHERE project=? AND key=?",
                       (a.result, a.evidence, now, *identity))
            return {"status": a.result, "revision": a.revision}
        rows = [dict(r) for r in db.execute("SELECT * FROM entries WHERE project=? ORDER BY updated DESC", (a.project,))]
        if a.op == "tree":
            counts = [[sum(r["branch"] == n and r["status"] == state for r in rows)
                       for state in ("note", "pending", "fail", "pass")] for n in range(1, 11)]
            path = root / (hashlib.sha256(a.project.encode()).hexdigest()[:20] + ".html")
            html = Path(__file__).with_name("Wisdom-Tree.html").read_text(encoding="utf-8")
            marker = "const counts=null"
            if html.count(marker) != 1:
                raise ValueError("Incompatible tree template.")
            art = Path(__file__).with_name("wisdom.webp").read_bytes()
            html = html.replace('src="wisdom.webp"', 'src="data:image/webp;base64,' + base64.b64encode(art).decode() + '"')
            path.write_text(html.replace(marker, "const counts=" + json.dumps(counts)), encoding="utf-8")
            return {"snapshot": str(path), "entries": len(rows)}
        branches, zh, en = ROLES[a.role]
        terms = set(re.findall(r"[a-z0-9]+|[\u3400-\u9fff]", (a.task or "").lower()))
        def priority(row):
            match = sum(term in (row["key"] + " " + row["text"]).lower() for term in terms)
            return ({"fail": 3, "pending": 2, "pass": 1, "note": 0}[row["status"]], match, row["branch"] in branches)
        rows.sort(key=priority, reverse=True)
        checks = [r for r in rows if r["status"] != "note"]
        notes = [r for r in rows if r["status"] == "note"]
        return {"suggestion": [zh, en], "branches": branches, "checks": checks, "notes": notes if a.all else notes[:12],
                "other_notes": 0 if a.all else len(notes[12:]), "unresolved": sum(r["status"] != "pass" for r in checks)}

if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        args = parser().parse_args()
        root = Path(os.getenv("CEVITA_TREE_HOME") or Path.home() / ".cevita-tree")
        print(json.dumps(run(args, root), ensure_ascii=False, indent=2))
    except (OSError, ValueError, sqlite3.Error) as exc:
        sys.exit(str(exc))
