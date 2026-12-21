# -*- coding: utf-8 -*-
"""
感知轴（Perceiving Axis）自适应加权测评 —— 扩充版
==================================================

规则（按你的设计）：
  1. 每轮固定 3 题：
       第1题  -> S/N 大方向倾向（3选项：偏S / 居中 / 偏N）
       第2、3题 -> 一道 Se/Si 功能题 + 一道 Ne/Ni 功能题
  2. 依据本轮 S/N 答案对本轮后两题动态加权：
       偏S  -> Se/Si 题 x2，Ne/Ni 题 x1；功能题顺序固定（Se/Si 先）
       偏N  -> Se/Si 题 x1，Ne/Ni 题 x2；功能题顺序固定（Se/Si 先）
       居中 -> 两者都 x1；功能题顺序随机（可关）
  3. 原始分映射：非常符合A=-2 / 比较符合A=-1 / 居中=0 / 比较符合B=+1 / 非常符合B=+2
     - A 侧 = 外倾(E)功能：Se / Ne   （负分）
     - B 侧 = 内倾(I)功能：Si / Ni   （正分）
  4. 循环 ROUNDS 轮（默认 8，可设 10）。S/N 题每轮都问，既是“权重开关”也是“方向投票”。
  5. 判定：
       - S/N 大方向：汇总所有 S/N 题得分
       - S 列：比较 Se vs Si 原始总分  -> 谁在阳面
       - N 列：比较 Ne vs Ni 原始总分  -> 谁在阳面
     四个功能在“各自字母内部”比较，避免被 x2 权重污染跨字母量纲。

运行：
  python3 perceiving_axis.py            # 交互答题（默认8轮）
  python3 perceiving_axis.py 10         # 交互答题（10轮）
  python3 perceiving_axis.py demo       # 自测演示（偏S样例）
  python3 perceiving_axis.py demo rand  # 自测演示（居中随机顺序）
"""
import sys
import random

# ==================== 配置 ====================
ROUNDS_DEFAULT = 8          # 默认轮数
ROUNDS_MAX = 10             # 题库支撑的最大轮数
SHUFFLE_WHEN_CENTER = True  # 居中时是否随机打乱后两题顺序

# 选项记分（A=外倾负分, B=内倾正分）
OPTION_SCORE = {"A1": -1, "A2": -2, "N": 0, "B1": 1, "B2": 2}
SIDE = {"Se": "S", "Si": "S", "Ne": "N", "Ni": "N"}
EXT = {"Se": True, "Si": False, "Ne": True, "Ni": False}  # 是否外倾(负分侧)


# ==================== 题库（每类 ≥10，支撑到10轮） ====================
# Se/Si 题：A侧=Se(外倾,负)  B侧=Si(内倾,正)
SE_SI = [
    {"q": "去餐厅吃饭，你更常",            "A": "点没吃过的招牌菜试试", "B": "点上次吃过、确定好吃的"},
    {"q": "接到没做过的任务，第一反应",    "A": "先动手做，边做边摸清", "B": "先回想类似经验/找现成方法参照"},
    {"q": "日常生活节奏",                  "A": "随性，看当天状态",     "B": "有固定作息流程，打乱会不舒服"},
    {"q": "旅行方式",                      "A": "即兴探索，临时决定",   "B": "提前做攻略，按计划走更安心"},
    {"q": "环境突然变化（换工位/换路线）", "A": "很快适应，甚至觉得新鲜", "B": "要一段时间习惯，初期别扭"},
    {"q": "做判断时更信任",                "A": "眼前正在发生、可直接感知的信息", "B": "过去积累的经验和记住的案例"},
    {"q": "对“怀旧”的态度",               "A": "不太恋旧，更关注当下和接下来", "B": "常怀念过去，旧物旧歌很有感觉"},
    {"q": "消费/审美上更容易被吸引",       "A": "当下眼前一亮、有冲击力的", "B": "用久了、熟悉可靠的经典款"},
    {"q": "此刻你的状态更接近",            "A": "注意力易被周围声响画面气味拉走", "B": "脑中常浮现过去的画面和回忆"},
    {"q": "处理和以前类似的问题",          "A": "当新情况重新判断，不被上次束缚", "B": "直接套用上次有效的做法"},
]

