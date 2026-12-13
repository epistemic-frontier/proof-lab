# 用发布版 0.0.15 和 skill 重做 `cramertripp`

ProofScaffold 作者先交付，直接写 Metamath 的作者交出了更短的证明。两人各自独立修改同一份 1,769 步的原证明，首次提交均通过全库双验证。题目来自嘉敏在 PR #5535 中列出的三个后续目标。原定理给出 Cramer 坐标下标量三重积的变换律，允许行列式为零。[上游说明](https://github.com/metamath/set.mm/pull/5535#issuecomment-7614026640) · [共同题面](../assignment.txt)

| 从各自开始创作起 | A · ProofScaffold + 原生包 + skill | B · 直接写 Metamath |
| --- | ---: | ---: |
| 首次提交 | 5:50.942 | 7:17.793 |
| 首次通过 Metamath C 和 metamath-knife | **6:04.338** | **7:31.259** |
| 其中，提交后的验证 | 13.396 秒 | 13.466 秒 |
| 写完给审阅者的说明 | 6:31.044 | 7:51.939 |
| 正式提交次数 | 1 | 1 |

两名新作者使用相同的宿主模型与推理配置、不同的会话和工作目录。两人各有 15 分钟，使用 CPython 3.15.2；给两人的种子、RPN、展示文本、题面、提交脚本和两种验证器的摘要均与上一轮一致。隔离依靠独立会话和禁止查阅其他答案、联网、自动搜证明的实验约定，文件系统和计算资源共用。环境安装与输入准备在计时前完成。验收端收到候选后在原始数据库上插入作者的证明与引理，从工作目录重新验证全部定理。[实验协议](../protocol.md) · [输入、时钟与工具回执](run.json)

A 从公开 PyPI 安装 `proof-scaffold[native]==0.0.15`，在工作目录用 `skfd skill install` 安装 `proofscaffold-prove`，按 authoring 指南读取契约、用 `apply_rule` 构造推导、用 `ProofSession` 检查完整候选。主定理的 57,448 个普通 RPN 步及辅助引理的 23,488 步均由原生后端实际执行，两个回执都记录了 `last_check_backend=native`、零复用和候选哈希。B 用 Python 标准库读入证明树、选择规则并发射 Metamath。两位作者均自行生成压缩证明。[主定理本地回执](A/target-check.json) · [引理本地回执](A/helper-check.json) · [A 的作者源码](A/source/) · [B 的作者源码](B/source/)

## 人类审阅最终证明

令三行向量为 $a,b,c$，记 $D=(a\times b)\cdot c$。两份证明都识别出 Cramer 变换的三行是 $u=b\times c,\ v=c\times a,\ w=a\times b$。关键一步是把这三个余因子向量的行列式化为 $D^2$。两位作者选择不同的展开方向，全程保留原陈述及 $D=0$ 的情形。

| 展示器计量 | 原始 | A | B |
| --- | ---: | ---: | ---: |
| 主证明 | 1,769 | 316 | 162 |
| 新引理 | 0 | 412 | 101 + 73 |
| **合计** | **1,769** | **728（−58.85%）** | **336（−81.01%）** |
| 展示公式 token 总数（含引理） | 434,978 | 79,545 | 25,721 |
| 最长单步公式 token 数 | 1,454 | 1,059 | 1,059 |

- **A 的主证明**可从第 264、274、291 步开始审阅。它们分别在三个循环坐标上调用 `crosscof1i`，合起来得到 $u\times v=Dc$。随后 $w\cdot(Dc)=D^2$。新引理集中承担 412 步算术，作者将第 282 步的四次项抵消标为抽查点。[A 的说明](A/author-review.md) · [证明体](A/candidate.proof) · [引理](A/helpers.mm.txt)
- **B 的主证明**可从第 119、129、138 步对 `cof3minor` 的三次调用，以及第 158 步对 `cof3cyc` 的调用开始审阅。前者将三个带符号的余子式化为 $Da$ 的坐标，后者用循环对称性识别另一个 $D$。两个引理分别表达余子式化简与循环恒等式。[B 的说明](B/author-review.md) · [证明体](B/candidate.proof) · [引理](B/helpers.mm.txt)

