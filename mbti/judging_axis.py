#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
判断轴（Te/Ti, Fe/Fi）自适应加权测评  —— 类比 perceiving_axis.py 的感知轴逻辑

结构（每轮 3 题，循环 N 轮，默认 8，可到 10）：
    第1题: T/F 大倾向 (偏T / 偏F / 居中)   -> 3 选项
    第2题: Te/Ti 或 Fe/Fi 之一
    第3题: 另一个

动态加权（由本轮 T/F 答案决定）：
    偏 T  -> Te/Ti x2 , Fe/Fi x1   功能题固定顺序(Te/Ti 先)
    偏 F  -> Te/Ti x1 , Fe/Fi x2   功能题固定顺序(Te/Ti 先)
    居 中 -> 都 x1                 功能题【随机顺序】

计分（单题原始分）：
    功能题: A1=-1 A2=-2 N=0 B1=+1 B2=+2
        Te/Ti: Te=负 , Ti=正
        Fe/Fi: Fe=负 , Fi=正
    T/F 大方向题: 偏T=-1 居中=0 偏F=+1   （沿用符号习惯：T负 / F正）

判定（与感知轴一致，各自字母内部比，不跨字母比总分）：
    T列: 比较 Te强度(=-Te分) vs Ti强度(=Ti分)
    F列: 比较 Fe强度(=-Fe分) vs Fi强度(=Fi分)
    强度>=8 且 领先>=5 -> 强阳面 ; 强度更大 -> 弱阳面 ; 相等 -> 边界
    T/F 大方向: 汇总所有大方向题分, <=-2偏T, >=+2偏F, 否则均衡

运行:
    python3 judging_axis.py            # 8 轮交互
    python3 judging_axis.py 10         # 10 轮交互
    python3 judging_axis.py demo       # 自测(偏T样例)
    python3 judging_axis.py demo rand  # 自测(居中随机顺序)
