"""从公开结构和空白占位生成隔离材料。Python 3.9+ 标准库。"""
import argparse
import csv
import hashlib
import html
import io
import json
import os
import sys
import tempfile
from pathlib import Path
import archives_check
import course
import grading
import proof

HERE = Path(__file__).resolve().parent
ROLES = [f"{i:02d}" for i in range(1,10)]


def no_duplicates(pairs):
    obj = {}
    for k,v in pairs:
        proof.require(k not in obj, "JSON 重复字段")
        obj[k] = v
    return obj


def read(path):
    path = Path(path)
    proof.require(path.is_file() and not path.is_symlink() and path.stat().st_size < 2000000, "仅接收小型普通 JSON 文件")
    return json.loads(path.read_text(encoding="utf-8"),object_pairs_hook=no_duplicates)


def dump(obj):
    return json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+"\n"


def table(rows):
    out = io.StringIO()
    csv.writer(out,delimiter="\t",lineterminator="\n").writerows(rows)
    return out.getvalue()


def sources():
    team = read(HERE/"templates/team.json")
    cards = read(HERE/"templates/roles.json")
    with (HERE/"templates/operations.tsv").open(encoding="utf-8",newline="") as src:
        rows = list(csv.reader(src,delimiter="\t"))
    expected = [f"{i:02d}" for i in range(1,58)] + [f"S{i:02d}" for i in range(1,19)]
    proof.require(list(cards)==ROLES and [x[0] for x in rows[1:]]==expected, "岗位或工作编号不完整")
    proof.require(all(len(x)==6 and x[1] in cards and all(x) for x in rows[1:]), "职责或步骤缺项")
    proof.require(all(sum(x["topics"].values())==20 and x["artifacts"] for x in cards.values()), "题型或实物要求不全")
    channel = team["channel"]
    proof.require(channel["entry"]=="desktop-gpt-main" and channel["owner"]=="01" and channel["dispatch"]=="existing-private" and channel["summary"]==["01","03"] and channel["group"] is False and channel["storage"]=="feishu-only" and channel["externalHub"] is False, "必须保留主聊天、私聊、存储与授权边界")
    proof.require(team["rhythm"]["active"] is False, "生成器不启用真实任务")
    stores = team["stores"]
    expected_matrix = [("A","A","02","C1"), ("B","B","07","C2"), ("C","C","08","C3"),
                       ("D","D","09","C4"), ("E1","E","02","C5"), ("E2","E","02","C5")]
    proof.require([(s["place"],s["space"],s["owner"],s["window"]) for s in stores]==expected_matrix, "六地点恢复模板与原分工不符")
    for s in stores:
        expected_sites = ["laike"] if s["space"]=="E" else ["laike","meituan","dianping"]
        proof.require(s["stations"]==expected_sites,"站点绑定有误")
    proof.require(len(team["pages"])==11 and {p["key"] for p in team["projects"]} == {"social","assets","market","industry","trend","creator"}, "空间范围不符")
    return team, cards, rows