# Ne/Ni 题：A侧=Ne(外倾,负)  B侧=Ni(内倾,正)
NE_NI = [
    {"q": "brainstorm 一个开放问题，你更常", "A": "不断冒出新角度、新点子", "B": "慢慢聚焦到一个核心洞见"},
    {"q": "读一段有深意的话，你更倾向",      "A": "联想到很多其他可能和例子", "B": "反复琢磨它到底指向什么本质"},
    {"q": "面对未来规划",                    "A": "想多铺几条路、保留多种选项", "B": "收敛成一个清晰的方向感"},
    {"q": "别人抛来一个模糊想法",            "A": "顺势发散出好几个新玩法",   "B": "想抓住它背后真正的那个意思"},
    {"q": "解决难题时，你的思路更像",        "A": "撒网：广撒可能性逐个试",   "B": "打井：盯一个方向挖到底"},
    {"q": "对“一件事的意义”，你更",         "A": "觉得可以有好多种解读",     "B": "想找到那一个最本质的解读"},
    {"q": "聊天时话题走向",                  "A": "容易跳跃、由一个点生发出很多", "B": "容易往深里走、围绕一条主线"},
    {"q": "遇到“不确定”的局面",             "A": "兴奋于各种潜在可能",       "B": "想看出它最终会通向哪里"},
    {"q": "做长期打算时，你更依赖",          "A": "不断冒出的新灵感和机会",   "B": "一种说不清但很笃定的预感"},
    {"q": "面对一个结论，你更容易",          "A": "想到它的例外和其他可能",   "B": "把它归结到一个统一的理解"},
]

# S/N 大方向题：A侧=偏S(负)  B侧=偏N(正)  居中=0
SN_BIG = [
    {"q": "面对一个新情况，你更先注意到", "A": "眼前具体事实/细节", "B": "背后含义/可能性"},
    {"q": "获取信息时，你更信任",         "A": "看得见摸得着的实在信息", "B": "直觉到的关联与趋势"},
    {"q": "你脑子里的默认关注点是",       "A": "现实正在发生的具体",   "B": "尚未发生的可能"},
    {"q": "做判断前，你更依赖",           "A": "具体数据与既有事实",   "B": "整体感觉与隐含走向"},
    {"q": "回忆一段经历，你更容易记起",   "A": "当时的具体细节和场景", "B": "当时的感受和这件事的意义"},
    {"q": "看一份说明，你更在意",         "A": "具体步骤和可操作内容", "B": "背后的原理和整体思路"},
    {"q": "别人跟你讲话，你更易接收",     "A": "他说的具体内容和事实", "B": "他没说破的言外之意"},
    {"q": "计划一件事，你更看重",         "A": "具体可落地的安排",     "B": "大方向和整体图景"},
    {"q": "学习新东西时，你倾向先抓",     "A": "具体例子和操作",       "B": "总体概念和脉络"},
    {"q": "你更容易被哪种信息说服",       "A": "具体详实的证据",       "B": "合乎直觉的整体逻辑"},
]

assert len(SE_SI) >= ROUNDS_MAX and len(NE_NI) >= ROUNDS_MAX and len(SN_BIG) >= ROUNDS_MAX, "题库不足以支撑最大轮数"


# ==================== 计分与判定 ====================
def judge(scores):
    se, si = scores["Se"], scores["Si"]
    ne, ni = scores["Ne"], scores["Ni"]
    sn = scores["SN大倾向"]

    def col(pos, neg, pos_name, neg_name):
        if pos - neg >= 8:
            return f"{pos_name}在阳面(强)"
        if pos - neg >= 3:
            return f"{pos_name}在阳面(弱)"
        if neg - pos >= 8:
            return f"{neg_name}在阳面(强)"
        if neg - pos >= 3:
            return f"{neg_name}在阳面(弱)"
        return "边界/不明显"

    if sn <= -2:
        sn_verdict = "偏 S（现实/具体信息型）"
    elif sn >= 2:
        sn_verdict = "偏 N（可能/抽象信息型）"
    else:
        sn_verdict = "均衡（S/N不明显）"
    return {
        "S/N大方向": sn_verdict,
        "S列(Se/Si)": col(si, -se, "Si", "Se") if False else _col2(se, si, "Se", "Si"),
        "N列(Ne/Ni)": _col2(ne, ni, "Ne", "Ni"),
        "原始分": scores,
    }


def _col2(ext, inte, ext_name, inte_name):
    """ext=外倾负分绝对值(这里传的是可能含负的原始分)，inte=内倾正分原始分"""
    # ext 存的是负分(如 Se=-12)，inte 是正分(如 Si=4)
    d = inte - (-ext) if False else (ext + inte)  # ext负 inte正 -> 比较谁绝对值大
    # 直接用：外倾强度 = -ext, 内倾强度 = inte
    e_str = -ext
    i_str = inte
    if e_str >= 8 and e_str - i_str >= 5:
        return f"{ext_name}在阳面(强)"
    if i_str >= 8 and i_str - e_str >= 5:
        return f"{inte_name}在阳面(强)"
    if e_str > i_str:
        return f"{ext_name}在阳面(弱)"
    if i_str > e_str:
        return f"{inte_name}在阳面(弱)"
    return "边界/不明显"


