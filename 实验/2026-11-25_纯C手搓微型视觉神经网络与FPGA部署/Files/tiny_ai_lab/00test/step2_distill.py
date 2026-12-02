"""
第 2 步：亲手做一次“蒸馏”对照实验。
模拟真实端侧小模型的训练处境：只给小徒弟很少的练习轮数（15 遍），
对比“自己死磕冷冰冰的标准答案”和“跟着师父的 Top-K 软概率（分寸感）学”谁入道更快、更准。
直接运行：python tiny_ai_lab/step2_distill.py
"""
import json
import math
import random
from pathlib import Path

# ====== 可调节旋钮 ======
STUDENT_HIDDEN = 10    # 小徒弟的神经元数量（师父是 32 个）
TEMP = 2.0             # 蒸馏“温度”：适度放大师父对近义/同类位置字的判断暗线
TOP_K = 6              # 只保留师父最犹豫的前 K 个候选字（真实大模型蒸馏也这么干，防止几百个无关字稀释注意力）
STUDENT_EPOCHS = 15    # 只给很少的训练遍数，看谁学得快
LR = 0.12
# ========================

model_path = Path(__file__).parent / "teacher_model.json"
if not model_path.exists():
    raise SystemExit("请先运行 step1_from_zero.py 生成师父模型！")

t = json.loads(model_path.read_text(encoding="utf-8"))
chars, CTX, EMB_DIM, TEXT = t["chars"], t["CTX"], t["EMB_DIM"], t["TEXT"]
stoi = {ch: i for i, ch in enumerate(chars)}
itos = {i: ch for i, ch in enumerate(chars)}
V = len(chars)
pad = stoi["\n"]

samples = []
buf = [pad] * CTX
for ch in TEXT:
    target = stoi[ch]
    samples.append((buf[:], target))
    buf = buf[1:] + [target]


def softmax(logits, temp=1.0):
    scaled = [v / temp for v in logits]
    m = max(scaled)
    exps = [math.exp(v - m) for v in scaled]
    s = sum(exps)
    return [e / s for e in exps]


def topk_soft_target(logits, temp=2.0, k=6):
    """提取师父前 K 个高分候选的软概率，滤除长尾无关字的底噪"""
    top_idx = sorted(range(len(logits)), key=lambda i: logits[i], reverse=True)[:k]
    m = logits[top_idx[0]] / temp
    exps = [math.exp(logits[i] / temp - m) for i in top_idx]
    s = sum(exps)
    probs = [0.0] * len(logits)
    for i, e in zip(top_idx, exps):
        probs[i] = e / s
    return probs, top_idx


def teacher_logits(ctx_ids):
    x = [v for idx in ctx_ids for v in t["C"][idx]]
    h = [math.tanh(t["b1"][j] + sum(t["W1"][j][k] * x[k] for k in range(len(x))))
         for j in range(t["HIDDEN_DIM"])]
    return [t["b2"][i] + sum(t["W2"][i][j] * h[j] for j in range(t["HIDDEN_DIM"]))
            for i in range(V)]


# 先偷看一下师父脑子里的“暗知识”长什么样
demo_ctx = [stoi["春"], stoi["眠"], stoi["不"]]
t_soft, top_idx = topk_soft_target(teacher_logits(demo_ctx), temp=TEMP, k=5)
print(f"看一眼师父面对 '春眠不' 时的前 5 候选分寸（温度 T={TEMP}）：")
print("  " + " | ".join(f"'{itos[i]}': {t_soft[i]*100:.1f}%" for i in top_idx))
print("（注意除了'觉'，师父排在后面的候选往往也是位置/词性相似的字，这就是带徒弟的捷径）\n")

teacher_targets = [topk_soft_target(teacher_logits(ctx), temp=TEMP, k=TOP_K)[0] for ctx, _ in samples]


