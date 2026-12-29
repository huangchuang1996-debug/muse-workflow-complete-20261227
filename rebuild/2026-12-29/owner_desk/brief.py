"""Offline rehearsal for a single inbox. No network, persistence or actions."""
import datetime as dt
import json
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATIONS = {"laike": "抖音来客", "meituan": "美团", "dianping": "大众点评"}
STATUS = ("draft", "sent", "delivered", "received", "checked", "displayed")
ADVICE = {
    "orders": ("报表订单", "单", "核对投放计划和套餐购买", "核对退款后核销"),
    "views": ("观看", "次", "检查封面和分发来源", "追踪主页访问"),
    "buyers": ("购买", "人", "查套餐页与购买限制", "核对新老客分布"),
    "visit": ("访问", "人", "看各来源曝光与进店率", "追踪访客购买"),
    "open_reviews": ("未回复", "条", "核实最新回复状态", "核实平台展示"),
}
ACTIONS = {
    "budget": ("调整预算", "先核退款和核销再定", "保留原预算"),
    "publish": ("发布已审内容", "先核门店和活动期限", "保持草稿"),
    "login": ("本人登录", "仅在原平台操作", "该站暂缺新数"),
}


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def properties(row, fields):
    ensure(type(row) is dict and set(row) == set(fields.split()), "字段多余或缺失")


def unique(pairs):
    data = {}
    for key, value in pairs:
        ensure(key not in data, "JSON 字段重复")
        data[key] = value
    return data


def invalid(_):
    raise ValueError("数值必须是整数，金额用分")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique,
                      parse_constant=invalid, parse_float=invalid)


def count(x):
    return type(x) is int and 0 <= x < 10**12


def label(x):
    return isinstance(x, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,23}", x)


def day(x):
    ensure(type(x) is str and re.fullmatch(r"\d{4}-\d{2}-\d{2}", x), "业务日期格式错误")
    return dt.date.fromisoformat(x)


def yuan(fen):
    return "¥" + format(Decimal(fen) / 100, ",.2f")


def scope(row, allowed):
    place, site = row["place"], row["site"]
    ensure(type(place) is str and type(site) is str and (place, site) in allowed,
           "点位或平台未配置")
    return place, site


def changes(rows, allowed):
    seen, result, omitted = {}, [], 0
    for r in rows:
        properties(r, "binding place site metric before after stage priority spentFen")
        place, site = scope(r, allowed)
        m, a, b = r["metric"], r["before"], r["after"]
        ensure(type(m) is str and m in ADVICE and r["stage"] in STATUS, "未知指标或收件状态")
        ensure(all(x is None or count(x) for x in [a, b]), "数量无效")
        ensure(count(r["priority"]) and 1 <= r["priority"] <= 9, "优先级应为 1–9")
        spent = r["spentFen"]
        if spent is not None:
            ensure(m == "orders" and type(spent) is list and len(spent) == 2
                   and all(count(x) for x in spent), "花费只能配对同一报表订单")
        key = (place, site, m)
        if key in seen:
            ensure(seen[key] == r, "同一指标两份结果冲突，先交复核")
            continue
        seen[key] = r
        if r["stage"] not in ("checked", "displayed") or a is None or b is None:
            omitted += 1
            continue
        if a == b and (spent is None or spent[0] == spent[1]):
            continue
        name, unit, investigate, verify = ADVICE[m]
        worse = b < a if m != "open_reviews" else b > a
        detail = ""
        if spent is not None:
            if a and b:
                def unit_cost(amount, n):
                    return "¥" + str((Decimal(amount) / 100 / n).quantize(
                        Decimal(".01"), rounding=ROUND_HALF_UP))
                detail = "，每单 " + unit_cost(spent[0], a) + " → " + unit_cost(spent[1], b)
                worse = worse or spent[1] * a > spent[0] * b
            else:
                detail = "，花费 " + yuan(spent[0]) + " → " + yuan(spent[1])
        step = investigate if worse else verify
        if m == "orders" and spent is not None:
            if b == 0 and spent[1]:
                step = "先查下单页与套餐限制"
            elif spent[1] > spent[0] and b < a:
                step = "先查新增花费落在哪个计划"
            elif spent[1] == spent[0] and b < a:
                step = "对照两天的进店和购买人数"
        line = f"{place} 店 · {STATIONS[site]}　{name} {a:,} → {b:,} {unit}{detail}。{step}。"
        result.append((r["priority"], key, line))
    result.sort()
    primary, details, used = [], [], set()
    for _, (place, site, _), line in result:
        if (place, site) in used or len(primary) >= 3:
            details.append(line)
        else:
            primary.append(line)
            used.add((place, site))
    return primary, details, omitted