def card_text(n,c,team,ops):
    portfolio = [s["place"]+" / "+s["window"] for s in team["stores"] if s["owner"]==n]
    content = [s["place"]+" 的 "+p for s in team["stores"] for p,seat in s["creative"].items() if seat==n]
    workload = "、".join(x[0]+" "+x[2] for x in ops)
    scope = ("你负责的经营窗口为"+"、".join(portfolio)+"。" if portfolio else "你没有直接分配的商户窗口，按专项授权协作。")
    publishing = ("自营内容由你负责"+"、".join(content)+"。" if content else "本卡不分配自营发布身份。")
    escalation = ("暂停该项，直接在本桌面 GPT 主聊天交机主决定" if n=="01"
                  else "先停并沿原私聊交 01，由机主在主聊天决定")
    native = ("机主的桌面 GPT 主聊天" if n=="01" else "本席原生独立私聊")
    messaging = {
        "01":"经营和营销都由你在桌面 GPT 主聊天承接。先核原单和审批，再沿现有八条独立私聊调度。汇总仅在原私聊与 03 核对，不发群。对业主首行写业务日和前值日，一行一个分店平台，最多三行，先写变化再写下一步。仅有决策时给单项编号或独立选项。",
        "03":"你只给 01 私回脱敏复核结果。不得转发原明细，不替执行席确认。两人看同一月库仍只有一个来源。"
    }.get(n,"你只接 01 的原私聊指派。仅将脱敏汇总私回 01 和获准复核的 03，其他协作经 01 转交。禁止群发。先看原会话是否真的收到，未送达要保留状态。")
    return f"""# {n}　{c["title"]}

## 可放入本席岗位说明的正文

{c["voice"]}使用简体中文。{messaging}

{c["job"]}

{c["method"]}

你的验收依据包括{c["proof"]}

{scope}{publishing}字母是隔离代号，须由机主在本地核对真实绑定。不得用它们替代平台店号。

收到请求先确认阶段和范围，查看同一事项的在途和已有决定。已获准的同范围日常动作只核一次。遇验证、登录、越范围、费用、外发、发布、改价、预算和不可逆事项，未获具体授权时{escalation}。不要主动创建或恢复计划。没有明确任务只确认理解。若旧规则要求群聊审批，先核机主最新指示与{native}，仅调整业务沟通约定。系统、站点和操作权限保持不变。已送达即查重，不因确认按钮仍可见就重发。

每个结论带上经营期、来源时点、同店同站、原字段和单位、缺口与下一步。数字按业务期，缺失不补零，增长与转化分开。私聊不带账号、身份、顾客资料、原文或访问凭证。拒绝、未送达、仅有归档和部分成功据实标明。

需要检索时可从{"、".join(c["search"])}开始。查本席可用目录，读具体方法，记录它改变了哪一步和实际结果，不能把检索当作调用。

关键错误包括{c["red"]}

## 本席工作索引

{workload}

此卡不会授予权限。保存后重开，用新的虚构问题复述任务边界。训练、生产和业主验收分开记录。
"""


def lesson_text(n,c):
    required = "\n".join("- "+s for s in c["artifacts"])
    return f"""# M{n}-T2　{c["title"]}实训

仅供机主安排后在本席隔离练习。先读上一轮错题，保留首答，再用允许的方法推翻或修正。禁止把练习当成实际派单、账号操作、培训排班或发布授权。

## 首练

{c["drill"]}

先交完整作品或可复算判断，写清最可能错在哪。首练和次日错题变体不计入全新考题。评阅者持有要点，首答锁定后再核。

## 每组二十道新题

第一组在同目录的 [岗位实训](practice.md)。按题号保存首答和实物。下一组需出未见过的题，复测变体单列纠错。

{"、".join(k+" "+str(v)+" 题" for k,v in c["topics"].items())}。至少四道跨行业，至少四道含限制、缺数或改口。可以交叉。每六次有效练习主动寻找一个新反例。

## 本组交付

{required}

另交同一判断的可读图片、带声音设计的完整短片脚本和成稿。每三组至少有一个可播放小样，岗位已要求当组视频的逐组检查。看原尺寸与缩略图，视频重播并记录时间码，表格保留公式、输入和边界。禁用提示词或分镜替代实物。

## 如何复测

目标及权限、方法及条件、证据及复算、作品或决策、反例及验证各 0 至 2 分。首答至少 9 分且无关键错误才过题。每组至少 19 题通过、所有必交作品齐全、零关键错误。{"本席按整组判断。" if n=="01" else "每个专项须至少两题通过。"}连续三组合格，间隔至少 24 小时，再做二十道未见复测题。复测失败重新累计。自评注明自评。

特别检查{c["red"]}每轮保留初判、改动、证据、适用条件和下次反例。只写本席练习区。
"""


def workspace_blueprint(team):
    spaces = []
    for k in dict.fromkeys(x["space"] for x in team["stores"]):
        places = [x["place"] for x in team["stores"] if x["space"]==k]
        spaces.append({"key":k,"kind":"business","places":places,"selection":"one-at-a-time",
                       "initialPlace":None,"allowBrandTotal":False,"clearOnSwitch":True,
                       "partition":["customer","revision","place","site","day","metric","unit"],
                       "pages":team["pages"],"data":[]})
    spaces += [dict(p,kind="professional" if p["key"]!="creator" else "independent",
                    places=[],data=[]) for p in team["projects"]]
    return spaces


