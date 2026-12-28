# 分卷合并

两包超过 GitHub 单文件 100MB 上限，以 90MB 分卷存于 archives/。合并：

```bash
cat archives/skills-complete.zip.part* > skills-complete.zip
cat archives/training-complete.zip.part* > training-complete.zip
sha256sum skills-complete.zip training-complete.zip
```

哈希与 MANIFEST.md 对照一致后再解压。技能包解压到 ~/workspace/custom-skills 的上级目录，训练包解压到 ~/workspace/training/。
