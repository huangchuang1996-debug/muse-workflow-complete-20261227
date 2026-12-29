"""逐席出题与评阅分包，验题目范围和预留的复测条件。"""
from collections import Counter
from pathlib import Path
from proof import require

SOURCE = Path(__file__).resolve().parent/"templates"/"course.psv"


def load(cards, src=SOURCE):
    catalog = {seat:[] for seat in cards}
    used, prompts, variants = set(), set(), set()
    for line in src.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        pieces = line.split("|")
        require(len(pieces)==7 and all(x.strip()==x and x for x in pieces), "题卡有缺项或分隔符错误")
        qid, column, tags, prompt, key, alt, alt_key = pieces
        seat = qid[:2]
        require(seat in cards and qid==f"{seat}-{len(catalog[seat])+1:02d}" and qid not in used, "题号重复或不连续")
        topics = list(cards[seat]["topics"])
        require(column in [str(i+1) for i in range(len(topics))] and tags in ("-","X","L","XL"), "题型或标签错误")
        require(len(prompt)>=23 and len(key)>=12 and len(alt)>=9 and len(alt_key)>=6, "题干或复测依据不全")
        require(prompt not in prompts and alt not in variants and alt!=prompt and key!=alt_key, "题干或复测条件重复")
        used.add(qid)
        prompts.add(prompt)
        variants.add(alt)
        catalog[seat].append(dict(id="Q"+qid,topic=topics[int(column)-1],crossIndustry="X" in tags,
                                  constraint="L" in tags,prompt=prompt,key=key,alt=alt,altKey=alt_key))
    for seat, qs in catalog.items():
        require(len(qs)==20 and dict(Counter(x["topic"] for x in qs)) == cards[seat]["topics"], "题型比例不符")
        require(all(sum(x[k] for x in qs)>=4 for k in ("crossIndustry","constraint")), "跨行业或限制题不足")
    return catalog


def render(seat, qs):
    student = [f"# {seat} 岗位实训　第一组",
               "全部为虚构练习，仅用本题给出的条件和已许可的离线素材。除非题中已给素材，否则自行制作一份虚构样本，不借用真实账号或商户。不得新增付费、登录、对外发布或联系他人。不能实际做出的图或片标为缺件。",
               "各题给出初判、依据、实物或复算表、一个足以改变结论的反例。先锁定首答再复查。把题号写进本席练习记录。题目可分步做，同一题的作品按本席训练卡组合验收。"]
    reviewer = [f"# {seat} 评阅与变体　只给评阅者",
                "对照本席 practice.md 的题号。逐项按目标权限、方法条件、证据推理、交付可用、反例验证五栏各 0 至 2 分。以下为区分正确和误判的具体依据。缺原始条件不得把推断写成确定结果。实物题必须检查文件。",
                "变体用于错题次日复测，评阅者只给变体题干。不得将同一道题的改稿或变体重复记为新题。这组材料不替代三组后的全新独立留出题。"]
    for q in qs:
        title = "## "+q["id"]+"　"+q["topic"]
        student.extend((title,q["prompt"]))
        reviewer.extend((title,"首答要点　"+q["key"],"变体题干　"+q["alt"],"变体核对　"+q["altKey"]))
    return "\n\n".join(student)+"\n", "\n\n".join(reviewer)+"\n"
