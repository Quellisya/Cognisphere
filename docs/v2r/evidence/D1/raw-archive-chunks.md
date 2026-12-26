# D1 超过 GitHub 单文件上限的原始录像归档

四个 R06/R07 原始 Chrome CDP ZIP 大于 GitHub 单文件上限。它们在本地及持久 R07 备份中按原始字节保留；不删、不重压缩、不改原始 SHA-256 或失败记录，也不启用额外收费的 Git LFS。

Git 记录 [原件和分片 SHA-256/大小清单](raw-archive-chunks.json) 以及不超过 40 MiB 的顺序二进制分片。分片不是新的编码或独立 ZIP，按清单顺序连接恰好恢复原始 ZIP 字节。R06/R07 原证据清单仍引用完整原路径和原 SHA，不被替换。仅上述四个完整本地原件路径被精确 Git 忽略，其余录像和所有证据照常追踪。

在仓库根执行：

```powershell
python qa/d1_restore_raw_evidence.py
python qa/d1_restore_raw_evidence.py --restore
```

第一条只校验所有分片和完整合成摘要，若原件已经存在还会校验其内容；第二条在原路径缺失时重组，不覆盖任何现有文件。如需独立路径验证，可以执行 `python qa/d1_restore_raw_evidence.py --restore-to <新目录>`。重组后和原 R06/R07 证据清单逐字节一致，仍保留真实 R06 部分失败和 R07 岩谷桥缺席 exit1。