独立复核从锁定的种子和归档文本重建，两份全库的目标都恰好依赖原先的 527 个 `$a` 断言（含定义、语法构造），增删集合为空。发布版自带的 mmverify 也在相同工件上独立检查了 A 的 48,704 条定理和 B 的 48,705 条定理。[mmverify 回执](mmverify.json)

展示步数包括全部新增引理，计数命令为 `SHOW PROOF /LEMMON /RENUMBER /NO_REPEATED_STEPS`。[计数、依赖和工件摘要](quality.json)

本次 A 提前 86.921 秒通过，B 少 392 步。上一轮两条路线分别是 426 步 / 5:48.953 和 784 步 / 6:52.081。本次两人独立选择了新的数学分解。两轮观察可以展示创作策略的差异；要估计 skill 对作者速度或对人类审阅时间的单独影响，还需要相应对照。[上一轮配对实验](../README.md)

## 对同一份 A 证明切换后端

计时实验结束后，从已通过全库验证的 A 工件重新导出 `cramertripp` 的普通 RPN。其 57,448 个标签的摘要、陈述与契约摘要都与 A 的创作回执相同。在同一 CPython 3.15.2 进程中，两个会话使用同一个环境，各预热一次，再交替顺序各跑六次。每次都新建 attempt，从空证明提交全部步骤，核对后端、判定与执行步数，最后回滚。环境提取与进程启动在计时区间之外。

| 相同候选 | Python | 原生 |
| --- | ---: | ---: |
| 每次实际检查步数 | 57,448 | 57,448 |
| 每次复用步数 | 0 | 0 |
| 完整局部检查耗时中位数 | 105.65 ms | 48.87 ms |

在这个候选上，原生检查约快 2.16 倍。把第一个标签换成不可见引用后，两端都在偏移 0 给出相同的 `invisible_reference` 诊断。作者的 86.921 秒交付时间差还包括数学分解、编码和验证；单次检查节约的约 57 毫秒只度量了其中一个操作。[逐次计时和判定](backend-replay.json) · [计时代码](check_backends.py)

## 本地复核

在本目录运行下列命令。将 `SETMM_REPO` 设为包含固定提交的上游仓库，`METAMATH` 和 `KNIFE` 设为验证器的绝对路径。用全新输出目录保存重建后的数据库。

```sh
git -C "$SETMM_REPO" show 3f05d244305e87f93e87341e52b96d51a757f5d7:set.mm > /tmp/cramertripp-seed.mm
python3 ../pascal_audit.py /tmp/cramertripp-seed.mm "$METAMATH" "$KNIFE" \
    --candidates . --artifacts "$OUT" > "$OUT-quality.json"
diff -u quality.json "$OUT-quality.json"
```

要复现作者脚本，准备两个干净的标准 CPython 3.15 环境。在 A 环境从 PyPI 安装 `proof-scaffold[native]==0.0.15`，B 环境只用标准库。下列脚本从种子重新导出两份公共辅助输入，核对摘要，在临时目录执行归档的作者源码，然后按字节比较各自提交的目标证明体和引理文本。

```sh
./rebuild_authors.sh /tmp/cramertripp-seed.mm "$METAMATH" "$NATIVE_PYTHON" "$DIRECT_PYTHON"
```

可用同一份已核验工件重跑后端计时。传入的摘要取自独立复核得到的 `quality.json`。

```sh
A_DIGEST=$(python3 -c 'import json; print(json.load(open("quality.json"))["outcomes"]["A"]["artifact_sha256"])')
"$NATIVE_PYTHON" -I check_backends.py "$OUT/A.mm" "$A_DIGEST" "$METAMATH"
```
