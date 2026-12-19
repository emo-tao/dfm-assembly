"""连续检查沿线段平移的轴对齐盒子。输入为毫米，输出区间为路径参数 t。"""

import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path


def number(token):
    # Read JSON decimals exactly. Reject extreme exponents before expanding fractions.
    try:
        value = Decimal(token)
    except InvalidOperation as exc:
        raise ValueError("无法解析数值") from exc
    if not value.is_finite() or len(token) > 64 or abs(value.as_tuple().exponent) > 256:
        raise ValueError("请提供有限数值，每项最多 64 个字符，十进制指数绝对值不超过 256")
    return Fraction(value)


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"重复的 JSON 键 {key!r}")
        result[key] = value
    return result


def fields(obj, expected, where):
    if not isinstance(obj, dict) or set(obj) != set(expected):
        raise ValueError(f"{where} 必须且只能包含 {', '.join(expected)}")


def label(name):
    if not isinstance(name, str) or not name.strip() or not name.isprintable():
        raise ValueError("名称必须是非空的可打印字符串")
    return name


def vector(values, where):
    if (not isinstance(values, list) or len(values) != 3
            or not all(isinstance(x, Fraction) for x in values)):
        raise ValueError(f"{where} 需要三个数值，依次为 X、Y、Z")
    return values


def sweep(start, end, size, lower, upper):
    """Intersect the segment with a box expanded by the moving half sizes."""
    first, last = Fraction(0), Fraction(1)
    on_face = False
    starts_inside = ends_inside = True
    for p, q, width, low, high in zip(start, end, size, lower, upper):
        half = Fraction(width) / 2
        lo, hi = low - half, high + half
        starts_inside &= lo < p < hi
        ends_inside &= lo < q < hi
        if p == q:
            if p < lo or p > hi:
                return {"state": "clear"}
            on_face |= p == lo or p == hi
            continue
        a, b = sorted(((lo - p) / (q - p), (hi - p) / (q - p)))
        first, last = max(first, a), min(last, b)
        if first > last:
            return {"state": "clear"}
    if first == last:
        return {"state": "contact", "contact": [str(first)]}
    if on_face:
        return {"state": "contact", "contact": [f"[{first}, {last}]"]}
    left = "[" if starts_inside else "("
    right = "]" if ends_inside else ")"
    contacts = [str(t) for t, inside in ((first, starts_inside), (last, ends_inside))
                if not inside]
    return {"state": "overlap", "overlap": f"{left}{first}, {last}{right}",
            "contact": contacts}


def check(text):
    data = json.loads(text, parse_float=number, parse_int=number,
                      parse_constant=number, object_pairs_hook=unique_object)
    fields(data, ("unit", "boxes", "moves"), "顶层")
    if data["unit"] != "mm":
        raise ValueError("请统一换算为 mm")
    boxes, moves = data["boxes"], data["moves"]
    if not isinstance(boxes, dict) or not boxes:
        raise ValueError("boxes 应含至少一个固定盒")
    for name, box in boxes.items():
        label(name)
        if not isinstance(box, list) or len(box) != 2:
            raise ValueError(f"{name} 需要最小角点与最大角点")
        lo, hi = (vector(v, name) for v in box)
        if any(a >= b for a, b in zip(lo, hi)):
            raise ValueError(f"{name} 的三个方向都要有正厚度")
    if not isinstance(moves, list) or not moves:
        raise ValueError("moves 应含至少一条路径")
    names, rows = set(), []
    for i, move in enumerate(moves, 1):
        fields(move, ("name", "start", "end", "size", "against"), f"路径 {i}")
        name = label(move["name"])
        if name in names:
            raise ValueError(f"重复的路径名 {name!r}")
        names.add(name)
        start, end, size = (vector(move[k], f"{name}.{k}") for k in ("start", "end", "size"))
        if min(size) <= 0:
            raise ValueError(f"{name} 的三个尺寸都要大于零")
        targets = move["against"]
        if not isinstance(targets, list) or not targets:
            raise ValueError(f"{name} 需要列出至少一个检查对象")
        seen = set()
        for target in targets:
            if label(target) not in boxes or target in seen:
                raise ValueError(f"{name} 引用了未知或重复的检查对象 {target!r}")
            seen.add(target)
            hit = sweep(start, end, size, *boxes[target])
            rows.append({"move": name, "box": target, **hit})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path, help="UTF-8 JSON 路径文件")
    parser.add_argument("--json", action="store_true", help="输出结构化结果")
    args = parser.parse_args()
    try:
        rows = check(args.scene.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    print("路径参数 t 从 0 到 1，区间边界按括号开闭读取")
    for row in rows:
        parts = []
        if row["state"] == "clear":
            parts.append("分离")
        if "overlap" in row:
            parts.append("正体积相交 " + row["overlap"])
        if row.get("contact"):
            parts.append("接触 " + "、".join(row["contact"]))
        print(row["move"], "|", row["box"], "|", "，".join(parts))


if __name__ == "__main__":
    main()