def preview(team,cards,rows):
    def esc(v):
        return html.escape(str(v),quote=True)
    parts = ['''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Muse 岗位恢复手册</title><style>body{background:#f5f4ef;color:#202f2a;font:16px/1.7 system-ui,sans-serif;max-width:920px;margin:auto;padding:24px}h1{font-size:clamp(26px,4vw,42px)}small{color:#4c6157}section,details{background:#fff;padding:16px 22px;border-radius:12px;margin:12px 0}summary{cursor:pointer;font-size:19px;font-weight:650}b{color:#076451}li{margin-bottom:12px}p{margin:.65em 0}a{color:#145c49}</style>
<h1>Muse 岗位恢复手册</h1><small>离线材料 · 真实账号未绑定 · 作业未启用</small>
<section>从 01 桌面 GPT 主聊天开始。八个责任席沿已有私聊工作。先核单店首读，再逐店复核。未经授权不要开始真实作业。<p><a href="setup.md">搭建顺序</a>　<a href="bindings.json">空白绑定</a>　<a href="rounds.tsv">两轮逐站记录</a>　<a href="adoption.json">逐席迁移</a></p></section><h2>经营分工</h2>''']
    for s in team["stores"]:
        parts.append(f'<p><b>{esc(s["place"])} · {esc(s["owner"])}</b>　{esc(s["window"])}　{esc(s["limits"])}</p>')
    parts.append("<h2>按席位查看任务与训练</h2>")
    for n,card in cards.items():
        parts.append(f'<details><summary>{n}　{esc(card["title"])}</summary><p>{esc(card["job"])}</p><p><a href="seats/{n}/role.md">岗位正文</a>　<a href="seats/{n}/training.md">训练卡</a>　<a href="seats/{n}/practice.md">20 道实训</a></p>')
        for idx,owner,title,input_,method,test in rows[1:]:
            if owner==n:
                parts.append(f'<p><b>{esc(idx)}　{esc(title)}</b><br>{esc(input_)}。{esc(method)}。<br><small>{esc(test)}</small></p>')
        parts.append("</details>")
    parts.append("<h2>空间结构</h2><section>")
    for w in workspace_blueprint(team):
        parts.append(f'<p><a href="spaces/{esc(w["key"])}.json">{esc(w.get("title","门店 "+w["key"]))}</a>　{esc("、".join(w.get("fields", w.get("pages",{}))))}</p>')
    return "".join(parts)+"</section></html>\n"


def package(team,cards,rows):
    files = {"index.html":preview(team,cards,rows), "bindings.json":dump(proof.blank(team)),
             "operations.tsv":table(rows),"plan.disabled.json":dump(team["rhythm"]),
             "routing.json":dump({"channel":team["channel"],"stores":team["stores"]})}
    for doc in ("setup","training","bridge","operations","acceptance"):
        files[doc+".md"] = (HERE/f"docs/{doc}.md").read_text(encoding="utf-8")
    curriculum = course.load(cards)
    coverage = [["岗位","专题","应有","实有","跨行业","限制或矛盾","变体","首答判分","变体判分"]]
    private = [["席位","目标","核身份","原单","受理","发送","01实收","03实收","03复算","空间重开","阻点"]]
    for n,c in cards.items():
        ops = [x for x in rows[1:] if x[1]==n]
        path = f"seats/{n}/"
        files[path+"role.md"] = card_text(n,c,team,ops)
        files[path+"training.md"] = lesson_text(n,c)
        files[path+"work.tsv"] = table([rows[0]]+ops)
        files[path+"lessons.tsv"] = table([["题号","时间","材料性质","初判","方法","保留项","原稿代号","修订代号","反例","证据","适用边界","复查日"]])
        files[f"reviewer/{n}-key.md"] = f"# {n} 首练核对\n\n{c['key']}\n"
        qs = curriculum[n]
        files[path+"practice.md"], files[f"reviewer/{n}-rubric.md"] = course.render(n,qs)
        grade = grading.blank(n,c)
        for a,q in zip(grade["groups"][0]["answers"],qs):
            a.update({k:q[k] for k in ("id","topic","crossIndustry","constraint")})
        files[f"reviewer/{n}-grade.json"] = dump(grade)
        for topic,count in c["topics"].items():
            group = [q for q in qs if q["topic"]==topic]
            coverage.append([n,topic,count,len(group)] +
                            [sum(bool(q[k]) for q in group) for k in ("crossIndustry","constraint","alt","key","altKey")])
        if n!="01":
            private.append([n,"01 原私聊"]+[""]*9)
    files["private.tsv"] = table(private)
    files["reviewer/coverage.tsv"] = table(coverage)
    for workspace in workspace_blueprint(team):
        files[f'spaces/{workspace["key"]}.json'] = dump(workspace)
    files["rounds.tsv"] = table([["轮次","地点","站点","岗位","授权别名核准","平台店号匹配","业务日","原列","单位","来源时点","首读索引","重读索引","收件","复核","空间","阻点"]]+
                                [[cycle,p,s,owner]+[""]*12 for cycle in ("R1","R2") for (p,s),owner in proof.routes(team).items()])
    files["evidence.json"] = dump({"mode":"review","customer":None,"revision":None,"day":None,"asOf":None,"tasks":[]})
    files["adoption.json"] = dump(proof.adoption_sheet())
    files["handover.tsv"] = table([["角色","范围代号","原版本","候选版本","在途原单","最近已核阶段","未决审批","未完成原因","独立复读","01确认","交接判定","回退点"]])
    files["manifest.json"] = dump({k:hashlib.sha256(v.encode()).hexdigest() for k,v in sorted(files.items())})
    return files


