"""将真实实验结果填入给定模板副本；不修改 materials 原件。"""
from pathlib import Path
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parent
R = json.loads((ROOT / "results/results.json").read_text(encoding="utf-8"))
CODE = (ROOT / "homework3.py").read_text(encoding="utf-8").splitlines()


def listing(begin, end, caption):
    first = next(i for i, s in enumerate(CODE, 1) if s == f"# {begin}") + 1
    last = next(i for i, s in enumerate(CODE, 1) if s == f"# {end}") - 1
    return (r"\lstinputlisting[language=Python,basicstyle=\ttfamily\scriptsize,"
            rf"firstline={first},lastline={last},caption={{{caption}}}]{{homework3.py}}")


def figure(name, caption, width="\\linewidth"):
    return (r"\begin{figure}[H]\centering" + "\n" +
            rf"\includegraphics[width={width}]{{figures/{name}.pdf}}" + "\n" +
            rf"\caption{{{caption}}}\end{{figure}}" + "\n")


def table(headers, rows, fmt=None):
    fmt = fmt or "l" * len(headers)
    return (rf"\begin{{center}}\small\begin{{tabular}}{{{fmt}}}\toprule" + "\n" +
            " & ".join(headers) + r"\\\midrule" + "\n" +
            "\n".join(" & ".join(str(x) for x in row) + r"\\" for row in rows) +
            "\n" + r"\bottomrule\end{tabular}\end{center}" + "\n")


q2 = r"""
使用 \texttt{load\_iris}，以随机种子42进行分层的 $8:2$ 划分。训练集120个样本，每类40个；测试集30个样本，每类10个。所有配置共用这一划分。
标准化为 $\widetilde x_j=(x_j-\mu_j)/s_j$，其中均值和标准差仅由训练集计算，再应用于测试集。标签转换成三维独热编码 $Y$。

对于一个实际大小为 $B$ 的小批量，令 $X\in\mathbb R^{B\times4}$，隐藏层宽度为 $h$。参数维度为
$W_1\in\mathbb R^{4\times h}$、$b_1\in\mathbb R^{1\times h}$、$W_2\in\mathbb R^{h\times3}$、$b_2\in\mathbb R^{1\times3}$，前向计算为
\[
Z_1=XW_1+b_1,\quad H=\max(0,Z_1),\quad Z_2=HW_2+b_2.
\]
偏置按行广播。为避免指数溢出，每个样本先减去其最大输出：
\[
U_{ik}=(Z_2)_{ik}-\max_j(Z_2)_{ij},\quad
\log P_{ik}=U_{ik}-\log\sum_{j=1}^3 e^{U_{ij}},\quad
P_{ik}=e^{\log P_{ik}}.
\]
交叉熵直接由稳定的对数概率计算，无须对已下溢成零的概率再取对数：
\[
\mathcal L=-\frac1B\sum_{i=1}^{B}\sum_{k=1}^3Y_{ik}\log P_{ik}.
\]
结合 Softmax 和交叉熵，手写反向传播为
\[
\begin{aligned}
D_2&=(P-Y)/B,\\
\nabla_{W_2}\mathcal L&=H^\top D_2,&
\nabla_{b_2}\mathcal L&=\sum_{i=1}^B(D_2)_{i,:},\\
D_1&=(D_2W_2^\top)\odot\mathbf1[Z_1>0],\\
\nabla_{W_1}\mathcal L&=X^\top D_1,&
\nabla_{b_1}\mathcal L&=\sum_{i=1}^B(D_1)_{i,:}.
\end{aligned}
\]
先用更新前的参数计算全部梯度，再统一执行 $\theta\leftarrow\theta-\eta\nabla_\theta\mathcal L$。
两层权重均采用 Xavier 均匀初始化
\[
W_{ij}\sim\mathcal U\left(-\sqrt{\frac6{n_{\rm in}+n_{\rm out}}},
\sqrt{\frac6{n_{\rm in}+n_{\rm out}}}\right),\qquad b=0.
\]
每轮先打乱120个训练样本，批量大小16，最后一批为8，训练200个 epoch。
梯度除以当前批量的实际大小，最后一批不错误地除以16。
"""
q2 += listing("BEGIN_NUMPY_NETWORK", "END_NUMPY_NETWORK", "NumPy 网络及手写反向传播")
q2 += r"""
\subsection*{2. 隐藏层规模比较}
固定学习率 $\eta=0.1$，比较 $h=4,8,16$；其余设置相同。
参数总数为 $4h+h+3h+3=8h+3$。表中损失为轮末完整训练集的平均交叉熵；准确率单位为百分比。
"""
q2 += table(["$h$", "参数量", "训练损失", r"训练准确率(\%)", r"测试准确率(\%)"],
            [[r["hidden"], r["parameters"], f'{r["train_loss"]:.5f}',
              f'{r["train_accuracy"]*100:.2f}', f'{r["test_accuracy"]*100:.2f}'] for r in R["iris"][:3]])
