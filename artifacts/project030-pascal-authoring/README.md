# 嘉敏的 Cramer 坐标长证明：两名 agent 的重构对照

两名同配置的独立 agent 分别重写了嘉敏的 `cramertripp`。ProofScaffold 路线用 **5 分 49 秒**首次交出通过双验证的版本，直接写 Metamath 的路线用了 **6 分 52 秒**。包括新增引理，两个版本分别用 **426 步**和 **784 步**证明了原来的同一条定理。以下数据来自一次并行配对实验。

[使用发布版 0.0.15、原生后端与 skill 的第二轮独立配对实验](native-0.0.15/README.md)沿用同一题面、15 分钟预算与全库验收规则。

## 审阅最终证明

定理讨论三维 Cramer 坐标变换。设原来的三个向量为 $a,b,c$，记 $D=(a\times b)\cdot c$。变换把任意三个向量的标量三重积乘以 $D^2$。两份重构都保留了原定理的陈述、假设和不交条件，包括 $D=0$ 的退化情形。输入选自上游 PR 中明确留下的长证明。此前已完成的 `pascalbrlem36` 重构只用于校准计数。[上游 PR](https://github.com/metamath/set.mm/pull/5535) · [原作者列出的后续目标](https://github.com/metamath/set.mm/pull/5535#issuecomment-7614026640)

令 (u=b\times c\)，(v=c\times a\)，(w=a\times b\)。两位作者都把问题归结为余因子矩阵的行列式，选择了不同的计算顺序。

| 最终交付 | A · ProofScaffold | B · 直接写 Metamath |
| --- | --- | --- |
| 数学主线 | 用向量三重积公式得到 $v\times w=Da$，再计算 $u\cdot(Da)=D^2$。 | 展开一个二阶余子式，得到 $u\times v=Dc$，再计算 $(Dc)\cdot w=D^2$。 |
| 可复用引理 | `cof3dotcyc` 表述标量三重积的循环不变性，`cof3bac1` 给出向量三重积的一个坐标。主证明各调用三次。 | `cof3minor1` 给出余因子恒等式的一个坐标，主证明按三种循环顺序调用。 |
| 建议人类抽查的位置 | 主证明第 92、159、203 步的三次坐标应用，以及最后如何提出公因子 $D$。 | 主证明第 288、298、309 步的三次余子式应用，以及循环换序后如何恢复同一个 $D$。 |
| 最终材料 | [作者说明](A/author-review.md) · [引理](A/helpers.mm.txt) · [证明体](A/candidate.proof) | [作者说明](B/author-review.md) · [引理](B/helpers.mm.txt) · [证明体](B/candidate.proof) |

| 检查项 | 原始证明 | A | B |
| --- | ---: | ---: | ---: |
| 目标定理展示步骤 | 1,769 | 249 | 356 |
| 新增引理展示步骤 | 0 | 97 + 80 | 428 |
| 总展示步骤 | 1,769 | 426（−75.9%） | 784（−55.7%） |
| 所有展示公式的 token 总数 | 434,978 | 30,684 | 90,559 |
| 最长单步公式的 token 数 | 1,454 | 1,059 | 1,059 |
| 目标证明体字节数¹ | 37,010 | 4,998 | 7,285 |
| 新增引理声明及证明字节数 | 0 | 3,886 | 7,941 |

¹ 从 `$=` 到 `$.` 之间取原始字节，去除两端空白。步骤和公式数来自同一版本的 Metamath C 展示器，合计包含任务新引入的全部引理。两份证明都只用乘加、恒等变形与既有变换定理，保留了奇异情形。复用次数是当前证明中的实测值。未来跨定理的复用和人类阅读时间尚待观察。

## 完成速度与 API 使用

| 从首次终端操作起计时 | A | B |
| --- | ---: | ---: |
| 首次提交候选 | 5:34.435 | 6:04.395 |
| 首次提交合格版本 | 5:34.435 | 6:37.291 |
| 合格版本两项全库验证耗时 | 14.518 秒 | 14.790 秒 |
| 首次取得验收结果 | **5:48.953** | **6:52.081** |
| 写完供人审阅的证明说明 | 6:18.364 | 7:09.549 |
| 正式提交次数 | 1 | 2 |

A 用 ProofScaffold 提取契约、检查规则应用、填充目标并提交局部证明，自行编写了压缩编码。它在读取现有压缩库和检查单步时使用了私有接口 `TheoremSlice._scan` 与 `_advance`。若要把这个流程交给其他 agent，最直接的 API 改进是给这两项操作提供带签名和诊断的公共入口。[A 的创作代码](A/authoring-source.txt)

B 自行用 Python 标准库解析帧、操作 RPN 和写出 Metamath。第一次提交遗漏了压缩证明隐式假设表中的变量 `j`；修正编码后通过。两组都能使用文本脚本和独立验证器。一轮中 A 提前 63.128 秒通过，时间包含阅读、创作、修复和提交后的检查。两名作者选择了不同的分解，实际差距同时包含工具和证明策略的影响。[B 的创作代码](B/authoring-source.txt) · [计时记录与工具摘要](run.json)

## 独立复核

对固定输入，复核器只替换 `cramertripp` 的证明体，并在它前面插入有界作用域的已证引理。它对完整数据库执行 Metamath C 与 metamath-knife，重新统计证明，并比较目标实际依赖的全部 `$a`（包括语法构造和定义）。两份结果使用的 527 个 `$a` 与原证明逐项一致。计时结束后，ProofScaffold 的内置 mmverify 也分别验证了同一份 A、B 全库字节。原始数据库与两份结果的 SHA-256、统计及依赖差异都在机器可读回执中。[最终复核数据](quality.json) · [计时实验约定](protocol.md)

用保存的两个最终证明即可复核，无需运行模型。从此目录执行以下命令，其中 `SETMM_REPO` 指向含所列提交的上游 Git 仓库，`METAMATH` 与 `KNIFE` 指向两个验证器，`OUT` 是用于保存两个完整数据库的输出目录。

```sh
git -C "$SETMM_REPO" show 3f05d244305e87f93e87341e52b96d51a757f5d7:set.mm > /tmp/pascal-5535-seed.mm
python3 pascal_audit.py /tmp/pascal-5535-seed.mm "$METAMATH" "$KNIFE" --artifacts "$OUT" > /tmp/pascal-quality.json
diff -u quality.json /tmp/pascal-quality.json
```

## 使用公开 API 重放 A 路线

归档中的作者脚本调用了两个内部函数。重放补丁用 `TheoremSlice.for_authoring` 从固定数据库读取可见规则，用 `apply_rule` 对有序操作数做单步推导。原脚本探测过四个在该输入中找不到的标签，重放时从探测列表中移除了它们。目标和两个辅助引理的创作代码沿用计时实验的原稿。[迁移补丁](A/public-api.patch) · [ProofScaffold 接口变更](https://github.com/epistemic-frontier/proof-scaffold/pull/98)

从本目录运行下面的命令。`METAMATH` 是官方 C 验证器的路径，种子文件取自上一节的固定提交。脚本重新导出原始 RPN 并核对两份输入摘要，从归档恢复作者源码，应用补丁后逐字节比较最终证明体与辅助引理。

```sh
uv venv /tmp/pascal-public-api-env
uv pip install --python /tmp/pascal-public-api-env/bin/python \
  'proof-scaffold @ git+https://github.com/epistemic-frontier/proof-scaffold.git@64b49463849c1d886b409a1539a06be1f5f24ff1'
A/replay-public-api.sh /tmp/pascal-5535-seed.mm "$METAMATH" /tmp/pascal-public-api-env/bin/python
```

这次兼容性重放得到同一个全库 SHA-256 `a9396a6db827a350859e0b5cd053719fb2ee12b41f846bbbb075a13e029b355e`。Metamath C、metamath-knife 和 mmverify 均通过。显示步数为主定理 249 步，加上两个引理的 97 步和 80 步，共 426 步。上表的创作耗时取自首次独立试验。

## 多作者协作实验

同一条 `cramertripp` 也用于测量 1、2、3、5 名作者合作重构一份证明的用时。新实验固定使用 ProofScaffold 0.0.15、原生包和发布的 skill，保留了各组的最终证明、全库验证与作者交接计时。[实验报告与重放方法](teams-0.0.15/README.md)
