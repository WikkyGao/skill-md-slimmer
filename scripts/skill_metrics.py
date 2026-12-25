#!/usr/bin/env python3
"""SKILL.md 精简前后的指标统计与验证（仅标准库，Python >= 3.8）。

用法：
  python3 scripts/skill_metrics.py <技能目录或SKILL.md> [--json] [--out before.json]
  python3 scripts/skill_metrics.py <技能目录> --compare before.json [--json]

检查项：行数/字符数、H2/H3、相对引用是否存在、触发词、强规则正反例覆盖。
--compare 时额外输出前后差值与验证结论；验证失败（引用缺失、触发词丢失、
强规则缺正反例）退出码为 1。
"""
import argparse
import json
import os
import re
import sys
from urllib.parse import unquote

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".idea", ".vscode"}
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")
RULE_ID_RE = re.compile(r"^[A-Z]{1,4}-?\d+[a-z]?$")


def read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def parse_frontmatter(text):
    """极简 YAML frontmatter 解析：只取标量、行内列表与块列表。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, 0
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, 0
    fm = {}
    i = 1
    while i < end:
        line = lines[i]
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            i += 1
            continue
        key, val = m.group(1), m.group(2).strip()
        if val in (">", "|", ">-", "|-", ""):
            block = []
            j = i + 1
            while j < end and (lines[j].startswith((" ", "\t")) or lines[j].strip() == ""):
                block.append(lines[j].strip())
                j += 1
            if val in (">", ">-"):
                fm[key] = " ".join(s for s in block if s)
            elif val in ("|", "|-"):
                fm[key] = "\n".join(block).strip()
            else:
                items = [re.sub(r"^-\s*", "", s).strip("'\"") for s in block if s.startswith("-")]
                fm[key] = items
            i = j
            continue
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            fm[key] = [s.strip().strip("'\"") for s in inner.split(",") if s.strip()] if inner else []
        else:
            fm[key] = val.strip("'\"")
        i += 1
    return fm, end + 1


def strip_fences(lines):
    """返回 (非代码块行, 代码块数量, 表格块列表)。"""
    out, tables = [], []
    current = []
    in_fence = False
    fences = 0
    for line in lines:
        if line.strip().startswith("```") or line.strip().startswith("~~~"):
            if not in_fence:
                fences += 1
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        out.append(line)
        if line.lstrip().startswith("|"):
            current.append(line)
        else:
            if current:
                tables.append(current)
                current = []
    if current:
        tables.append(current)
    return out, fences, tables


def split_cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def extract_rules(table_blocks):
    """识别强规则表：首列形如 G1/R2 的数据行。

    正反例判定：表头同时有「正例」「反例」列时看对应单元格非空；
    否则退化为同一行内同时出现 ✅ 与 ❌。
    """
    rules = []
    for block in table_blocks:
        if len(block) < 3:
            continue
        header = split_cells(block[0])
        pos_idx = next((i for i, h in enumerate(header) if "正例" in h or "✅" in h), None)
        neg_idx = next((i for i, h in enumerate(header) if "反例" in h or "❌" in h), None)
        for line in block[2:]:
            cells = split_cells(line)
            if not cells:
                continue
            rid = cells[0].strip("`* ")
            if not RULE_ID_RE.match(rid):
                continue
            if pos_idx is not None and neg_idx is not None and pos_idx != neg_idx:
                has_pos = pos_idx < len(cells) and bool(cells[pos_idx].strip("`* "))
                has_neg = neg_idx < len(cells) and bool(cells[neg_idx].strip("`* "))
            else:
                joined = " ".join(cells[1:])
                has_pos = "✅" in joined
                has_neg = "❌" in joined
            rules.append({"id": rid, "has_positive": has_pos, "has_negative": has_neg})
    return rules


def extract_links(non_code_lines):
    links = []
    for line in non_code_lines:
        for m in LINK_RE.finditer(line):
            target = m.group(1).strip("<>")
            if re.match(r"^(https?:|mailto:|tel:|data:|#)", target, re.I):
                continue
            if target.startswith("{{") or target.startswith("<"):
                continue
            path_part = unquote(re.split(r"[#?]", target)[0])
            if not path_part:
                continue
            links.append({"target": target, "path": path_part})
    return links


def collect_metrics(target):
    if os.path.isdir(target):
        skill_md = os.path.join(target, "SKILL.md")
        skill_dir = target
    else:
        skill_md = target
        skill_dir = os.path.dirname(os.path.abspath(target))
    if not os.path.isfile(skill_md):
        raise SystemExit("未找到 SKILL.md: %s" % skill_md)

    text = read_text(skill_md)
    lines = text.splitlines()
    fm, fm_end = parse_frontmatter(text)
    body_lines = lines[fm_end:]
    non_code, fences, table_blocks = strip_fences(body_lines)
    table_rows = sum(len(b) for b in table_blocks)

    h2 = [l[3:].strip() for l in non_code if l.startswith("## ")]
    h3 = [l[4:].strip() for l in non_code if l.startswith("### ")]

    links = extract_links(non_code)
    missing = []
    for lk in links:
        resolved = os.path.normpath(os.path.join(skill_dir, lk["path"]))
        if not os.path.exists(resolved):
            missing.append(lk["target"])

    rules = extract_rules(table_blocks)
    missing_examples = [r["id"] for r in rules if not (r["has_positive"] and r["has_negative"])]

    triggers = fm.get("triggers") or []
    if isinstance(triggers, str):
        triggers = [t.strip() for t in triggers.split(",") if t.strip()]
    tags = fm.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]

    return {
        "target": os.path.abspath(skill_dir),
        "skill_md": os.path.abspath(skill_md),
        "lines": len(lines),
        "body_lines": len(lines) - fm_end,
        "chars": len(text),
        "chars_no_space": len(re.sub(r"\s", "", text)),
        "h2_count": len(h2),
        "h3_count": len(h3),
        "sections": h2,
        "code_blocks": fences,
        "table_rows": table_rows,
        "links_total": len(links),
        "links_relative": len(links),
        "links_ok": len(links) - len(missing),
        "links_missing": missing,
        "triggers": triggers,
        "trigger_count": len(triggers),
        "tags_count": len(tags),
        "rules_count": len(rules),
        "rules_with_examples": len(rules) - len(missing_examples),
        "rules_missing_examples": missing_examples,
        "has_description": bool(fm.get("description")),
        "description_length": len(fm.get("description", "") or ""),
        "name": fm.get("name", ""),
        "slug": fm.get("slug", ""),
        "version": fm.get("version", ""),
    }


def compare(before, after):
    keys = [
        ("lines", "行数"),
        ("chars", "字符数"),
        ("chars_no_space", "去空白字符"),
        ("h2_count", "H2 章节"),
        ("h3_count", "H3 小节"),
        ("links_relative", "相对引用"),
        ("trigger_count", "触发词"),
        ("rules_count", "强规则"),
        ("rules_with_examples", "含正反例规则"),
    ]
    metrics = []
    for key, label in keys:
        b, a = before.get(key, 0), after.get(key, 0)
        delta = a - b
        pct = None if not b else round(delta * 100.0 / b, 1)
        metrics.append({"key": key, "label": label, "before": b, "after": a, "delta": delta, "pct": pct})

    after_text = read_text(after["skill_md"]).lower()
    lost_triggers = [t for t in before.get("triggers", []) if t.lower() not in after_text]

    checks = {
        "missing_links": after.get("links_missing", []),
        "lost_triggers": lost_triggers,
        "rules_missing_examples": after.get("rules_missing_examples", []),
        "shrunk": after.get("lines", 0) < before.get("lines", 0),
        "has_description": after.get("has_description", False),
    }
    failures = []
    if checks["missing_links"]:
        failures.append("缺失引用: %s" % ", ".join(checks["missing_links"]))
    if lost_triggers:
        failures.append("触发词丢失: %s" % ", ".join(lost_triggers))
    if checks["rules_missing_examples"]:
        failures.append("强规则缺正反例: %s" % ", ".join(checks["rules_missing_examples"]))
    if not checks["has_description"]:
        failures.append("frontmatter 缺少 description")
    checks["failures"] = failures
    checks["passed"] = not failures
    return {"before": before, "after": after, "metrics": metrics, "checks": checks}


def print_table(result):
    print("目标：%s" % result["after"]["target"])
    print("%-14s %8s %8s %10s %10s" % ("指标", "改前", "改后", "变化", "幅度"))
    for m in result["metrics"]:
        pct = "" if m["pct"] is None else "%+.1f%%" % m["pct"]
        print("%-14s %8d %8d %+10d %10s" % (m["label"], m["before"], m["after"], m["delta"], pct))
    c = result["checks"]
    print("\n验证：%s" % ("PASS" if c["passed"] else "FAIL"))
    print("  相对引用：改后 %d/%d 存在%s" % (
        result["after"]["links_ok"], result["after"]["links_relative"],
        "" if not c["missing_links"] else "；缺失 " + ", ".join(c["missing_links"])))
    print("  触发词：改前 %d 个，改后残留 %d 个%s" % (
        len(result["before"].get("triggers", [])),
        len(result["before"].get("triggers", [])) - len(c["lost_triggers"]),
        "" if not c["lost_triggers"] else "；丢失 " + ", ".join(c["lost_triggers"])))
    print("  强规则正反例：%d/%d 覆盖%s" % (
        result["after"]["rules_with_examples"], result["after"]["rules_count"],
        "" if not c["rules_missing_examples"] else "；缺 " + ", ".join(c["rules_missing_examples"])))
    if not c["shrunk"]:
        print("  提示：改后行数未下降")
    for f in c["failures"]:
        print("  FAIL: %s" % f)


def print_single(m):
    print("目标：%s" % m["target"])
    rows = [
        ("SKILL.md", m["skill_md"]),
        ("name / slug / version", "%s / %s / %s" % (m["name"], m["slug"], m["version"])),
        ("行数（正文行）", "%d（%d）" % (m["lines"], m["body_lines"])),
        ("字符数（去空白）", "%d（%d）" % (m["chars"], m["chars_no_space"])),
        ("H2 / H3", "%d / %d" % (m["h2_count"], m["h3_count"])),
        ("代码块 / 表格行", "%d / %d" % (m["code_blocks"], m["table_rows"])),
        ("相对引用（存在）", "%d（%d）" % (m["links_relative"], m["links_ok"])),
        ("缺失引用", ", ".join(m["links_missing"]) or "无"),
        ("触发词 / tags", "%d / %d" % (m["trigger_count"], m["tags_count"])),
        ("强规则（含正反例）", "%d（%d）" % (m["rules_count"], m["rules_with_examples"])),
        ("缺正反例的规则", ", ".join(m["rules_missing_examples"]) or "无"),
        ("description 长度", str(m["description_length"])),
    ]
    for k, v in rows:
        print("%-22s %s" % (k, v))
    print("章节：")
    for s in m["sections"]:
        print("  - %s" % s)


def main():
    ap = argparse.ArgumentParser(description="SKILL.md 精简指标统计与对比")
    ap.add_argument("target", help="技能目录或 SKILL.md 路径")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--out", help="将当前指标写入 JSON 文件（作为 before 基线）")
    ap.add_argument("--compare", help="与基线 JSON 对比并验证")
    args = ap.parse_args()

    metrics = collect_metrics(args.target)
    if args.out:
        out_dir = os.path.dirname(os.path.abspath(args.out))
        os.makedirs(out_dir, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(metrics, f, ensure_ascii=False, indent=2)
        if not args.compare and not args.json:
            print("基线已写入：%s" % os.path.abspath(args.out))
            print_single(metrics)
            return 0

    if args.compare:
        with open(args.compare, "r", encoding="utf-8") as f:
            before = json.load(f)
        result = compare(before, metrics)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print_table(result)
        return 0 if result["checks"]["passed"] else 1

    if args.json:
        print(json.dumps(metrics, ensure_ascii=False, indent=2))
    elif not args.out:
        print_single(metrics)
    return 0


if __name__ == "__main__":
    sys.exit(main())