# ==================== 主流程 ====================
def run(rounds=ROUNDS_DEFAULT, demo=False, shuffle_mode="auto"):
    rounds = min(max(1, rounds), ROUNDS_MAX)
    scores = {"Se": 0, "Si": 0, "Ne": 0, "Ni": 0, "SN大倾向": 0}
    si_idx = ne_idx = sn_idx = 0
    demo_sn_cycle = [-1, 1, -1, 0]  # demo用：偏S/偏N/偏S/居中 循环

    for r in range(1, rounds + 1):
        # --- 第1题：S/N 大方向 ---
        sn_q = SN_BIG[sn_idx % len(SN_BIG)]; sn_idx += 1
        if demo:
            sn_ans = demo_sn_cycle[(r - 1) % len(demo_sn_cycle)]
            tag = { -1: "偏S", 0: "居中", 1: "偏N" }[sn_ans]
            print(f"===== 第 {r} 轮 =====")
            print(f"[S/N] {sn_q['q']}：A.{sn_q['A']} / B.{sn_q['B']} / 居中 -> {tag} ({sn_ans:+d})")
        else:
            print(f"\n===== 第 {r} 轮 =====")
            print(f"[S/N大方向] {sn_q['q']}")
            print(f"   A. {sn_q['A']}")
            print(f"   B. {sn_q['B']}")
            print(f"   居中：说不准")
            sn_ans = _ask_sn()

        scores["SN大倾向"] += sn_ans
        if sn_ans < 0:
            w_ss, w_nn, order = 2, 1, "fix"
        elif sn_ans > 0:
            w_ss, w_nn, order = 1, 2, "fix"
        else:
            w_ss, w_nn = 1, 1
            order = "rand" if (SHUFFLE_WHEN_CENTER and shuffle_mode == "auto") else "fix"
        print(f"  -> 本轮权重：Se/Si x{w_ss} , Ne/Ni x{w_nn}"
              + ("（功能题顺序随机）" if order == "rand" else ""))

        # --- 第2、3题：功能题 ---
        ss_q = SE_SI[si_idx % len(SE_SI)]; si_idx += 1
        nn_q = NE_NI[ne_idx % len(NE_NI)]; ne_idx += 1
        items = [("Se/Si", ss_q, w_ss), ("Ne/Ni", nn_q, w_nn)]
        if order == "rand":
            random.shuffle(items)

        for tagname, item, w in items:
            if tagname == "Se/Si":
                keys = ("Se", "Si")
            else:
                keys = ("Ne", "Ni")
            if demo:
                raw = -2 if EXT[keys[0]] else 2  # demo固定选外倾强项，制造清晰画像
                choice = "A2(强)" if raw < 0 else "B2(强)"
            else:
                print(f"  [{tagname} x{w}] {item['q']}")
                print(f"     A1.比较符合A  A2.非常符合A  N.居中  B1.比较符合B  B2.非常符合B")
                print(f"     （A={item['A']} / B={item['B']}）")
                raw = _ask_fn()
                choice = raw
            # 归属：外倾键记负、内倾键记正
            ext_key, inte_key = keys
            val = raw  # raw 已是带符号(外倾负/内倾正)
            if val <= 0:
                scores[ext_key] += val * w
            else:
                scores[inte_key] += val * w
            print(f"  [{tagname} x{w}] {item['q']} -> {choice} raw{raw:+d} 加权{raw*w:+d}")

    res = judge(scores)
    _print_result(res)
    return res


def _ask_sn():
    while True:
        s = input("   选择 A(偏S) / B(偏N) / N(居中)：").strip().upper()
        if s in ("A", "偏S"):
            return -1
        if s in ("B", "偏N"):
            return 1
        if s in ("N", "C", "居中", ""):
            return 0
        print("   输入无效，请重试")


def _ask_fn():
    while True:
        s = input("   选择 A1/A2/N/B1/B2：").strip().upper()
        if s in OPTION_SCORE:
            return OPTION_SCORE[s]
        print("   输入无效，请重试")


def _print_result(res):
    print("\n========== 测评结果 ==========")
    print(f"S/N 大方向：{res['S/N大方向']}")
    print(f"S 列(Se/Si)：{res['S列(Se/Si)']}")
    print(f"N 列(Ne/Ni)：{res['N列(Ne/Ni)']}")
    print(f"原始分：{{'Se':{res['原始分']['Se']}, 'Si':{res['原始分']['Si']}, "
          f"'Ne':{res['原始分']['Ne']}, 'Ni':{res['原始分']['Ni']}, "
          f"'SN大倾向':{res['原始分']['SN大倾向']}}}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    if args and args[0] == "demo":
        sh = "rand" if "rand" in args else "fix"
        random.seed(42)
        run(ROUNDS_DEFAULT, demo=True, shuffle_mode=sh)
    else:
        rounds = int(args[0]) if args and args[0].isdigit() else ROUNDS_DEFAULT
        run(rounds, demo=False)