q2 += figure("iris_width", "不同隐藏层宽度的训练损失和训练准确率；学习率固定为0.1。")
q2 += r"""
从4到8个隐藏节点，最终训练损失下降，训练准确率提高；扩大到16个节点后，训练损失进一步减小，但训练准确率并未再提高，测试准确率也未继续提高。较宽网络具有更强的表示能力和更多参数，却不保证更好的泛化。

\subsection*{3. 学习率比较}
固定 $h=8$，比较 $\eta=0.01,0.1,1$。三次训练从完全相同的初始参数开始，使用相同的每轮洗牌顺序。
"""
q2 += table([r"$\eta$", "训练损失", r"训练准确率(\%)", r"测试准确率(\%)"],
            [[f'{r["lr"]:g}', f'{r["train_loss"]:.5f}', f'{r["train_accuracy"]*100:.2f}',
              f'{r["test_accuracy"]*100:.2f}'] for r in sorted(
                  [v for v in R["iris"] if v["hidden"] == 8], key=lambda v: v["lr"])])
q2 += figure("iris_lr", "隐藏层固定8节点时，不同学习率的完整训练集曲线。")
q2 += r"""
$\eta=0.01$ 的更新较小，下降较慢，第20轮损失仍为0.49927，200轮后为0.13243；$\eta=0.1$ 在第20轮已经降至0.13223，最终为0.04431，在本次训练中兼顾速度和稳定性。
$\eta=1$ 早期下降最快，第20轮损失为0.05402，但随后存在明显震荡，例如第100轮升至0.13818，最终为0.04874。
"""
q2 += listing("BEGIN_IRIS_EXPERIMENT", "END_IRIS_EXPERIMENT", "Iris 数据处理、固定配置训练及曲线记录")

q4 = r"""
\subsection*{1. 实验设置与 RBF 分类边界}
使用 \texttt{make\_moons(n\_samples=1000, noise=0.20, random\_state=42)}。
以随机种子42按类别分层划分80\%训练集和20\%测试集，分别800和200个样本，每类各400和100个。标准化参数只由800个训练样本计算，所有模型共用相同标准化数据和划分。

主比较在实验前固定 RBF SVM 为 \texttt{SVC(kernel='rbf', C=1, gamma=1)}。
RBF 核为
\[
K(\boldsymbol x,\boldsymbol x')=\exp(-\gamma\|\boldsymbol x-\boldsymbol x'\|_2^2),
\quad f(\boldsymbol x)=\sum_i\alpha_i y_iK(\boldsymbol x_i,\boldsymbol x)+b.
\]
在标准化二维平面上建立 $220\times220$ 网格，用 \texttt{predict} 预测各网格点，用 \texttt{contourf} 绘制预测区域、\texttt{contour} 标注分界、\texttt{scatter} 叠加测试样本。坐标轴是标准化后的特征。图中散点及其颜色始终使用相同的干净测试集，以便直接比较边界。

\subsection*{2. 正则化与核参数}
遍历 $C\in\{0.1,1,10,100\}$ 和 $\gamma\in\{0.1,1,10\}$，保持划分不变。
"""
q4 += table(["$C$", r"$\gamma$", r"训练准确率(\%)", r"测试准确率(\%)", "支持向量数"],
            [[f'{r["C"]:g}', f'{r["gamma"]:g}', f'{r["train_accuracy"]*100:.2f}',
              f'{r["test_accuracy"]*100:.2f}', r["support_vectors"]] for r in R["svm_grid"]])
