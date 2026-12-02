"""
第 3 步：把参数往极限里压（量化 + 剪枝实测）。
把第 1 步练好的模型从 32 位浮点数一路砍到 8位、4位、2位，甚至只留 {-1, 0, +1}，
亲眼看看体积缩到 1KB 左右（真能塞进你桌上那块 C8051F + FPGA 的尺寸！）时，它什么时候开始“失忆”。
直接运行：python tiny_ai_lab/step3_shrink.py
"""
import json
import math
from pathlib import Path

# ====== 你可以改这个剪枝比例，找找模型的“脑损伤临界点” ======
PRUNE_RATIO = 0.40   # 剪掉多少比例接近 0 的连接（试试改成 0.70 或 0.85！）
# ==========================================================

model_path = Path(__file__).parent / "teacher_model.json"
if not model_path.exists():
    raise SystemExit("请先运行 step1_from_zero.py 生成模型！")

m = json.loads(model_path.read_text(encoding="utf-8"))
chars, CTX, EMB_DIM, HIDDEN_DIM, TEXT = m["chars"], m["CTX"], m["EMB_DIM"], m["HIDDEN_DIM"], m["TEXT"]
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


def quantize_tensor(data, bits, prune_ratio=0.0):
    """把精确小数硬砍成只有 2^bits 个档位的粗略刻度，并可选择剪掉微弱连接"""
    flat = []
    def collect(x):
        if isinstance(x, list):
            for item in x:
                collect(item)
        else:
            flat.append(abs(x))
    collect(data)
    if not flat:
        return data
    max_val = max(flat) or 1.0
    sorted_abs = sorted(flat)
    thresh = sorted_abs[int(len(sorted_abs) * prune_ratio)] if prune_ratio > 0 else 0.0

    levels = (1 << (bits - 1)) - 1  # 比如 4-bit 对称量化就是 -7 ~ +7
    scale = max_val / max(levels, 1)

    def transform(x):
        if isinstance(x, list):
            return [transform(item) for item in x]
        if abs(x) < thresh:
            return 0.0
        if bits == 2:
            # 极端三值化（BitNet 思路）：世界只剩 -scale, 0, +scale 三种连接！
            if abs(x) < 0.28 * max_val:
                return 0.0
            return scale * (1.0 if x > 0 else -1.0)
        q = round(x / scale)
        q = max(-levels, min(levels, q))
        return q * scale

    return transform(data)


def evaluate_and_demo(C, W1, b1, W2, b2):
    in_dim = CTX * EMB_DIM
    correct = 0
    for ctx_ids, y in samples:
        x = [v for cid in ctx_ids for v in C[cid]]
        h = [math.tanh(b1[j] + sum(W1[j][k] * x[k] for k in range(in_dim))) for j in range(HIDDEN_DIM)]
        logits = [b2[i] + sum(W2[i][j] * h[j] for j in range(HIDDEN_DIM)) for i in range(V)]
        if max(range(V), key=lambda i: logits[i]) == y:
            correct += 1

    # 试着背一首《静夜思》和《登鹳雀楼》
    demos = []
    for prompt in ["床前明", "白日依"]:
        ids = [stoi[ch] for ch in prompt]
        out = list(prompt)
        for _ in range(21):
            x = [v for cid in ids for v in C[cid]]
            h = [math.tanh(b1[j] + sum(W1[j][k] * x[k] for k in range(in_dim))) for j in range(HIDDEN_DIM)]
            logits = [b2[i] + sum(W2[i][j] * h[j] for j in range(HIDDEN_DIM)) for i in range(V)]
            nxt = max(range(V), key=lambda i: logits[i])
            if itos[nxt] == "\n":
                break
            out.append(itos[nxt])
            ids = ids[1:] + [nxt]
        demos.append("".join(out))
    return correct / len(samples), demos


total_params = V * EMB_DIM + HIDDEN_DIM * (CTX * EMB_DIM + 1 + V) + V

configs = [
    ("原版 32-bit 浮点",        32, 0.0),
    ("INT8 量化 (256个刻度)",    8, 0.0),
    ("INT4 量化 (仅16个刻度)",   4, 0.0),
    (f"INT4 + 剪掉{int(PRUNE_RATIO*100)}%冗余连接", 4, PRUNE_RATIO),
    ("极限三值化 {-1, 0, +1}",   2, 0.0),
]

print(f"总参数数量: {total_params} 个（你桌上那块 EP2C8 FPGA 的片内内存是 20.25 KB）")
print("=" * 72)
for name, bits, prune in configs:
    if bits == 32 and prune == 0.0:
        C, W1, b1, W2, b2 = m["C"], m["W1"], m["b1"], m["W2"], m["b2"]
    else:
        C  = quantize_tensor(m["C"],  bits, prune)
        W1 = quantize_tensor(m["W1"], bits, prune)
        b1 = quantize_tensor(m["b1"], max(bits, 8), 0.0)  # 偏置项占极少空间，通常保留 8-bit
        W2 = quantize_tensor(m["W2"], bits, prune)
        b2 = quantize_tensor(m["b2"], max(bits, 8), 0.0)

    size_kb = (total_params * bits) / 8 / 1024
    acc, demos = evaluate_and_demo(C, W1, b1, W2, b2)
    print(f"【{name}】 占用空间: {size_kb:5.2f} KB | 逐字预测准确率: {acc*100:5.1f}%")
    print(f"   -> {demos[0]}")
    print(f"   -> {demos[1]}")
    print("-" * 72)
