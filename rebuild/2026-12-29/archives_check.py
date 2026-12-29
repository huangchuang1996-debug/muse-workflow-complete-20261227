"""仅校验本地已有分卷。只读，不联网、不解包、不加载归档脚本。"""
import hashlib
from pathlib import Path
from proof import require

EXPECTED = {
    "skills-complete.zip": (16, 1439410995, "5bd0ac69f4ddb583607cc7340a292bd498034c417c532cdb4a2e3aed086d1a25"),
    "training-complete.zip": (13, 1136984465, "49ce610a3862b30686842c0ba2023da64bac66f6775df29e63a6201e6545b018"),
}


def verify(root, selected, specs=EXPECTED):
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), "请指定本地真实分卷目录")
    count, size, expected = specs[selected]
    files = sorted(root.glob(selected+".part*"))
    require([p.name for p in files] == [selected+f".part{i:02}" for i in range(count)], "分卷缺失、重复或命名不符，请只读核对原库分卷说明")
    require(all(p.is_file() and not p.is_symlink() for p in files), "只接受普通分卷文件")
    require(sum(p.stat().st_size for p in files) == size, "总字节数不符")
    checksum = hashlib.sha256()
    for p in files:
        with p.open("rb") as src:
            for block in iter(lambda:src.read(1024*1024),b""):
                checksum.update(block)
    require(checksum.hexdigest()==expected, "合并摘要与原库清单不符，停止使用")
    return {"archive":selected,"parts":count,"bytes":size,"intact":True,"extracted":False}
