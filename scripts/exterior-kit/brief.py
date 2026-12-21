"""Read selected SOP chapters or inventory local drawing metadata without opening drawings."""

import argparse
import json
import os
import re
from collections import Counter
from pathlib import Path

SOP = Path(__file__).resolve().parents[2] / "docs/建案外觀3D製作標準.md"


def chapters():
    parts = re.split(r"(?=^## [0-9]{2} )", SOP.read_text(encoding="utf-8"), flags=re.MULTILINE)
    return {s[3:5]: s.strip() for s in parts if s.startswith("## ")}


def scan(source, work):
    source, work = source.resolve(strict=True), work.resolve()
    if not source.is_dir() or work.is_relative_to(source):
        raise SystemExit("請指定圖面資料夾，工作目錄須放在圖面目錄外。")
    work.mkdir(parents=True, exist_ok=True)
    index = work / "圖面索引.json"
    old = json.loads(index.read_text(encoding="utf-8")) if index.exists() else {}
    if old and old["source"] != str(source):
        raise SystemExit("這份索引屬於另一個圖面目錄。請為新案另設工作目錄。")
    before = old.get("files", {})
    files = {}

    def fail(error):
        raise error

    for root, dirs, names in os.walk(source, onerror=fail):
        dirs[:] = sorted(d for d in dirs if d not in {".git", ".dropbox.cache", "node_modules"})
        for name in sorted(names):
            path = Path(root) / name
            if name in {".DS_Store", "Thumbs.db"} or name.startswith("._") or path.is_symlink():
                continue
            stat = path.stat()
            files[path.relative_to(source).as_posix()] = [stat.st_size, stat.st_mtime_ns]
    changed = {
        "新增": sorted(files.keys() - before.keys()),
        "變動": sorted(k for k in files.keys() & before.keys() if files[k] != before[k]),
        "移除": sorted(before.keys() - files.keys()),
    }
    for target, data in [(work / "本次異動.json", changed), (index, {"source": str(source), "files": files})]:
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(target)
    card = work / "案卡.md"
    if not card.exists():
        template = chapters()["01"].split("```text\n")[1].split("```")[0]
        card.write_text(template.replace("〈圖面根目錄〉", str(source)), encoding="utf-8")
    types = Counter(Path(k).suffix.lower() or "無副檔名" for k in files)
    print(f"共 {len(files)} 份。", "、".join(f"{k} {len(v)}" for k, v in changed.items()))
    print("、".join(f"{k} {n}" for k, n in types.most_common(12)))
    print(f"索引與案卡存於 {work}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    read = commands.add_parser("read")
    read.add_argument("numbers", nargs="*")
    inventory = commands.add_parser("scan")
    inventory.add_argument("source", type=Path)
    inventory.add_argument("work", type=Path)
    args = parser.parse_args()
    if args.command == "scan":
        scan(args.source, args.work)
    else:
        text = chapters()
        for number in args.numbers or text:
            if number not in text:
                parser.error(f"找不到章節 {number}")
            print(text[number] if args.numbers else text[number].splitlines()[0])
