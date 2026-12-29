"""Offline, aggregate-only replay of the ad page after switching day and site."""
import json
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
util = runpy.run_path(str(HERE / "brief.py"), run_name="desk_lib")
read, day, ensure, count, properties, label = (
    util[k] for k in ("read", "day", "ensure", "count", "properties", "label")
)
FIELDS = {"spentFen": "花费", "orders": "报表订单", "exposure": "曝光次数", "clicks": "点击次数"}
SITES = {"meituan": "美团", "dianping": "大众点评"}


def metrics(row):
    properties(row, " ".join(FIELDS))
    ensure(all(n is None or count(n) for n in row.values()), "金额用分，缺项留空")


def safe_point(key, rule, binding, as_of, evidence):
    properties(rule, key + " binding source place site day")
    ensure(rule["binding"] == binding and label(rule["source"]) and
           rule["source"] not in evidence, "客户、版本或原件代号冲突")
    evidence.add(rule["source"])
    ensure(label(rule["place"]) and rule["site"] in SITES and day(rule["day"]) < as_of,
           "门店、站点或业务日错误")
    return rule["place"], rule["site"], rule["day"]


def compare(data, team):
    properties(data, "schema binding asOf facts views")
    binding = data["binding"]
    ensure(data["schema"] == "desk.ads.v1" and team.get("deskBinding") == binding
           and type(binding) is str and len(binding.split("/")) == 2
           and all(label(x) for x in binding.split("/")), "未绑定当前客户")
    ensure(team["channel"]["owner"] == "01" and team["channel"]["group"] is False
           and team["channel"]["entry"] == "desktop-gpt-main", "入口不符")
    names = [s["place"] for s in team["stores"]]
    ensure(len(set(names)) == len(names) and all(label(x) for x in names), "地点冲突")
    allowed = {(p["place"], s) for p in team["stores"] for s in p["stations"] if s in SITES}
    now = day(data["asOf"])
    expected, observed, indices = {}, {}, set()
    ensure(type(data["facts"]) is list and type(data["views"]) is list and data["facts"],
           "至少要有一条复核范围")
    for f in data["facts"]:
        key = safe_point("checked values", f, binding, now, indices)
        ensure(key not in expected and key[:2] in allowed and type(f["checked"]) is bool,
               "来源重复或分站未绑定")
        metrics(f["values"])
        expected[key] = f
    for view in data["views"]:
        key = safe_point("reopened heading values trend", view, binding, now, indices)
        ensure(key in expected and key not in observed and type(view["reopened"]) is bool,
               "页面与核对范围不同")
        metrics(view["values"])
        properties(view["heading"], "place site day")
        ensure(type(view["trend"]) is dict, "趋势必须按日期记录")
        for d, value in view["trend"].items():
            ensure(day(d) < now and (value is None or count(value)), "趋势含无效日期或金额")
        observed[key] = view
    results = []
    for key, fact in sorted(expected.items()):
        p, s, d = key
        v, gaps = observed.get(key), []
        if not fact["checked"]:
            gaps.append("来源未复核")
        if not v:
            gaps.append("未核页面")
        elif v["heading"] != dict(place=p, site=s, day=d):
            gaps.append("页面门店、站点或日期未切对")
        else:
            if not v["reopened"]:
                gaps.append("未重开")
            for field, name in FIELDS.items():
                old, new = fact["values"][field], v["values"][field]
                if old is None:
                    gaps.append(name + ("原表未核" if new is None else "页面有值但原表未核"))
                elif new is None:
                    gaps.append("缺" + name)
                elif old != new:
                    gaps.append(name + "不符")
            # Compare every scoped business date with this station's reopened trend.
            for (place, site, target), ref in sorted(expected.items()):
                if (place, site) != (p, s):
                    continue
                n, seen = ref["values"]["spentFen"], v["trend"].get(target)
                if not ref["checked"] or n is None:
                    if seen is not None:
                        gaps.append(target + "趋势有值但原表未核")
                elif seen is None:
                    gaps.append(target + "趋势缺花费")
                elif n != seen:
                    gaps.append(target + "趋势花费不符")
        results.append(dict(place=p, site=s, day=d, gaps=gaps))
    return results


def sample():
    data = {"schema": "desk.ads.v1", "binding": "training/demo1", "asOf": "2030-06-11",
            "facts": [], "views": []}
    for site, source, days in [
        ("meituan", "M", [(9600, 8, 1300, 55), (10900, 3, 1800, 63)]),
        ("dianping", "D", [(2400, 2, 900, 16), (1100, 0, 800, 12)])]:
        dates = ["2030-06-09", "2030-06-10"]
        for i, date in enumerate(dates):
            row = dict(place="C", site=site, day=date)
            values = dict(zip(FIELDS, days[i]))
            data["facts"].append(dict(**row, binding=data["binding"], source=source+"Ad"+str(i),
                                      checked=True, values=values))
            trend = {d: nums[0] for d, nums in zip(dates, days)}
            page = values.copy()
            if site == "meituan" and not i:
                page.update(spentFen=None, orders=None)
                del trend[date]
            data["views"].append(dict(**row, binding=data["binding"], source=source+"Page"+str(i),
                                      reopened=True, heading=row, values=page, trend=trend))
    return data


def main(args):
    if args == ["template"]:
        print(json.dumps(sample(), ensure_ascii=False, indent=2))
        return 0
    if args == ["demo"]:
        team = read(HERE.parent / "templates" / "team.json")
        data = sample()
        team["deskBinding"] = data["binding"]
        print("虚构演练")
    else:
        ensure(len(args) == 2, "需要本地资料和团队配置")
        data, team = read(args[0]), read(args[1])
    rows = compare(data, team)
    missed = [r for r in rows if r["gaps"]]
    print(f"核对 {len(rows)} 个分店站点日期，{len(missed)} 处需查。")
    for r in missed:
        print(r["place"], SITES[r["site"]], r["day"], "、".join(r["gaps"]))
    return 1 if missed and args != ["demo"] else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except (ValueError, OSError, AttributeError, TypeError, KeyError):
        print("停止核对。请查范围、业务日期、金额单位和原件代号。", file=sys.stderr)
        sys.exit(2)