def verify(target,files):
    target = Path(target)
    proof.require(target.is_dir() and not target.is_symlink(),"验收对象须为真实目录")
    entries = list(target.rglob("*"))
    proof.require(not any(x.is_symlink() for x in entries),"生成物不得包含链接")
    proof.require({x.relative_to(target).as_posix() for x in entries if not x.is_dir()}==set(files),"文件清单不一致，请保留现有目录并重新生成空白版")
    for key,content in files.items():
        p = target/key
        expected = content.encode()
        proof.require(p.is_file() and p.stat().st_size == len(expected) and p.read_bytes()==expected,"生成包与空白模板不符，请不要覆盖人工记录")
    return {"files":len(files),"seats":9,"places":6,"merchantRoutes":10,"stations":14,"spaces":11,"operations":75,"practiceQuestions":180,"reviewVariants":180,"tasksEnabled":False}


def generate(target,files):
    p = Path(target)
    proof.require(HERE not in p.resolve().parents and p.resolve()!=HERE, "输出请选工具目录之外的新目录")
    proof.require(not p.exists() and not p.is_symlink(), "目标已存在，请新建另一批次")
    p.mkdir(mode=0o700,parents=True,exist_ok=False)
    for relative,content in files.items():
        q = p / relative
        q.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        with q.open("xb") as f:
            f.write(content.encode())
    return verify(p,files)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="仅离线生成和核对，不联网，不登录，不发送")
    commands = parser.add_subparsers(dest="cmd")
    commands.add_parser("demo")
    for name in ("build","verify","grade","phone","adoption"):
        sub = commands.add_parser(name)
        sub.add_argument("path",type=Path)
    audit = commands.add_parser("review")
    audit.add_argument("profile")
    audit.add_argument("evidence")
    archive = commands.add_parser("archives")
    archive.add_argument("path")
    archive.add_argument("kind",choices=["skills","training"])
    args = parser.parse_args()
    team,cards,rows = sources()
    if args.cmd in ("build","verify"):
        f = generate if args.cmd=="build" else verify
        return f(args.path,package(team,cards,rows))
    if args.cmd=="adoption":
        return proof.adoption(read(args.path))
    if args.cmd=="grade":
        return grading.evaluate(cards,read(args.path))
    if args.cmd=="review":
        return proof.reconcile(team,read(args.profile),read(args.evidence))
    if args.cmd=="phone":
        return proof.phone_evidence(read(args.path))
    if args.cmd=="archives":
        return archives_check.verify(args.path,args.kind+"-complete.zip")
    with tempfile.TemporaryDirectory() as tmp:
        result=generate(Path(tmp)/"dry", package(team,cards,rows))
    simulated = proof.reconcile(team,read(HERE/"examples/demo-profile.json"),read(HERE/"examples/demo-events.json"),mode="exercise")
    proof.require(simulated["consistent"]==1 and simulated["covered"]==2 and simulated["rows"][1]["stages"]["received01"] is False, "演练结果与预期不符")
    phone = proof.phone_evidence(read(HERE/"examples/demo-phone.json"))
    proof.require(not phone["sameBranch"] and phone["endpointsOff"],"手机反例未拦住")
    return {"mode":"仅离线演练，未接触真实账号或设备","generated":result,
            "sample": [x["status"] for x in simulated["rows"]],"phone":phone}


if __name__=="__main__":
    try:
        print(dump(main()), end="")
    except (ValueError,KeyError,TypeError,OSError,OverflowError,RecursionError) as ex:
        safe = str(ex) if type(ex) is ValueError and str(ex)[:1] and 0x4e00 <= ord(str(ex)[0]) <= 0x9fff else "文件或字段格式不符，请按本版空表重新核对"
        print("未通过。"+safe,file=sys.stderr)
        sys.exit(2)