q4 += figure("svm_parameters", "固定训练集下的12组 RBF SVM 边界。每格同时标注训练和测试准确率。", "0.94\\linewidth")
q4 += r"""
$C$ 越大，违反间隔的代价越高，模型更倾向拟合训练样本；$C$ 较小允许更多间隔违反，通常得到更强的正则化。$\gamma$ 越大，单个样本的核影响范围越窄，边界可以更局部、更曲折；$\gamma$ 较小使核变化缓慢，模型可能欠拟合。严格说 $\gamma$ 是核系数，与常见宽度参数的关系为 $\gamma=1/(2\sigma^2)$，因此增大 $\gamma$ 对应减小核宽度。

本次 $C=0.1,\gamma=0.1$ 的训练/测试准确率为85.62\%/92.50\%，边界拟合不足；$C=1,\gamma=1$ 为97.25\%/99.00\%。当固定 $\gamma=10$ 而将 $C$ 从1增至100时，训练准确率由97.75\%升至98.50\%，测试准确率由99.00\%降至97.50\%，体现更复杂边界拟合训练局部细节可能损害泛化。参数之间相互作用，并非单独增大任一参数都必然提高准确率或必然过拟合。

\subsection*{3. RBF 与线性核比较}
线性核使用 \texttt{SVC(kernel='linear', C=1)}，核为 $K(\boldsymbol x,\boldsymbol x')=\boldsymbol x^\top\boldsymbol x'$。
"""
clean = {r["model"]: r for r in R["moons"] if r["scenario"] == "clean"}
q4 += table(["核函数", r"训练准确率(\%)", r"测试准确率(\%)"],
            [[name, f'{clean[name]["train_accuracy_fit"]*100:.2f}',
              f'{clean[name]["test_accuracy"]*100:.2f}'] for name in ["Linear SVM", "RBF SVM"]])
q4 += figure("svm_kernels", "同一干净测试集上的线性核与 RBF 核分类边界。")
q4 += r"""
双月形状弯曲交错，二维线性决策边界无法沿两条弯月之间的间隙划分，因此线性核存在结构性欠拟合。RBF 核通过非线性特征空间中的超平面形成输入平面上的弯曲边界，能更好匹配这一数据结构。线性核测试准确率91.50\%，低于 RBF 的99.00\%。

\subsection*{4. 训练标签翻转20\%}
从800个训练样本中用独立随机种子44，无放回抽取160个，将标签 $y$ 替换为 $1-y$。测试集保持干净；各模型使用完全相同的160个翻转位置，超参数保持不变。
"""
noisy = {r["model"]: r for r in R["moons"] if r["scenario"] == "noisy_train"}
q4 += table(["SVM", r"训练准确率(\%)", r"训练原真值准确率(\%)", r"测试准确率(\%)"],
            [[name.replace(" SVM", ""), f'{noisy[name]["train_accuracy_fit"]*100:.2f}',
              f'{noisy[name]["train_accuracy_clean"]*100:.2f}', f'{noisy[name]["test_accuracy"]*100:.2f}']
             for name in ["RBF SVM", "Linear SVM"]])
