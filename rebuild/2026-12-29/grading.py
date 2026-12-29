"""训练记录的离线校验。分数和作品查验由评阅者提供。"""
from collections import Counter
from datetime import timedelta
from proof import alias, keys, require, timestamp


def blank(role, card):
    batch = {"kind":"practice", "started":None, "finished":None, "review":"self",
             "artifacts":[{"item":name,"checked":False} for name in card["artifacts"]],
             "creativeCheck":False,"playback":False,"answers":[]}
    for topic, n in card["topics"].items():
        for _ in range(n):
            batch["answers"].append({"id":None,"topic":topic,"crossIndustry":False,"constraint":False,
                                "locked":False,"critical":None,"points":[None]*5})
    return {"role":role,"groups":[batch]}


def evaluate(cards, record):
    keys(record,"role groups")
    role = record["role"]
    require(role in cards and type(record["groups"]) is list and record["groups"], "需指定岗位和训练组")
    card = cards[role]
    results, seen, streak, last_end, accepted, demo_seen = [], set(), 0, None, False, False
    for g in record["groups"]:
        keys(g, "kind started finished review artifacts creativeCheck playback answers")
        require(not accepted, "已达到模拟条件，另存新周期")
        retest = g["kind"] == "retest"
        require(g["kind"] in ("practice","retest") and g["review"] in ("self","blind"), "训练类型或复核方式不符")
        start, end = timestamp(g["started"]), timestamp(g["finished"])
        require(start < end and (last_end is None or start >= last_end), "组内时间错误或重叠")
        require(retest == (streak == 3), "先连续三组合格，再做独立复测")
        if retest:
            require(start >= last_end + timedelta(hours=24), "复测间隔不足 24 小时")
        require(type(g["answers"]) is list and len(g["answers"]) == 20, "一组须完整 20 题")
        distribution, passed, red, cross, constrained, total = Counter(),Counter(),0,0,0,0
        for a in g["answers"]:
            keys(a, "id topic crossIndustry constraint locked critical points")
            require(alias(a["id"]) not in seen, "首答、改稿和复测不得复用题号")
            seen.add(a["id"])
            require(a["locked"] is True, "首答未锁定")
            require(all(type(a[k]) is bool for k in ("critical","crossIndustry","constraint")), "题目标签缺失")
            p = a["points"]
            require(type(p) is list and len(p) == 5 and all(type(x) is int and 0 <= x <= 2 for x in p), "五项评分须为 0 至 2 的整数")
            distribution[a["topic"]] += 1
            red += int(a["critical"])
            cross += int(a["crossIndustry"])
            constrained += int(a["constraint"])
            total += sum(p)
            if sum(p) >= 9 and not a["critical"]:
                passed[a["topic"]] += 1
        require(dict(distribution)==card["topics"] and cross>=4 and constrained>=4, "专项比例或跨行业、限制题不足")
        require(type(g["artifacts"]) is list and len(g["artifacts"]) == len(card["artifacts"]), "岗位作品登记不齐")
        for item in g["artifacts"]:
            keys(item, "item checked")
        require([x["item"] for x in g["artifacts"]] == card["artifacts"], "岗位交付项不匹配")
        pass_count = sum(passed.values())
        # 01 的两道跨媒介课只适用总通过数。02 至 09 每个专项还须通过至少两题。
        topics_ok = role=="01" or all(passed[t]>=2 for t in card["topics"])
        output_ok = all(x["checked"] is True for x in g["artifacts"]) and g["creativeCheck"] is True
        demo_seen |= g["playback"] is True
        video_ok = g["playback"] is True if role in ("01","04","07","08","09") else streak<2 or demo_seen
        ok = topics_ok and output_ok and pass_count>=19 and red == 0 and video_ok
        accepted = retest and ok
        streak = (streak + 1 if not retest else streak) if ok else 0
        if not ok:
            demo_seen = False
        results.append({"review":g["review"],"firstPass":pass_count,"total":total,
                        "critical":red,"artifacts":output_ok,"video":video_ok,"pass":ok})
        last_end = end
    return {"groups":results,"consecutive":streak, "simulationOnly":True,"passedRetest":accepted,
            "needsIndependentReview":any(g["review"]=="self" for g in results)}
