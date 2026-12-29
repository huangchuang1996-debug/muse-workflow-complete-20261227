"""Run offline with python3 -B run_tests.py."""
import hashlib
import json
import runpy
import sys
import tempfile
import unittest
from copy import deepcopy
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch
import archives_check
import grading
import course
import proof
import rebuild as tool

HERE = Path(__file__).resolve().parent
Inbox = runpy.run_path(str(HERE/"owner_desk"/"verify.py"),run_name="desk_tests")["Inbox"]


def fixture(name):
    return tool.read(HERE / f"examples/demo-{name}.json")


class Kit(unittest.TestCase):
    def setUp(self):
        self.team, self.cards, self.rows = tool.sources()
        self.files = tool.package(self.team,self.cards,self.rows)

    def test_demo(self):
        with patch.object(sys, "argv", ["rebuild.py","demo"]):
            result = tool.main()
        self.assertIs(result["generated"]["tasksEnabled"],False)
        self.assertFalse(result["phone"]["sameBranch"])

    def test_duplicate_key(self):
        with self.assertRaises(ValueError):
            json.loads('{"day":1,"day":2}',object_pairs_hook=tool.no_duplicates)

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"out"
            self.assertEqual(tool.generate(path,self.files)["files"],len(self.files))
            with self.assertRaises(ValueError):
                tool.generate(path,self.files)
            (path/"bindings.json").write_text("changed")
            with self.assertRaises(ValueError):
                tool.verify(path,self.files)

    def test_unexpected_file(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"out"
            tool.generate(path,self.files)
            (path/"unplanned.txt").touch()
            with self.assertRaises(ValueError):
                tool.verify(path,self.files)

    def test_manifest(self):
        roll = json.loads(self.files["manifest.json"])
        self.assertEqual(set(roll),set(self.files)-{"manifest.json"})
        for k,digest in roll.items():
            self.assertEqual(digest,hashlib.sha256(self.files[k].encode()).hexdigest())

    def test_page_links(self):
        class Links(HTMLParser):
            def __init__(self):
                super().__init__()
                self.targets = []
            def handle_starttag(self, tag, attrs):
                if tag=="a":
                    self.targets.append(dict(attrs)["href"])
        index = Links()
        index.feed(self.files["index.html"])
        self.assertTrue(index.targets)
        self.assertLessEqual(set(index.targets),set(self.files))

    def test_seat_tasks(self):
        codes = []
        for n in self.cards:
            assigned = self.files[f"seats/{n}/work.tsv"].splitlines()[1:]
            self.assertTrue(assigned)
            self.assertTrue(all(row.split("\t")[1]==n for row in assigned))
            self.assertNotIn(self.cards[n]["key"],self.files[f"seats/{n}/training.md"])
            codes += [r.split("\t")[0] for r in assigned]
            self.assertEqual(len(json.loads(self.files[f"reviewer/{n}-grade.json"])["groups"][0]["answers"]),20)
        self.assertEqual(sorted(codes),[x[0] for x in self.rows[1:]])

    def test_no_production_data(self):
        p=json.loads(self.files["bindings.json"])
        self.assertEqual(len(p["bindings"]),14)
        self.assertIsNone(p["customer"])
        self.assertTrue(all(not b["verified"] and b["account"] is None and b["branch"] is None and b["label"] is None for b in p["bindings"]))
        self.assertEqual(len(self.files["rounds.tsv"].splitlines()),29)
        self.assertNotIn("DEMO_M","".join(self.files.values()))

    def test_shared_space(self):
        spaces = tool.workspace_blueprint(self.team)
        self.assertEqual(len(spaces),11)
        shared = [x for x in spaces if x["key"]=="E"][0]
        self.assertEqual(shared["places"],["E1","E2"])
        self.assertFalse(shared["allowBrandTotal"])
        self.assertTrue(shared["clearOnSwitch"])
        self.assertTrue(all(s["data"]==[] for s in spaces))

    def test_disabled_and_private(self):
        self.assertEqual(self.team["channel"]["summary"],["01","03"])
        self.assertFalse(self.team["channel"]["group"])
        self.assertFalse(self.team["rhythm"]["active"])
        self.assertEqual(self.team["rhythm"]["live01"]["phases"][1],"首检")
        self.assertIn("提前取样",self.files["seats/07/role.md"])


class Practice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.team,cls.cards,cls.rows = tool.sources()
        cls.files=tool.package(cls.team,cls.cards,cls.rows)
        cls.qs=course.load(cls.cards)

    def test_profile_matches_every_job(self):
        self.assertEqual(sum(map(len,self.qs.values())),180)
        for seat,questions in self.qs.items():
            items=json.loads(self.files[f"reviewer/{seat}-grade.json"])["groups"][0]["answers"]
            self.assertEqual([(x["id"],x["topic"]) for x in items],
                             [(x["id"],x["topic"]) for x in questions])
            self.assertTrue(all(x["points"]==[None]*5 and not x["locked"] for x in items))
            for topic,count in self.cards[seat]["topics"].items():
                self.assertEqual(sum(x["topic"]==topic for x in questions),count)
            for tag in ("constraint","crossIndustry"):
                self.assertGreaterEqual(sum(x[tag] for x in questions),4)

    def test_solutions_isolated(self):
        all_student="".join(v for k,v in self.files.items() if k.startswith("seats/"))
        for seat,questions in self.qs.items():
            lesson=self.files[f"seats/{seat}/practice.md"]
            rubric=self.files[f"reviewer/{seat}-rubric.md"]
            for item in questions:
                self.assertEqual(lesson.count(item["prompt"]),1)
                for name in ("key","alt","altKey"):
                    self.assertIn(item[name],rubric)
                    self.assertNotIn(item[name],all_student)

    def test_subjects_do_not_leak_across_seats(self):
        for seat,questions in self.qs.items():
            visible=self.files[f"seats/{seat}/practice.md"]
            self.assertEqual(visible.count("## Q"),20)
            for other,items in self.qs.items():
                if seat!=other:
                    self.assertFalse(any(q["prompt"] in visible for q in items))

    def test_guard_poor_set(self):
        lines=course.SOURCE.read_text(encoding="utf-8").splitlines()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"input"
            for corrupted in (lines[:-1],lines+[lines[1]],
                              [line.replace("01-01|1|","01-01|2|") for line in lines],
                              [line.replace("|X|","|-|").replace("|XL|","|L|") for line in lines],
                              [line.rsplit("|",1)[0] if line.startswith("02-04|") else line for line in lines]):
                p.write_text("\n".join(corrupted),encoding="utf-8")
                with self.assertRaises(ValueError):
                    course.load(self.cards,p)

    def test_coverage(self):
        rows=self.files["reviewer/coverage.tsv"].splitlines()[1:]
        cols=[x.split("\t") for x in rows]
        for idx in [2,3,6,7,8]:
            self.assertEqual(sum(int(row[idx]) for row in cols),180)

    def test_only_owner_escalates_to_owner(self):
        text=self.files["seats/01/role.md"]
        self.assertNotIn("交 01",text)
        self.assertIn("直接在本桌面 GPT 主聊天交机主决定",text)
        for n in self.cards:
            if n!="01":
                self.assertIn("沿原私聊交 01",self.files[f"seats/{n}/role.md"])


class Entries(unittest.TestCase):
    def setUp(self):
        self.team,_,_ = tool.sources()
        self.p, self.q = fixture("profile"),fixture("events")
        self.row = self.q["tasks"][0]

    def result(self):
        return proof.reconcile(self.team,self.p,self.q,mode="exercise")

    def stopped(self):
        result = self.result()
        self.assertEqual(result["consistent"],0)
        self.assertTrue(result["rows"][0].get("blocked"))

    def test_no_crossing(self):
        with self.assertRaises(ValueError):
            proof.reconcile(self.team,self.p,self.q)

    def test_one_good_one_unreceived(self):
        res = self.result()
        self.assertEqual(res["consistent"],1)
        self.assertEqual(len(res["missing"]),12)
        self.assertEqual(res["rows"][0]["kind"],"raw")
        self.assertTrue(res["rows"][1]["paired"])
        self.assertFalse(res["rows"][1]["stages"]["received01"])

    def test_block_single_station(self):
        self.q["tasks"][1]["reads"][0]["origin"]="archive"
        self.assertEqual(self.result()["consistent"],1)

    def test_bad_second_read(self):
        original=deepcopy(self.row["reads"][1])
        for k,v in {"day":"2029-10-31","place":"E1","account":"OTHER","branch":"SHARED",
                    "customer":"OTHER","owner":"03","label":"实付金额","logged":False,"origin":"storage",
                    "site":"dianping","unit":"单","revision":True,"task":"SOME-TASK",
                    "value":"160.251","source":self.row["reads"][0]["source"],
                    "at":self.row["reads"][0]["at"],"by":"entry"}.items():
            with self.subTest(k=k):
                self.row["reads"][1]=dict(original,**{k:v})
                self.stopped()

    def test_cross_customer(self):
        self.q["customer"]="UNKNOWN"
        with self.assertRaises(ValueError):
            self.result()

    def test_repeated_task(self):
        self.q["tasks"].append(deepcopy(self.row))
        with self.assertRaises(ValueError):
            self.result()

    def test_reused_platform_store(self):
        a, b=self.p["bindings"][-2:]
        for row in (a,b):
            row.update(account="SHARED",branch="SAME",label="意向成交金额",verified=True)
        with self.assertRaises(ValueError):
            self.result()
        b["branch"]="OTHER"
        self.assertEqual(self.result()["consistent"],1)

    def test_same_day_unfinished(self):
        self.row["reads"][0]["at"]=self.p["day"]+"T20:00:00+08:00"
        self.stopped()

    def test_replay_or_false_receipt(self):
        a = self.row["trail"]
        for idx,k,v in [(1,"who","01"),(2,"route","group"),(3,"refs",[]),(4,"who","02"),
                        (5,"source",a[4]["source"]),(5,"value","0"),(6,"value","160.26"),
                        (6,"at","2030-03-02T10:05:00+08:00")]:
            with self.subTest((idx,k)):
                old = a[idx][k]
                a[idx][k]=v
                self.stopped()
                a[idx][k]=old

    def test_missing_receipt(self):
        self.row["trail"].pop(3)
        self.stopped()

    def test_pre_read_acceptance(self):
        self.row["trail"]=self.row["trail"][:2]
        for i in (1,0):
            self.row["reads"]=self.row["reads"][:i]
            status=self.result()["rows"][0]
            self.assertEqual(status["readCount"],i)
            self.assertTrue(status["stages"]["request"] and status["stages"]["accept"])
            self.assertFalse(status["paired"] or status["stages"]["sent"])

    def test_conflict_keeps_earlier_evidence(self):
        self.row["trail"][-1]["value"]="160.26"
        status=self.result()["rows"][0]
        self.assertTrue(status["blocked"] and status["stages"]["recomputed"])
        self.assertFalse(status["stages"]["displayed"])

    def test_confirmation_blocks_send(self):
        self.row["trail"]=self.row["trail"][:2]
        row = self.result()["rows"][0]
        self.assertTrue(row["stages"]["accept"])
        self.assertFalse(row["stages"]["sent"])

    def test_ambiguous_amount(self):
        for v in (None,False,0,2.1,"-5","3e4","0.001","0,1","1元"):
            with self.assertRaises(ValueError):
                proof.money(v)
        self.assertEqual(proof.money("0.00"),0)
        self.assertEqual(proof.money("5.2"),520)

    def test_overlap(self):
        self.assertFalse(proof.prior_period("2030-04-08","2030-04-14","2030-04-02","2030-04-08"))
        self.assertTrue(proof.prior_period("2030-04-08","2030-04-14","2030-04-01","2030-04-07"))

    def test_ad_dates(self):
        self.assertEqual(proof.ad_window("2032-06-30")[0],"2032-02-29")
        self.assertEqual(proof.ad_window("2030-01-31")[0],"2029-09-30")

    def test_social(self):
        self.assertEqual([proof.social_reply_count(n,0) for n in (2,3,7,8,10)],[0,1,1,2,2])
        self.assertEqual(proof.social_reply_count(10,3),0)
        with self.assertRaises(ValueError):
            proof.social_reply_count(10,11)


class Phone(unittest.TestCase):
    def test_four_sources(self):
        for site in ("meituan","dianping","douyin","xiaohongshu"):
            s=fixture("phone")
            for row in [s,s["first"],s["detail"]]:
                row["site"]=site
            self.assertFalse(proof.phone_evidence(s)["sameBranch"])
            s["first"]["branch"]=s["detail"]["branch"]
            self.assertTrue(proof.phone_evidence(s)["sameBranch"])

    def test_no_unsafe_sampling(self):
        for k,v in [("locked",True),("human",True),("challenge",True),("exclusive",False),("expires","2030-03-01")]:
            with self.assertRaises(ValueError):
                proof.phone_evidence(dict(fixture("phone"),**{k:v}))

    def test_separate_proofs(self):
        s = fixture("phone")
        s["home"]=False
        result = proof.phone_evidence(s)
        self.assertFalse(result["homeVerified"])
        self.assertTrue(result["endpointsOff"])
        s["detail"]["source"]=s["first"]["source"]
        with self.assertRaises(ValueError):
            proof.phone_evidence(s)


class Training(unittest.TestCase):
    def setUp(self):
        _,self.cards,_=tool.sources()

    def batch(self,n="01"):
        pack=grading.blank(n,self.cards[n])
        template=pack["groups"][0]
        pack["groups"]=[]
        for num in range(4):
            group=deepcopy(template)
            d=(1,2,3,5)[num]
            group.update(started=f"2030-01-{d:02d}T10:00:00+08:00",finished=f"2030-01-{d:02d}T12:00:00+08:00",
                         playback=True,creativeCheck=True,kind="retest" if num==3 else "practice")
            for j,a in enumerate(group["answers"]):
                a.update(id=f"Q{num}-{j}",crossIndustry=j<4,constraint=j>=16,locked=True,critical=False,points=[2]*5)
            for item in group["artifacts"]:
                item["checked"]=True
            pack["groups"].append(group)
        return pack

    def test_every_role(self):
        for n in self.cards:
            result = grading.evaluate(self.cards,self.batch(n))
            self.assertTrue(result["passedRetest"] and result["needsIndependentReview"])

    def test_too_early(self):
        p=self.batch()
        p["groups"][-1]["started"]="2030-01-04T11:59:59+08:00"
        with self.assertRaises(ValueError):
            grading.evaluate(self.cards,p)

    def test_unlocked_or_reused(self):
        for k,v in (("locked",False),("id","Q0-0"),("points",[True]*5)):
            p=self.batch()
            p["groups"][-1]["answers"][0][k]=v
            with self.assertRaises(ValueError):
                grading.evaluate(self.cards,p)

    def test_red_line(self):
        p=self.batch()
        p["groups"][-1]["answers"][2]["critical"]=True
        self.assertFalse(grading.evaluate(self.cards,p)["passedRetest"])

    def test_artifact_missing(self):
        p=self.batch("04")
        p["groups"][-1]["artifacts"][0]["checked"]=False
        self.assertFalse(grading.evaluate(self.cards,p)["passedRetest"])

    def test_threshold(self):
        p=self.batch()
        for i in range(2):
            p["groups"][-1]["answers"][i]["points"]=[2,2,2,2,0]
            self.assertEqual(grading.evaluate(self.cards,p)["passedRetest"],i==0)


class Migration(unittest.TestCase):
    def setUp(self):
        self.book = proof.adoption_sheet()
        self.r=self.book["roles"][6]
        self.r.update(verifiedOwner=True,verifiedSeat=True,unchangedPermissions=True,
                      oldGroupRule=False,delivered=True,acceptedNewRoute=True,
                      reopened=True,confirmationVisible=True)

    def test_sent_but_not_adopted(self):
        self.r["acceptedNewRoute"]=False
        answer=proof.adoption(self.book)["07"]
        self.assertTrue(answer["dedupe"] and answer["confirmationStillVisible"])
        self.assertFalse(answer["resend"])
        self.assertIn("采用待证",answer["status"])

    def test_old_inbox_and_permissions(self):
        self.r["oldGroupRule"]=True
        self.assertIn("冲突",proof.adoption(self.book)["07"]["status"])
        self.r["unchangedPermissions"]=False
        self.assertIn("停止",proof.adoption(self.book)["07"]["status"])

    def test_every_role(self):
        states=proof.adoption(self.book)
        self.assertEqual(len(states),9)
        self.assertIn("重开已登记",states["07"]["status"])
        self.assertTrue(all(not s["resend"] for s in states.values()))
        self.r["channel"]="group"
        with self.assertRaises(ValueError):
            proof.adoption(self.book)

    def test_reopen(self):
        self.r["reopened"]=None
        self.assertIn("重开复读待证",proof.adoption(self.book)["07"]["status"])


class Parts(unittest.TestCase):
    def test_mini_volumes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            spec={"check.zip":(2,4,hashlib.sha256(b"ABCD").hexdigest())}
            first,second = [root/f"check.zip.part0{i}" for i in [0,1]]
            first.write_bytes(b"AB")
            with self.assertRaises(ValueError):
                archives_check.verify(root,"check.zip",spec)
            second.write_bytes(b"CD")
            self.assertTrue(archives_check.verify(root,"check.zip",spec)["intact"])
            second.write_bytes(b"DC")
            with self.assertRaises(ValueError):
                archives_check.verify(root,"check.zip",spec)
            self.assertFalse((root/"check.zip").exists())


if __name__=="__main__":
    unittest.main()