q4 += r"""
RBF SVM 的干净测试准确率为99.00\%，训练原真值准确率从97.25\%降到96.50\%；支持向量数从115增至420，说明更多噪声点激活了间隔约束。线性 SVM 的测试准确率则从91.50\%降至90.00\%。
翻转标签改变合页损失和间隔约束，原本位于正确区域的点也可能成为高损失点，迫使模型移动边界；较大的 $C$ 惩罚这些点更重，较大的 $\gamma$ 又允许边界局部弯曲，可能增加拟合噪声的风险。但软间隔允许牺牲部分点，本次固定 $C=1,\gamma=1$ 的 RBF 模型仍保持了平滑的主要分界，所以``有噪声''不意味着测试准确率必然下降。

\subsection*{5. 三类模型的边界与性能}
BP 模型按提示使用 \texttt{MLPClassifier}，两个隐藏层均为10节点，ReLU 激活，以反向传播计算梯度并由 Adam 更新；设置初始学习率0.001、最大迭代2000、\texttt{tol=1e-6}、连续50轮改善不足时停止，随机种子42。其他参数使用本机版本默认值，样本批量为默认的 \texttt{min(200,n\_samples)}。

按照题目提示，使用 \texttt{DecisionTreeClassifier} 构建决策树模型，配置如下：
\begin{lstlisting}[language=Python]
DecisionTreeClassifier(criterion='entropy', max_depth=5,
                       min_samples_leaf=5, random_state=42)
\end{lstlisting}

评价以类别1为正类，使用
\[
\begin{aligned}
\mathrm{Accuracy}&=\frac{TP+TN}{N},&
\mathrm{Precision}&=\frac{TP}{TP+FP},\\
\mathrm{Recall}&=\frac{TP}{TP+FN},&
F_1&=\frac{2\,\mathrm{Precision}\,\mathrm{Recall}}{\mathrm{Precision}+\mathrm{Recall}}.
\end{aligned}
\]
所有指标以下均以百分比显示。``干净''指未额外翻转标签，仍包含生成数据时的坐标噪声；``训练加噪''指仅训练标签翻转20\%，测试标签不变。
"""
names = ["RBF SVM", "BP MLP", "Entropy tree"]
labels = {"RBF SVM": "RBF SVM", "BP MLP": "BP网络", "Entropy tree": "决策树"}
rows = []
for scenario, cn in [("clean", "干净"), ("noisy_train", "训练加噪")]:
    for name in names:
        r = next(v for v in R["moons"] if v["scenario"] == scenario and v["model"] == name)
        rows.append([cn, labels[name]] + [f'{r[k]*100:.2f}' for k in
                     ["train_accuracy_fit", "test_accuracy", "precision", "recall", "f1"]])
q4 += table(["场景", "模型", "训练Acc", "测试Acc", "Precision", "Recall", "$F_1$"], rows)
q4 += figure("model_boundaries", r"三类模型的决策区域：上排训练标签干净，下排训练标签翻转20\%；散点均为干净测试集。")
q4 += r"""
为覆盖``加噪数据集进行训练与测试''，再独立用种子45，从200个测试样本中抽40个翻转标签。\textbf{模型不再重新训练}，使用前述训练加噪模型，将同一组预测分别对干净测试真值和污染测试标签评分。
"""
rows = []
for name in names:
    r = next(v for v in R["moons"] if v["scenario"] == "noisy_train_test" and v["model"] == name)
    rows.append([labels[name]] + [f'{r[k]*100:.2f}' for k in ["test_accuracy", "precision", "recall", "f1"]])
