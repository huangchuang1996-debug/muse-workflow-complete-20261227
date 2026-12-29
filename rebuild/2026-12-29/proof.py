"""脱敏台账的本地比对。没有账号、消息、审批或真机客户端。"""
import re
from datetime import date, datetime
from decimal import Decimal

LABELS = {
    "成交金额": "raw", "成交金额（优惠后）": "after_discount",
    "实付金额": "paid", "意向成交金额": "intent",
    "核销金额": "redeemed", "退款金额": "refund", "意向退款金额": "intent_refund",
}
STAGES = ("request", "accept", "sent", "received01", "received03", "recomputed", "displayed")
ALIAS = re.compile(r"[A-Z][A-Z0-9_-]{1,23}")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def keys(row, names):
    require(type(row) is dict and set(row) == set(names.split()), "字段不符，请用本版空表，不添加原文或明细")


def alias(value):
    require(type(value) is str and ALIAS.fullmatch(value), "仅接收短代号")
    return value


def day(s):
    require(type(s) is str and re.fullmatch(r"\d{4}-\d{2}-\d{2}", s), "业务日须为年-月-日")
    return date.fromisoformat(s)


def timestamp(s):
    require(type(s) is str and re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+08:00", s), "时点须含东八区和秒")
    return datetime.fromisoformat(s)


def money(value):
    require(type(value) is str and re.fullmatch(r"(0|[1-9][0-9]{0,11})(\.[0-9]{1,2})?", value), "原金额缺失或精度、单位不明")
    return int(Decimal(value) * 100)


def routes(team):
    return {(s["place"], site): s["owner"] for s in team["stores"] for site in s["stations"]}


def blank(team):
    return {"mode":"review", "customer":None, "revision":None, "day":None,
            "bindings":[{"place":p,"site":s,"owner":r,"account":None,"branch":None,"label":None,"verified":False}
                        for (p,s),r in routes(team).items()]}


def bindings(team, profile, mode):
    keys(profile,"mode customer revision day bindings")
    require(mode in ("exercise", "review") and profile["mode"] == mode, "演练和实际复核必须分开")
    require((alias(profile["customer"]) == "DEMO") == (mode == "exercise"), "演练客户不能用于实际复核")
    require(type(profile["revision"]) is int and profile["revision"] > 0, "缺绑定版本")
    day(profile["day"])
    expected, result, seen = routes(team), {}, set()
    require(type(profile["bindings"]) is list, "缺绑定清单")
    for b in profile["bindings"]:
        keys(b,"place site owner account branch label verified")
        k = b["place"], b["site"]
        require(k in expected and expected[k] == b["owner"] and k not in result, "重复或未分配的岗位与站点")
        require(type(b["verified"]) is bool, "确认状态须为布尔值")
        if b["verified"]:
            alias(b["account"])
            pair = (b["site"], alias(b["branch"]))
            require(pair not in seen, "同一平台门店被两个地点认领")
            require(b["label"] in LABELS, "必须按所选原列确定交易口径")
            seen.add(pair)
        result[k] = b
    require(set(result) == set(expected), "缺少计划内的地点或站点，未绑定也应留行")
    return result


def read_one(x, packet, expected, task, which):
    keys(x, "task customer revision place owner account branch site day origin logged at source by label unit value")
    require(x["task"] == task and x["by"] == which, "读数与原单或读取阶段不符")
    require(type(x["revision"]) is int and all(x[k] == packet[k] for k in ("customer","revision","day")), "跨客户、版本或业务日")
    require(all(x[k] == expected[k] for k in ("place","site","owner","account","branch","label")), "分店、账户、岗位、站点或原列不符")
    require(x["origin"] == "platform" and x["logged"] is True, "归档、月库或未核登录不能证明平台本席读取")
    require(x["unit"] == "元", "金额只接收明确的元")
    t = timestamp(x["at"])
    require(t.date() > day(packet["day"]), "此处仅核已结束的单日")
    return t, alias(x["source"]), money(x["value"])


def reconcile(team, profile, bundle, mode="review"):
    table = bindings(team, profile, mode)
    keys(bundle, "mode customer day revision asOf tasks")
    require(type(bundle["revision"]) is int and all(bundle[k] == profile[k] for k in ("mode","customer","day","revision")), "台账与预先核定的资料不符")
    end = timestamp(bundle["asOf"])
    require(day(profile["day"]) < end.date(), "业务日未结束")
    require(type(bundle["tasks"]) is list, "须按原任务传入回执")
    tasks, scopes, refs, result = set(), set(), set(), []
    for record in bundle["tasks"]:
        keys(record, "task place site reads trail")
        task = alias(record["task"])
        scope = record["place"],record["site"]
        require(task not in tasks and scope not in scopes, "重复任务或重复分店站点，先核原单")
        tasks.add(task)
        scopes.add(scope)
        row = {"place":scope[0],"site":scope[1],"paired":False,"stages":dict.fromkeys(STAGES,False)}
        result.append(row)
        require(scope in table, "未分配的分店站点")
        bind = table[scope]
        try:
            require(bind["verified"], "站点未核绑定")
            require(type(record["trail"]) is list, "缺回件轨迹")
            owners = dict(zip(STAGES, ("01",bind["owner"],bind["owner"],"01","03","03","01")))
            events = {}
            for rec in record["trail"]:
                keys(rec, "task step who at source route refs value")
                step = rec["step"]
                require(step in STAGES and step not in events and rec["task"] == task, "阶段重复或原单不符")
                events[step] = rec
            stage_times, local_refs = {}, set()

            def register(step, predecessors, linked, measured=None):
                if step not in events:
                    return
                rec = events[step]
                require(rec["who"]==owners[step], "回执席位不符")
                require(rec["route"]==("space" if step=="displayed" else "private"), "禁止使用群或未核收件入口")
                t, ref = timestamp(rec["at"]), alias(rec["source"])
                require(ref not in local_refs and ref not in refs and t <= end, "复用原件或时点晚于复核")
                require(all(k in stage_times and stage_times[k] <= t for k in predecessors), "上一步回执缺失或顺序不成立")
                require(rec["refs"] == [x[1] for x in linked] and all(t>=x[0] for x in linked), "回件未关联同一对原件")
                if measured is not None:
                    require(money(rec["value"])==measured, "复算或空间原值不一致")
                else:
                    require(rec["value"] is None, "传递状态中不附数值")
                stage_times[step] = t
                local_refs.add(ref)
                row["stages"][step] = True

            register("request", [], [])
            register("accept", ["request"], [])
            row["readCount"] = 0
            require(type(record["reads"]) is list and len(record["reads"]) <= 2, "同一原单只收一对读数")
            values=[]
            for x,by in zip(record["reads"],("entry","owner")):
                val=read_one(x,profile,bind,task,by)
                require(val[0] <= end and all(stamp <= val[0] for stamp in stage_times.values()), "读取时点不在受理和复核之间")
                require(val[1] not in refs and val[1] not in local_refs, "复用原件")
                local_refs.add(val[1])
                values.append(val)
                row["readCount"] = len(values)
            require(len(values)==2, "需首读和本席另一次重读")
            a,b = values
            require(a[0] < b[0], "读取时点不能独立区分")
            require(a[2] == b[2], "两次原值冲突，保留原件交复核")
            row.update(paired=True,kind=LABELS[bind["label"]])
            register("sent",["accept"],values)
            register("received01",["sent"],values)
            register("received03",["sent"],values)
            register("recomputed",["received03"],values,a[2])
            register("displayed",["received01","recomputed"],values,a[2])
            refs.update(local_refs)
            missing = [k for k in STAGES if k not in stage_times]
            row["status"] = "待补 " + ", ".join(missing) if missing else "结构相符，仍需核原件和身份"
        except ValueError as err:
            row["status"] = str(err) if len(str(err)) < 65 and "invalid" not in str(err).lower() else "格式不符"
            row["blocked"] = True
    return {"mode":mode,"expected":len(table),"covered":len(scopes),
            "missing":[f"{p}/{s}" for p,s in table if (p,s) not in scopes],
            "consistent":sum(all(x["stages"].values()) and x["paired"] for x in result),
            "rows":result,"authority":"仅供核对结构，不是身份认证、业务验收或执行授权"}


def social_reply_count(valid, answered):
    require(type(valid) is int and type(answered) is int and 0 <= answered <= valid, "评论数量不合规")
    return max(0,(valid+2)//5-answered) if valid >= 3 else 0


def prior_period(start, end, previous_start, previous_end):
    a,b,c,d = map(day, (start,end,previous_start,previous_end))
    return a <= b and c <= d < a and b-a == d-c


def ad_window(as_of):
    from calendar import monthrange
    current = day(as_of)
    year, mon = divmod(current.year*12 + current.month-5, 12)
    start = date(year,mon+1,min(current.day,monthrange(year,mon+1)[1]))
    return start.isoformat(), current.isoformat()


def phone_evidence(sample):
    keys(sample,"site request city category exclusive locked challenge human panelStart panelEnd home first detail expires asOf")
    require(sample["site"] in ("meituan","dianping","douyin","xiaohongshu"), "未知平台")
    alias(sample["request"])
    alias(sample["city"])
    alias(sample["category"])
    require(sample["exclusive"] is True and all(sample[k] is False for k in ("locked","challenge","human")), "验证、锁屏、占用或独占未知，暂停")
    a, b = sample["first"], sample["detail"]
    for page in (a,b):
        keys(page,"site request city category branch source at")
        require(all(page[k] == sample[k] for k in ("site","request","city","category")), "非同次同城同品类同平台")
        alias(page["source"])
    require(a["source"]!=b["source"] and timestamp(a["at"]) < timestamp(b["at"]) <= timestamp(sample["asOf"]), "列表与详情不是独立有序证据")
    require(timestamp(sample["asOf"]).date() <= day(sample["expires"]), "样本已过期")
    same = bool(a["branch"] and b["branch"] and alias(a["branch"]) == alias(b["branch"]))
    return {"sameBranch":same, "scope":"待 03 逐字段核对" if same else "仅作线索",
            "endpointsOff":sample["panelStart"] == "off" and sample["panelEnd"] == "off",
            "homeVerified":sample["home"] is True}


def adoption_sheet():
    return {"roles":[{"role":f"{i:02d}", "channel":"main" if i==1 else "private",
                      "verifiedOwner":None, "verifiedSeat":None, "unchangedPermissions":None,
                      "oldGroupRule":None, "delivered":None, "acceptedNewRoute":None,
                      "reopened":None, "confirmationVisible":None} for i in range(1,10)]}


def adoption(data):
    """检查本席明确采用情况。仅核已取得的脱敏状态，不补发或改设置。"""
    keys(data,"roles")
    require(type(data["roles"]) is list and len(data["roles"])==9, "请保留九席，未核项留空")
    checklist = {r["role"]:r for r in adoption_sheet()["roles"]}
    results={}
    for row in data["roles"]:
        keys(row,"role channel verifiedOwner verifiedSeat unchangedPermissions oldGroupRule delivered acceptedNewRoute reopened confirmationVisible")
        n=row["role"]
        require(n in checklist and n not in results and row["channel"] == checklist[n]["channel"], "岗位或私聊不符")
        for k in set(row)-{"role","channel"}:
            require(row[k] is None or type(row[k]) is bool, "状态只填真、假或空")
        if row["verifiedOwner"] is not True or row["verifiedSeat"] is not True:
            reason="机主最新指示或原席身份待核"
        elif row["unchangedPermissions"] is not True:
            reason="权限边界未确认，停止变更"
        elif row["oldGroupRule"] is True:
            reason="原群审批规则冲突，仅核业务沟通约定"
        elif row["oldGroupRule"] is None:
            reason="原规则待核"
        elif row["delivered"] is not True:
            reason="原会话送达待证"
        elif row["acceptedNewRoute"] is not True:
            reason="已送达，本席采用待证"
        elif row["reopened"] is not True:
            reason="本席已采用，重开复读待证"
        else:
            reason="原会话采用及重开已登记"
        results[n]={"status":reason,"resend":False,
                    "dedupe":row["delivered"] is True,"confirmationStillVisible":row["confirmationVisible"]}
    return results
