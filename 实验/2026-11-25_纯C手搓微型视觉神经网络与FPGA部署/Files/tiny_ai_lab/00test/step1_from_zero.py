"""
第 1 步：不调任何 AI 框架，纯用 Python 基础数学，从零手搓一个微型语言模型。
直接运行：python tiny_ai_lab/step1_from_zero.py
"""
import json
import math
import random
from pathlib import Path

# ====== 你可以随时动手改这几个旋钮试试看 ======
EMB_DIM = 8        # 每个字用几个数字来表示它的“性格”
HIDDEN_DIM = 32    # 脑子里放多少个神经元（试试改成 3，看它脑容量不够是什么样）
LR = 0.08          # 学习率：每次猜错往回拧的力度（试试改成 2.0，看它步子太大直接学疯）
EPOCHS = 50        # 把这几首诗反复读多少遍
CTX = 3            # 每次看前面几个字，来猜下一个字
# ============================================

POEMS = [
    "床前明月光，疑是地上霜。举头望明月，低头思故乡。",
    "春眠不觉晓，处处闻啼鸟。夜来风雨声，花落知多少。",
    "白日依山尽，黄河入海流。欲穷千里目，更上一层楼。",
    "千山鸟飞绝，万径人踪灭。孤舟蓑笠翁，独钓寒江雪。",
    "红豆生南国，春来发几枝。愿君多采撷，此物最相思。",
    "空山不见人，但闻人语响。返景入深林，复照青苔上。",
    "松下问童子，言师采药去。只在此山中，云深不知处。",
    "鹅鹅鹅，曲项向天歌。白毛浮绿水，红掌拨清波。",
]
TEXT = "\n".join(POEMS) + "\n"

# 1. 建词表：把每个不重复的汉字编个号
chars = sorted(set(TEXT))
stoi = {ch: i for i, ch in enumerate(chars)}
itos = {i: ch for i, ch in enumerate(chars)}
V = len(chars)

# 2. 做填空题集：用前 CTX 个字，猜紧接着的那 1 个字
pad = stoi["\n"]
samples = []
buf = [pad] * CTX
for ch in TEXT:
    target = stoi[ch]
    samples.append((buf[:], target))
    buf = buf[1:] + [target]

# 3. 随机初始化“大脑”：一开始全是不知所云的随机数
random.seed(42)
in_dim = CTX * EMB_DIM
C  = [[random.gauss(0, 0.3) for _ in range(EMB_DIM)] for _ in range(V)]
W1 = [[random.gauss(0, 0.3) for _ in range(in_dim)] for _ in range(HIDDEN_DIM)]
b1 = [0.0] * HIDDEN_DIM
W2 = [[random.gauss(0, 0.2) for _ in range(HIDDEN_DIM)] for _ in range(V)]
b2 = [0.0] * V


def forward(ctx_ids):
    """前向推演：给前几个字，算出词表里每个字接下来出现的概率"""
    x = []
    for idx in ctx_ids:
        x.extend(C[idx])
    # 隐藏层：加权求和 + tanh 激活（让神经元有非线性判断力）
    h = []
    for j in range(HIDDEN_DIM):
        s = b1[j]
        row = W1[j]
        for k in range(in_dim):
            s += row[k] * x[k]
        h.append(math.tanh(s))
    # 输出层：给每个候选字打分（logits），再转成加起来等于 1 的概率（softmax）
    logits = []
    for i in range(V):
        s = b2[i]
        row = W2[i]
        for j in range(HIDDEN_DIM):
            s += row[j] * h[j]
        logits.append(s)
    m = max(logits)
    exps = [math.exp(v - m) for v in logits]
    total = sum(exps)
    probs = [e / total for e in exps]
    return x, h, logits, probs


def generate(prompt="春眠不", length=21):
    """让模型顺着开头往下接话"""
    ids = [stoi.get(ch, pad) for ch in prompt[-CTX:]]
    while len(ids) < CTX:
        ids = [pad] + ids
    out = list(prompt)
    for _ in range(length):
        _, _, _, probs = forward(ids)
        nxt = max(range(V), key=lambda i: probs[i])  # 挑它觉得最可能的那个字
        if itos[nxt] == "\n":
            break
        out.append(itos[nxt])
        ids = ids[1:] + [nxt]
    return "".join(out)


print(f"词表大小: {V} 个字 | 填空样本: {len(samples)} 条 | 总参数量: {V*EMB_DIM + HIDDEN_DIM*in_dim + HIDDEN_DIM + V*HIDDEN_DIM + V}")
print("-" * 60)
print(f"[第 0 遍 · 完全随机] 续写 '床前明' -> {generate('床前明')}")
print(f"[第 0 遍 · 完全随机] 续写 '春眠不' -> {generate('春眠不')}")
print("-" * 60)

# 4. 核心训练循环：猜 -> 算错得有多离谱 -> 顺着误差把参数往回拧一点
for epoch in range(1, EPOCHS + 1):
    random.shuffle(samples)
    total_loss = 0.0
    for ctx_ids, target in samples:
        x, h, _, probs = forward(ctx_ids)
        total_loss += -math.log(max(probs[target], 1e-12))

        # 误差信号：所有猜高的字往下压，真正该出现的那个字往上提（减 1）
        dlogits = probs[:]
        dlogits[target] -= 1.0

        # 反向传播到隐藏层与输出层权重
        dh = [0.0] * HIDDEN_DIM
        for i in range(V):
            dl = dlogits[i]
            if abs(dl) < 1e-9:
                continue
            b2[i] -= LR * dl
            row = W2[i]
            for j in range(HIDDEN_DIM):
                dh[j] += row[j] * dl
                row[j] -= LR * dl * h[j]

        dx = [0.0] * in_dim
        for j in range(HIDDEN_DIM):
            dtanh = dh[j] * (1.0 - h[j] * h[j])
            b1[j] -= LR * dtanh
            row = W1[j]
            for k in range(in_dim):
                dx[k] += row[k] * dtanh
                row[k] -= LR * dtanh * x[k]

        for pos, idx in enumerate(ctx_ids):
            base = pos * EMB_DIM
            emb = C[idx]
            for d in range(EMB_DIM):
                emb[d] -= LR * dx[base + d]

    if epoch in (1, 5, 20, 50, EPOCHS):
        avg_loss = total_loss / len(samples)
        print(f"[第 {epoch:>2} 遍] 平均困惑误差: {avg_loss:.3f} | '床前明' -> {generate('床前明')}")

print("-" * 60)
for head in ["春眠不", "白日依", "孤舟蓑"]:
    print(f"最终测试 '{head}' -> {generate(head)}")

# 把练好的“师父模型”存下来，供第 2 步蒸馏和第 3 步压缩使用
save_path = Path(__file__).parent / "teacher_model.json"
with open(save_path, "w", encoding="utf-8") as f:
    json.dump({"chars": chars, "CTX": CTX, "EMB_DIM": EMB_DIM, "HIDDEN_DIM": HIDDEN_DIM,
               "C": C, "W1": W1, "b1": b1, "W2": W2, "b2": b2, "TEXT": TEXT}, f, ensure_ascii=False)
print(f"\n已将训练好的师父模型保存至: {save_path.name}")