"""
import sys
import random

# ============ 题库（每类 10 题，支撑最多 10 轮不重复） ============

# T/F 大方向题：偏T / 偏F / 居中的三选一情境
TF_QUESTIONS = [
    "做重要决定时，你更依赖：A.客观逻辑和利弊分析 / B.个人价值和感受 / 居中",
    "评价一个人的方案，你最先看：A.是否高效合理 / B.是否照顾到各方感受 / 居中",
    "面对争议，你更想先弄清：A.谁的逻辑更对 / B.谁受了委屈 / 居中",
    "别人找你诉苦，你的第一反应更接近：A.帮他分析问题给方案 / B.先共情安抚情绪 / 居中",
    "安排团队事务时，你更看重：A.把事办成、讲效率 / B.大家是否舒心、关系是否融洽 / 居中",
    "当'正确'和'合群'冲突时，你更倾向：A.坚持正确 / B.维护关系 / 居中",
    "你更容易被说服的是：A.扎实的证据和推理 / B.真诚的打动和共鸣 / 居中",
    "批评别人时，你更在意：A.说得对不对、准不准 / B.会不会伤到对方 / 居中",
    "制定规则时，你更优先：A.公平合理、可执行 / B.人性化、有人情味 / 居中",
    "别人评价你'太理性'还是'太心软'，你更可能是：A.太理性 / B.太心软 / 居中",
]

# Te / Ti   (Te=负, Ti=正)
TE_TI_QUESTIONS = [
    "判断一个说法，你更看重：A.有没有实际效果和数据支撑 / B.概念是否精确、逻辑是否自洽",
    "解决问题时你更倾向：A.用现成有效的方法和标准流程 / B.自己从头理清原理再动手",
    "面对'效率'和'严谨定义'，你更偏：A.先把事办成 / B.先把概念搞清",
    "学习新知识，你更在意：A.能不能直接拿来用 / B.底层原理是否讲得通",
    "你更相信：A.被验证过的外部权威/事实 / B.自己推演出来的逻辑结论",
    "别人逻辑混乱时，你更想：A.直接给出正确做法 / B.指出他概念哪里自相矛盾",
    "做决策依据更接近：A.客观指标和可量化结果 / B.内在逻辑一致、说得通",
    "对于'标准答案'，你更倾向：A.认同，效率高 / B.想自己重新推导验证",
    "你更容易认同的批评是：A.'这方法不实用' / B.'这推理有漏洞'",
    "处理复杂问题时，你更爱：A.列出可行步骤推进 / B.先厘清概念和定义",
]

# Fe / Fi   (Fe=负, Fi=正)
FE_FI_QUESTIONS = [
    "做决定时，你更在意：A.别人会怎么看、是否影响关系 / B.是否符合我内心的价值观",
    "看到别人情绪低落，你更常：A.顺着氛围去安抚、照顾 / B.尊重其感受但不刻意迎合",
    "面对群体意见，你更倾向：A.求同、维护和谐 / B.忠于自己的判断哪怕不合群",
    "你更容易被打动的是：A.群体的共鸣和气氛 / B.触动个人内心的价值观",
    "表达喜好时，你更接近：A.顾及场合和大家感受 / B.真实表达我自己喜欢什么",
    "发生冲突时，你更想：A.先缓和气氛、让大家都好过 / B.先确认自己的立场和底线",
    "你更在意自己是否：A.被群体接纳、合群 / B.对自己真诚、内外一致",
    "评价一件事好坏，你更看：A.对周围人的影响 / B.是否符合我的良知和原则",
    "别人夸你，你更希望被认可的是：A.你很会照顾人、让人舒服 / B.你很真实、有原则",
    "当'大家都这么做'时，你更可能：A.倾向跟着做 / B.先问我自己认不认同",
]

OPTION_SCORE = {"A1": -1, "A2": -2, "N": 0, "B1": 1, "B2": 2}
TF_SCORE = {"A": -1, "N": 0, "B": 1}  # 大方向: 偏T=-1 居中0 偏F=+1


# ============ 计分与判定 ============

def judge(tf_answers, te_ti_raw, fe_fi_raw):
    """
    tf_answers: list of 'A'/'N'/'B'  (偏T/居中/偏F)
    te_ti_raw:  {题号: 原始分}  Te负 Ti正
    fe_fi_raw:  {题号: 原始分}  Fe负 Fi正
    """
    big = sum(TF_SCORE[a] for a in tf_answers)
    if big <= -2:
        big_dir = "偏 T（逻辑/客观标准型）"
    elif big >= 2:
        big_dir = "偏 F（价值/人际取向型）"
    else:
        big_dir = "均衡（T/F 不明显）"

    Te = sum(v for v in te_ti_raw.values() if v < 0)
    Ti = sum(v for v in te_ti_raw.values() if v > 0)
    Fe = sum(v for v in fe_fi_raw.values() if v < 0)
    Fi = sum(v for v in fe_fi_raw.values() if v > 0)

    def col(ext, inte, ext_name, inte_name):
        e = -ext      # 外倾强度(翻正)
        i = inte      # 内倾强度
        if e >= 8 and e - i >= 5:
            return f"{ext_name}在阳面(强)"
        if i >= 8 and i - e >= 5:
            return f"{inte_name}在阳面(强)"
        if e > i:
            return f"{ext_name}在阳面(弱)"
        if i > e:
            return f"{inte_name}在阳面(弱)"
        return "边界/不明显"

    t_col = col(Te, Ti, "Te", "Ti")
    f_col = col(Fe, Fi, "Fe", "Fi")
    raw = {"Te": Te, "Ti": Ti, "Fe": Fe, "Fi": Fi, "T/F大倾向": big}
    return big_dir, t_col, f_col, raw


# ============ 交互答题 ============

def ask(prompt, valid):
    while True:
        s = input(prompt).strip().upper()
        if s in valid:
            return s
        print("  输入无效，请重试。")


def run_cli(rounds=8, shuffle_when_center=True):
    rounds = min(rounds, 10)
    print(f"===== 判断轴测评（Te/Ti, Fe/Fi）共 {rounds} 轮，每轮3题 =====\n")
    tf_answers, te_ti_raw, fe_fi_raw = [], {}, {}
    ti, tei, fi = 0, 0, 0

    for r in range(1, rounds + 1):
        print(f"------ 第 {r} 轮 ------")
        # 1) T/F 大方向
        q = TF_QUESTIONS[(r - 1) % len(TF_QUESTIONS)]
        ans = ask(f"[T/F] {q}  -> 选 A(偏T)/N(居中)/B(偏F)：", {"A", "N", "B"})
        tf_answers.append(ans)
        if ans == "A":
            w_te, w_fe, order = 2, 1, ["te_ti", "fe_fi"]
            wtxt = "Te/Ti x2 , Fe/Fi x1"
        elif ans == "B":
            w_te, w_fe, order = 1, 2, ["te_ti", "fe_fi"]
            wtxt = "Te/Ti x1 , Fe/Fi x2"
        else:
            w_te, w_fe = 1, 1
            order = ["te_ti", "fe_fi"]
            if shuffle_when_center:
                random.shuffle(order)
            wtxt = "都 x1（居中,顺序随机）"
        print(f"  -> 本轮权重：{wtxt}")

        # 2)&3) 功能题
        for kind in order:
            if kind == "te_ti":
                qq = TE_TI_QUESTIONS[tei % len(TE_TI_QUESTIONS)]; tei += 1
                raw = ask_score(qq, "Te(负)/Ti(正)")
                te_ti_raw[ti] = raw * w_te
                print(f"  [Te/Ti x{w_te}] {qq[:20]}... -> raw{raw} 加权{raw*w_te}")
            else:
                qq = FE_FI_QUESTIONS[fi % len(FE_FI_QUESTIONS)]; fi += 1
                raw = ask_score(qq, "Fe(负)/Fi(正)")
                fe_fi_raw[ti] = raw * w_fe
                print(f"  [Fe/Fi x{w_fe}] {qq[:20]}... -> raw{raw} 加权{raw*w_fe}")
            ti += 1
        print()

    big_dir, t_col, f_col, raw = judge(tf_answers, te_ti_raw, fe_fi_raw)
    print_result(big_dir, t_col, f_col, raw)


def ask_score(question, hint):
    prompt = (f"    {question}\n"
              f"    (A1较符合前项 A2很符合前项 / N居中 / B1较符合后项 B2很符合后项) [{hint}]\n"
              f"    选择 A1/A2/N/B1/B2： ")
    return OPTION_SCORE[ask(prompt, set(OPTION_SCORE.keys()))]


def print_result(big_dir, t_col, f_col, raw):
    print("=" * 28 + " 测评结果 " + "=" * 28)
    print(f"T/F 大方向：{big_dir}")
    print(f"T 列(Te/Ti)：{t_col}")
    print(f"F 列(Fe/Fi)：{f_col}")
    print(f"原始分：{raw}")


# ============ 自测演示 ============

def demo(shuffle=False):
    random.seed(7)
    print("===== DEMO 判断轴测评 =====")
    # 样例画像：偏T，Te强/Ti弱，Fe弱/Fi中 -> 预期 Te强阳面, F列Fi弱阳面
    rounds = [
        # (T/F答案, Te/Ti原始分, Fe/Fi原始分)
        ("A", -2, +1),
        ("A", -2, 0),
        ("B", -1, +2),
        ("A", -2, -1),
    ]
    tf_answers, te_ti_raw, fe_fi_raw = [], {}, {}
    for r, (ans, tv, fv) in enumerate(rounds):
        tf_answers.append(ans)
        if ans == "A":
            wt, wf, order = 2, 1, ["te_ti", "fe_fi"]
        elif ans == "B":
            wt, wf, order = 1, 2, ["te_ti", "fe_fi"]
        else:
            wt = wf = 1
            order = ["te_ti", "fe_fi"]
            if shuffle:
                random.shuffle(order)
        print(f"[第{r+1}轮] T/F={ans}  权重 Te/Ti x{wt} Fe/Fi x{wf}  顺序={order}")
        print(f"   Te/Ti raw{tv} x{wt} = {tv*wt}   |   Fe/Fi raw{fv} x{wf} = {fv*wf}")
        te_ti_raw[r] = tv * wt
        fe_fi_raw[r] = fv * wf
    big_dir, t_col, f_col, raw = judge(tf_answers, te_ti_raw, fe_fi_raw)
    print_result(big_dir, t_col, f_col, raw)


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "demo":
        demo(shuffle=("rand" in args))
    else:
        n = int(args[0]) if args and args[0].isdigit() else 8
        run_cli(rounds=n, shuffle_when_center=True)