q4 += table(["模型", "污染测试Acc", "Precision", "Recall", "$F_1$"], rows)
q4 += r"""
RBF 对干净真值的准确率为99.00\%，对污染测试标签的准确率为80.00\%。若独立按概率 $q$ 翻转二分类测试标签，给定干净真值准确率 $a$，对污染标签的期望准确率为 $(1-q)a+q(1-a)$；$q=0.2$ 时约为 $0.2+0.6a$。本次无放回固定翻转40个，单次实际值会围绕这一期望波动。

\subsection*{6. 综合分析}
\subsubsection*{（1）RBF SVM}
\textbf{模型结构与非线性拟合能力：}RBF SVM 以支持向量和核函数表示决策边界，通过核映射实现非线性分类。图中的边界能够沿两条弯月之间的间隙平滑弯曲，比线性 SVM 更适合该数据；不足是边界形状较依赖 $C$ 和 $\gamma$，需要合理设置参数。

\textbf{泛化性能：}干净数据上的训练准确率为97.25\%，测试准确率为99.00\%，测试 $F_1$ 为99.01\%，表明该设置能够较好地识别未参与训练的样本。

\textbf{对噪声的敏感度：}训练标签翻转20\%后，干净测试准确率为99.00\%，$F_1$ 为99.01\%；支持向量数由115增至420。更多噪声点影响了间隔约束，但软间隔允许部分样本违反间隔，主要分类边界仍保持稳定，因此本次实验中抗标签噪声的表现较好。增大 $C$ 或 $\gamma$ 会提高拟合局部噪声的风险。

\subsubsection*{（2）BP神经网络}
\textbf{模型结构与非线性拟合能力：}网络由输入层、两个各10节点的隐藏层和输出层构成，通过 ReLU 及多层权重组合学习非线性表示，能够形成连续弯曲的分类边界。其优点是拟合能力强；不足是训练依赖初始化、学习率和迭代次数，过程比决策树复杂，可解释性也较弱。

\textbf{泛化性能：}干净数据上的训练准确率为97.62\%，测试准确率为99.50\%，测试 $F_1$ 为99.50\%，在本次干净测试集上的三种模型中最高。

\textbf{对噪声的敏感度：}训练标签翻转20\%后，干净测试准确率降至98.00\%，$F_1$ 降至97.98\%，表明网络受到错误标签的影响。网络的较强拟合能力也可能用于拟合噪声，因此其噪声条件下的测试表现低于 RBF SVM。两次训练均达到2000轮上限并产生``尚未收敛''警告，末轮训练目标分别为0.06479和0.49150。

\subsubsection*{（3）决策树}
\textbf{模型结构与非线性拟合能力：}决策树通过特征阈值递归划分空间，形成轴对齐的矩形区域。规则清晰，预测路径容易解释；但边界呈阶梯状，拟合平滑的双月曲线需要较多节点，边界不如 SVM 和 BP 网络平滑。

\textbf{泛化性能：}干净数据上的训练准确率为95.25\%，测试准确率为95.00\%，测试 $F_1$ 为95.24\%，低于另两种模型。本实验将最大深度设为5、叶节点最少样本数设为5，限制了模型复杂度，也限制了对弯曲边界的精细拟合能力。

\textbf{对噪声的敏感度：}训练标签翻转20\%后，叶节点数由10增至23，说明错误标签改变了划分结构；干净测试准确率为96.50\%，$F_1$ 为96.45\%。与另外两种模型相比，其噪声条件下的测试准确率和 $F_1$ 仍较低。决策树的局部划分容易随标签变化而改变，深度和叶节点样本数限制可以控制这类变化。

\subsection*{实现与复现}
执行同目录的 \texttt{python homework3.py}，可重新生成五组 Iris 训练曲线、12组 SVM 参数结果、分类边界和全部 CSV/JSON 指标。\texttt{results/} 保存数据划分、标准化参数、噪声索引、预测和 Iris 权重；\texttt{figures/} 保存用于本答案的图表。完整脚本也包含指标计算与绘图辅助函数；下面列出第四题主要实现循环。
"""
q4 += listing("BEGIN_MOONS_EXPERIMENT", "END_MOONS_EXPERIMENT", "SVM、BP网络与提示指定决策树的真实实验")
versions = R["versions"]
q4 += ("\n本次环境：Python " + versions["python"] + "，NumPy " + versions["numpy"] +
       "，scikit-learn " + versions["sklearn"] + "，Matplotlib " + versions["matplotlib"] + "。\n")


def main():
    p = ROOT / "main.tex"
    text = p.read_text(encoding="utf-8")
    text = text.replace("姓名：待填写", "姓名：李宇轩").replace("学号：待填写", "学号：241880248")
    # 模板声明8pt，但article仅支持10/11/12pt；保留原设置，不重设计模板。
    # 用局部断行机会修复题干原有长公式的溢出，不改变数学内容。
    text = text.replace(r"\mathbf{h}^{(l-1)}" + "\n" + r"    +\mathbf{b}^{(l)}",
                        r"\mathbf{h}^{(l-1)}\allowbreak" + "\n" + r"    +\mathbf{b}^{(l)}")
    text = text.replace(r"\mathbf{h}^{(l)}=\mathbf{W}^{(l)}", r"\mathbf{h}^{(l)}=\allowbreak\mathbf{W}^{(l)}")
    marks = list(re.finditer(r"(?m)^\\textbf\{\\large 解:\}\s*$", text))
    assert len(marks) == 4
    for index, answer in [(3, q4), (1, q2)]:
        start = marks[index].end()
        end = text.index(r"\end{document}" if index == 3 else r"\newpage", start)
        text = text[:start] + "\n" + answer + "\n\n" + text[end:]
    p.write_text(text, encoding="utf-8")
    source = ROOT.parent.parent / "materials/作业/作业三/作业提交模板-123456789_张三_作业三.tex"
    meta = json.loads((ROOT / "模板来源.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(source.read_bytes()).hexdigest() == meta["sha256"]
    meta.update(status="四题完成；按用户28条PDF批注精简表述；第四题按三个模型分别分析；沿用真实实验结果",
                name="李宇轩", student_id="241880248")
    (ROOT / "模板来源.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Updated main.tex with actual results; source template hash unchanged.")


if __name__ == "__main__":
    main()