def decisions(rows, allowed, business_day):
    # Input is the full ordered history for this tenant and revision.
    following = {
        None: {"new"}, "new": {"shown", "cancelled"},
        "shown": {"approved", "declined", "cancelled"},
        "approved": {"performed", "cancelled"}, "performed": {"verified"},
        "verified": set(), "declined": set(), "cancelled": set(),
    }
    items, states, known, aliases = {}, {}, set(), {}
    for row in rows:
        properties(row, "binding ref place site action version maxFen expires status")
        place, site = scope(row, allowed)
        ref, action, version = row["ref"], row["action"], row["version"]
        ensure(label(ref) and label(version) and action in ACTIONS, "事项或版本无效")
        amount = row["maxFen"]
        ensure((action == "budget" and count(amount) and amount > 0)
               or (action != "budget" and amount is None), "费用边界不明确")
        expiry = day(row["expires"])
        identity = (place, site, action, version, amount, expiry)
        ensure(ref not in items or items[ref] == identity, "同编号范围变更，需独立决定")
        ensure(identity not in aliases or aliases[identity] == ref, "重复提请同一事项")
        aliases[identity] = ref
        st = row["status"]
        if (ref, st) in known:
            continue
        ensure(st in following[states.get(ref)], "决定缺少前序状态或次序错误")
        known.add((ref, st))
        states[ref], items[ref] = st, identity
    lines = []
    for ref, (place, site, action, version, amount, expiry) in items.items():
        if states[ref] != "new" or expiry < business_day:
            continue
        subject, suggestion, no = ACTIONS[action]
        bound = "，总额上限 " + yuan(amount) if amount is not None else ""
        lines.append(f"{ref}　{place} 店 · {STATIONS[site]}　{subject}（{version}）{bound}，"
                     f"截至 {expiry}。建议{suggestion}，暂缓则{no}。")
    return lines, states


def render(batch, team):
    properties(batch, "schema workspace revision baseline current asOf metrics history")
    ensure(batch["schema"] == "desk.v1", "版本不符")
    ensure(label(batch["workspace"]) and label(batch["revision"]), "工作区和版本必须是别名")
    ensure(type(batch["metrics"]) is list and type(batch["history"]) is list, "需要列表")
    binding = batch["workspace"] + "/" + batch["revision"]
    ensure(team.get("deskBinding") == binding, "工作区或版本未绑定")
    ensure(all(type(r) is dict and r.get("binding") == binding
               for r in batch["metrics"] + batch["history"]), "不能混用其他工作区或版本")
    channel = team["channel"]
    ensure(channel["owner"] == "01" and channel["entry"] == "desktop-gpt-main"
           and channel["group"] is False and channel["dispatch"] == "existing-private"
           and set(channel["summary"]) == {"01", "03"}, "主入口或私聊范围不符")
    allowed = set()
    places = set()
    for store in team["stores"]:
        p = store["place"]
        ensure(label(p) and p not in places, "点位重复或无效")
        places.add(p)
        for site in store["stations"]:
            ensure(site in STATIONS and (p, site) not in allowed, "渠道重复或无效")
            allowed.add((p, site))
    before, after, now = [day(batch[k]) for k in ("baseline", "current", "asOf")]
    ensure((after - before).days == 1 and after < now, "只比相邻的完整业务日")
    rows, extras, omitted = changes(batch["metrics"], allowed)
    pending, status = decisions(batch["history"], allowed, now)
    out = []
    if rows:
        out = [f"{after} 经营变化　对比 {before}", *rows]
    if pending:
        out.extend(["待我决定", *pending])
    return "\n\n".join(out), {"unverified": omitted, "detailOnly": extras, "states": status}


def main(argv):
    if len(argv) not in (1, 2):
        raise ValueError("用法 brief.py 分店汇总.json [团队.json]")
    team_file = argv[1] if len(argv) == 2 else ROOT.parent / "templates" / "team.json"
    team = read(team_file)
    if len(argv) == 1:
        ensure(Path(argv[0]).resolve() == (ROOT / "example.json").resolve(),
               "自备数据必须明确提供独立绑定配置")
        team["deskBinding"] = "training/demo1"
    body, _ = render(read(argv[0]), team)
    if body:
        print(body)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (ValueError, TypeError, OSError, KeyError, AttributeError):
        print("未生成。请核对输入、站点、业务日和原决定记录。", file=sys.stderr)
        sys.exit(2)