def train_student(use_distill: bool):
    """用完全相同的随机起点训练小模型，唯一区别是有没有师父传递软分布与词感"""
    random.seed(7)
    in_dim = CTX * EMB_DIM
    C  = [[random.gauss(0, 0.3) for _ in range(EMB_DIM)] for _ in range(V)]
    W1 = [[random.gauss(0, 0.3) for _ in range(in_dim)] for _ in range(STUDENT_HIDDEN)]
    b1 = [0.0] * STUDENT_HIDDEN
    W2 = [[random.gauss(0, 0.2) for _ in range(STUDENT_HIDDEN)] for _ in range(V)]
    b2 = [0.0] * V

    order = list(range(len(samples)))
    for _ in range(STUDENT_EPOCHS):
        random.shuffle(order)
        for idx_s in order:
            ctx_ids, hard_y = samples[idx_s]
            x = [v for cid in ctx_ids for v in C[cid]]
            h = [math.tanh(b1[j] + sum(W1[j][k] * x[k] for k in range(in_dim)))
                 for j in range(STUDENT_HIDDEN)]
            logits = [b2[i] + sum(W2[i][j] * h[j] for j in range(STUDENT_HIDDEN))
                      for i in range(V)]

            if use_distill:
                # 既看标准答案，又顺着师父在温度 T 下拉开的梯度轮廓走（T^2 补偿温度缩放后的梯度幅度）
                p_hard = softmax(logits, temp=1.0)
                p_soft = softmax(logits, temp=TEMP)
                t_prob = teacher_targets[idx_s]
                dlogits = [
                    0.3 * (p_hard[i] - (1.0 if i == hard_y else 0.0))
                    + 0.7 * TEMP * (p_soft[i] - t_prob[i])
                    for i in range(V)
                ]
            else:
                p_hard = softmax(logits, temp=1.0)
                dlogits = p_hard[:]
                dlogits[hard_y] -= 1.0

            dh = [0.0] * STUDENT_HIDDEN
            for i in range(V):
                dl = dlogits[i]
                b2[i] -= LR * dl
                row = W2[i]
                for j in range(STUDENT_HIDDEN):
                    dh[j] += row[j] * dl
                    row[j] -= LR * dl * h[j]

            dx = [0.0] * in_dim
            for j in range(STUDENT_HIDDEN):
                dt = dh[j] * (1.0 - h[j] * h[j])
                b1[j] -= LR * dt
                row = W1[j]
                for k in range(in_dim):
                    dx[k] += row[k] * dt
                    row[k] -= LR * dt * x[k]

            for pos, cid in enumerate(ctx_ids):
                base = pos * EMB_DIM
                for d in range(EMB_DIM):
                    C[cid][d] -= LR * dx[base + d]

    correct, nll = 0, 0.0
    for ctx_ids, hard_y in samples:
        x = [v for cid in ctx_ids for v in C[cid]]
        h = [math.tanh(b1[j] + sum(W1[j][k] * x[k] for k in range(in_dim))) for j in range(STUDENT_HIDDEN)]
        logits = [b2[i] + sum(W2[i][j] * h[j] for j in range(STUDENT_HIDDEN)) for i in range(V)]
        probs = softmax(logits)
        nll += -math.log(max(probs[hard_y], 1e-12))
        if max(range(V), key=lambda i: probs[i]) == hard_y:
            correct += 1
    return (C, W1, b1, W2, b2), correct / len(samples), nll / len(samples)


def gen_with(params, prompt):
    C, W1, b1, W2, b2 = params
    in_dim = CTX * EMB_DIM
    ids = [stoi.get(ch, pad) for ch in prompt[-CTX:]]
    out = list(prompt)
    for _ in range(21):
        x = [v for cid in ids for v in C[cid]]
        h = [math.tanh(b1[j] + sum(W1[j][k] * x[k] for k in range(in_dim))) for j in range(STUDENT_HIDDEN)]
        logits = [b2[i] + sum(W2[i][j] * h[j] for j in range(STUDENT_HIDDEN)) for i in range(V)]
        nxt = max(range(V), key=lambda i: logits[i])
        if itos[nxt] == "\n":
            break
        out.append(itos[nxt])
        ids = ids[1:] + [nxt]
    return "".join(out)


s_raw, acc_raw, loss_raw = train_student(use_distill=False)
s_dis, acc_dis, loss_dis = train_student(use_distill=True)

t_params = V * EMB_DIM + t["HIDDEN_DIM"] * (CTX * EMB_DIM + 1 + V) + V
s_params = V * EMB_DIM + STUDENT_HIDDEN * (CTX * EMB_DIM + 1 + V) + V
print(f"参数规模对比：师父 {t_params} 个参数  vs  徒弟 {s_params} 个参数（体积约为师父的 {s_params/t_params*100:.0f}%）")
print("-" * 60)
print(f"徒弟 A（自己死磕标准答案，练 {STUDENT_EPOCHS} 遍） | 准确率: {acc_raw*100:5.1f}% | 误差: {loss_raw:.3f}")
print(f"  续写 '春眠不' -> {gen_with(s_raw, '春眠不')}")
print(f"  续写 '千山鸟' -> {gen_with(s_raw, '千山鸟')}")
print("-" * 60)
print(f"徒弟 B（跟着师父蒸馏学习，练 {STUDENT_EPOCHS} 遍） | 准确率: {acc_dis*100:5.1f}% | 误差: {loss_dis:.3f}")
print(f"  续写 '春眠不' -> {gen_with(s_dis, '春眠不')}")
print(f"  续写 '千山鸟' -> {gen_with(s_dis, '千山鸟')}")
