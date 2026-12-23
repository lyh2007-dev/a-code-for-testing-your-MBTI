#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mbti_v5.py —— MBTI 八维测评 · 稳定修复版
==================================================
v5 相对 v4 修复的三个「真实会崩 / 真实会错判」问题：
  [BUG-1] 全零分时 determine_type 返回 None → 报告打印崩溃 (TypeError)
          根因: sorted 全 0 时 order[0]==order[1]，dom==second，首字母逻辑走空
  [BUG-2] 附加题回收后直接覆盖 scores → 总分骤降、主导翻转 (ESTP→ENTP)
          根因: apply_probe 返回「仅含两功能的字典」，丢掉其余六维
  [BUG-3] 死代码 `... NE_NI_QUESTIONS if False else FE_FI_QUESTIONS`
          沿用旧版残留，虽结果正确但极易误读，已清除
另外：输入健壮性收敛（Ctrl+C / Ctrl+D 不再炸栈）、全零分显式标记 INVALID。

符号约定：外倾功能(Se/Ne/Te/Fe)负分，内倾功能(Si/Ni/Ti/Fi)正分，绝对值=强度
用法：
    python mbti_v5.py                # 交互测评（每轴8轮）
    python mbti_v5.py 10             # 每轴10轮
    python mbti_v5.py demo estp      # 秒看报告
    python mbti_v5.py demo sene      # 附加题闭环
    python mbti_v5.py selftest       # 自检
"""
import sys
import random

try:
    if sys.platform.startswith("win"):
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")
except Exception:
    pass

# ==================== 题库 ====================
S_N_QUESTIONS = [
    ("获取信息时，你更信任", "亲眼所见的具体现实", "脑中浮现的可能性与联想"),
    ("面对一个新概念，你更关心", "它在现实里到底是怎样的", "它可能引向什么、意味着什么"),
    ("你处理信息的方式更像", "关注细节和事实本身", "关注整体图景和潜在含义"),
    ("谈到经验，你更看重", "切实可验证的具体经验", "经验背后的规律与启发"),
    ("你更容易注意到", "眼前的实际状况与变化", "事情背后隐含的趋势"),
    ("想象一个方案时，你更倾向", "它在现实里是否行得通", "它能延伸出哪些新可能"),
    ("你更愿意把时间花在", "处理具体实在的事务", "思考抽象的可能性"),
    ("学习新东西时，你偏好", "看得见摸得着的实例", "可以先把握整体框架和寓意"),
    ("你更相信", "实际发生过的、可核实的事", "直觉感受到的、尚未证实的方向"),
    ("描述事物时，你更常", "照着它本来的样子说", "说出它让你联想到的东西"),
]
SE_SI_QUESTIONS = [
    ("去餐厅吃饭，你更常", "点没吃过的招牌菜试试", "点上次吃过、确定好吃的"),
    ("接到没做过的任务，第一反应", "先动手做，边做边摸清", "先回想类似经验或找现成方法参照"),
    ("日常生活节奏", "随性，看当天状态", "有固定作息流程，打乱会不舒服"),
    ("旅行方式", "即兴探索，临时决定", "提前做攻略，按计划走更安心"),
    ("环境突然变化（换工位/换路线）", "很快适应，甚至觉得新鲜", "要一段时间习惯，初期别扭"),
    ("做判断时更信任", "眼前正在发生的、可直接感知的信息", "过去积累的经验和记住的案例"),
    ("对怀旧的态度", "不太恋旧，更关注当下和接下来", "常怀念过去，旧物旧歌很有感觉"),
    ("消费审美上更容易被吸引", "当下眼前一亮、有冲击力的", "用久了、熟悉可靠的经典款"),
    ("此刻你的状态更接近", "注意力易被周围声响画面气味拉走", "脑中常浮现过去的画面和回忆"),
    ("处理和以前类似的问题", "当新情况重新判断，不被上次束缚", "直接套用上次有效的做法"),
]
NE_NI_QUESTIONS = [
    ("头脑里冒出想法时，更像", "一个接一个地向外发散", "不断收拢，指向同一个核心"),
    ("面对多个选择，你倾向", "尽量想出更多额外的选项", "把它们收敛成一个最可能的方向"),
    ("你更享受的思维过程", "由一个点联想到许多不相干的事", "把零散信息归结为一个清晰图景"),
    ("谈到未来，你更常", "设想很多种可能的走向", "直觉地认定一个大致的结局"),
    ("遇到问题时，你的直觉是", "也许还有别的路子可以试", "本质原因多半就是这一个"),
    ("读一本书/看一部片，你更关注", "它让我联想到的各种东西", "它到底想说的那个核心意思"),
    ("别人形容你的思维", "跳跃、发散、点子多", "聚焦、深刻、直指要害"),
    ("对一个悬而未决的局面，你倾向", "再列几种可能性出来", "等一个确定的判断成形"),
    ("你更容易被哪种创意打动", "天马行空、点子密集的", "一针见血、直抵本质的"),
    ("做长期规划时，你更靠", "不断尝试、边走边看有哪些路", "先形成一个明确愿景再推进"),
]
T_F_QUESTIONS = [
    ("做决定时，你更看重", "逻辑是否成立、是否合理", "是否会影响到他人的感受"),
    ("面对别人的困境，你先想到", "问题出在哪、怎么解决", "他现在心情怎么样、需不需要安慰"),
    ("评价一件事，你的第一标准", "有没有效、对不对", "是否让人舒服、是否合适"),
    ("别人向你倾诉，你更倾向", "帮忙分析、给出对策", "先倾听共情、给情绪支持"),
    ("发生争执时，你更在意", "谁的说法更符合事实逻辑", "彼此关系有没有被伤到"),
    ("你更难忍受的是", "不合逻辑、效率低下的做法", "冷漠无情、不顾及他人的做法"),
    ("制定规则时，你更看重", "是否公正合理、可衡量", "是否照顾到每个人的感受"),
    ("别人评价你，常说你", "讲道理、就事论事", "体贴、善解人意"),
    ("面对批评，你更容易接受", "有事实依据、指出逻辑漏洞的", "语气温和、不带情绪伤害的"),
    ("做选择时，你更倾向", "先想清楚对错得失", "先确认大家都还好"),
]
TE_TI_QUESTIONS = [
    ("推进一件事时，你更习惯", "定目标、排计划、让人和事动起来", "先把概念和标准在心里理清楚"),
    ("判断一个说法对不对，你更看", "它在外部是否行得通、有没有实际效果", "它自身逻辑是否自洽、无矛盾"),
    ("遇到知识盲区，你更倾向", "找个权威来源或现成标准直接用", "自己慢慢推演直到彻底想通"),
    ("你更欣赏的思考方式", "务实、直奔结果", "精确、概念清晰"),
    ("组织信息时，你偏好", "按可执行的目标和指标来排", "按内在的逻辑分类来理"),
    ("别人质疑你的观点，你更可能", "拿事实和成效来回应", "重新审视自己的推理链条"),
    ("你做事更依赖", "外部既定的规则和流程", "自己内心的一套准则"),
    ("解决问题时，你倾向", "调动资源、快速落地", "先停下来把原理彻底弄懂"),
    ("对「效率低」这件事", "很难接受，总想优化", "不如先想清楚是不是方向错了"),
    ("你的逻辑更像", "向外输出的、用来驱动事情的", "向内收敛的、用来校准理解的"),
]
FE_FI_QUESTIONS = [
    ("表达情绪时，你更常", "照顾场合和他人感受，适时表达", "只在自己认可时表达，未必合场合"),
    ("面对群体氛围，你通常", "很敏感，会主动调和", "比较独立，不太被气氛带动"),
    ("做价值判断时，你更依据", "大家普遍认可的、公认的价值观", "自己内心确立的一套准则"),
    ("别人难过时，你倾向", "主动安慰、营造温暖氛围", "默默陪伴，但不一定说安慰的话"),
    ("你更容易被影响的评价", "来自我所在群体的整体看法", "来自我自己是否问心无愧"),
    ("在团队里，你更常扮演", "协调气氛、维系关系的角色", "坚持自己立场、少数派也认的角色"),
    ("对「合群」这件事", "比较在意，愿意适度调整自己", "不强求，宁可保留真实的自己"),
    ("你的好恶表达", "常考虑会不会让别人不舒服", "更忠于自己的真实感受"),
    ("处理人际矛盾，你倾向", "先恢复和谐关系", "先确认自己的原则没被让渡"),
    ("你更看重", "彼此相处是否融洽", "彼此是否真诚相待"),
]
PROBE_SE_NE = [
    ("在陌生城市闲逛，你更可能", "钻进一家店摸摸看看，感受当下的质感", "看到一样东西，联想到它还能变成什么"),
    ("面对一个新出现的机会，你第一反应是", "先去现场实际体验一把", "先想它能衍生出哪些可能性"),
]
PROBE_SI_NI = [
    ("遇到类似的老问题，你更常", "直接参照上次奏效的办法", "跳过细节，直接得到这次的结论"),
    ("做决定时，你更依赖", "过去积累的具体案例", "对这件事走向的整体预感"),
]

# ==================== 计分基础 ====================
OPTION_SCORE = {"A1": -1, "A2": -2, "B1": 1, "B2": 2, "N": 0}
SN_MAP = {"A1": "S", "A2": "S", "B1": "N", "B2": "N", "N": None}
TF_MAP = {"A1": "T", "A2": "T", "B1": "F", "B2": "F", "N": None}
EXTROVERT = {"Se", "Ne", "Te", "Fe"}
ALL_FUNCS = ("Se", "Si", "Ne", "Ni", "Te", "Ti", "Fe", "Fi")
FUNC_NAME = {
    "Se": "外倾感觉·当下现实即时体验", "Si": "内倾感觉·经验沉淀与熟悉感",
    "Ne": "外倾直觉·发散联想多种可能", "Ni": "内倾直觉·收敛洞察本质趋势",
    "Te": "外倾思考·外部效率标准执行", "Ti": "内倾思考·内在逻辑自洽",
    "Fe": "外倾情感·人际和谐氛围协调", "Fi": "内倾情感·个人价值内心准则",
}
STACK16 = {
    "ESTP": ("Se", "Ti", "Fe", "Ni"), "ESFP": ("Se", "Fi", "Te", "Ni"),
    "ESTJ": ("Te", "Si", "Ne", "Fi"), "ESFJ": ("Fe", "Si", "Ne", "Ti"),
    "ENTP": ("Ne", "Ti", "Fe", "Ni"), "ENFP": ("Ne", "Fi", "Te", "Ni"),
    "ENTJ": ("Te", "Ni", "Se", "Fi"), "ENFJ": ("Fe", "Ni", "Se", "Ti"),
    "ISTP": ("Ti", "Se", "Ni", "Fe"), "ISFP": ("Fi", "Se", "Ni", "Te"),
    "ISTJ": ("Si", "Te", "Fi", "Ne"), "ISFJ": ("Si", "Fe", "Ti", "Ne"),
    "INTP": ("Ti", "Ne", "Si", "Fe"), "INFP": ("Fi", "Ne", "Si", "Te"),
    "INTJ": ("Ni", "Te", "Fi", "Se"), "INFJ": ("Ni", "Fe", "Ti", "Se"),
}


def blank_scores():
    """八维全零字典（统一构造，避免各处手写漏键）"""
    return {k: 0 for k in ALL_FUNCS}


def norm_all(scores):
    """
    动态归一化：按当前分集最大绝对值缩放到 0~1。
    【设计】不写死分母，避免 v4 之前 main(/12) 与 type_engine(/16) 双标准导致同分不同结论。
    """
    mx = max((abs(v) for v in scores.values()), default=0)
    if mx <= 0:
        return {k: 0.0 for k in scores}
    return {k: min(abs(val) / mx, 1.0) for k, val in scores.items()}


# ==================== 判定引擎 ====================
def determine_type(scores):
    """
    堆叠判定：全局最高分 = 主导功能；主导态度决定首字母；查表补完整类型。
    【BUG-1 修复】全零分 / 全平等无效分集 → 返回 (None, None, None, flags)，
    不再返回 (None, None, None, [...]) 后被上层当元组解包打印而崩溃。
    """
    flags = []
    p = norm_all(scores)
    order = sorted(scores.items(), key=lambda kv: abs(kv[1]), reverse=True)
    dom, dom_v = order[0][0], order[0][1]
    second, second_v = order[1][0], order[1][1]

    # 无效分集：全部为 0（未答题 / 全选"不确定"）→ 不可判定
    if abs(dom_v) < 1e-9:
        return None, None, None, ["全部功能分为 0（未有效作答），无法判定类型"]

    if abs(abs(dom_v) - abs(second_v)) < 1e-9 and len(set(scores.values())) <= 1:
        flags.append("所有功能分完全相同，判定无意义")

    if p[dom] - p[second] < 0.06:
        flags.append("主导功能不明确（最高两项强度接近）")

    attitude = "E" if dom in EXTROVERT else "I"

    if dom in ("Se", "Ne"):
        t, f = p["Ti"], p["Fi"]
        if abs(t - f) < 0.05:
            flags.append("辅助判断 Ti/Fi 接近，类型在 xSTP/xSFP 间不稳定")
        code = ("E" + ("S" if dom == "Se" else "N") + ("T" if t >= f else "F") + "P")
    elif dom in ("Si", "Ni"):
        t, f = p["Te"], p["Fe"]
        if abs(t - f) < 0.05:
            flags.append("辅助判断 Te/Fe 接近，类型在 xSTJ/xSFJ 间不稳定")
        code = ("I" + ("S" if dom == "Si" else "N") + ("T" if t >= f else "F") + "J")
    elif dom in ("Te", "Fe"):
        s, n = p["Si"], p["Ni"]
        if abs(s - n) < 0.05:
            flags.append("辅助感知 Si/Ni 接近，类型在 xSTJ/xNTJ 间不稳定")
        code = ("E" + ("S" if s >= n else "N") + ("T" if dom == "Te" else "F") + "J")
    else:  # Ti / Fi 主导
        se, ne = p["Se"], p["Ne"]
        if abs(se - ne) < 0.05:
            flags.append("辅助感知 Se/Ne 接近，类型在 xSTP/xNTP 间不稳定")
        code = ("I" + ("S" if se >= ne else "N") + ("T" if dom == "Ti" else "F") + "P")

    # 态度临界
    if p[second] > p[dom] * 0.85 and (second in EXTROVERT) != (dom in EXTROVERT):
        flags.append("主导与次高功能态度相反且接近，首字母判定存疑")

    return code, STACK16[code], dom, flags


# ==================== 附加题 ====================
PROBE_BANK = {"Se/Ne": PROBE_SE_NE, "Si/Ni": PROBE_SI_NI}
PROBE_HIT_BONUS = 3
PROBE_DIFF_MAX = 3        # 互斥对原始分差 <=3 视为拉扯
PROBE_STR_MIN = 4.0       # 且平均强度 >=4，避免 Si=1/Ni=1 双低误触发


def check_probe_conflict(scores):
    """
    扫描互斥感知对（Se/Ne、Si/Ni）是否拉扯。
    【设计】不要求互斥对是全局 top2：Ti第1、Se第2、Ne第3 同样要触发，
    否则最需要裁决的边界反而被漏掉。
    """
    pairs = [(("Se", "Ne"), "Se/Ne"), (("Si", "Ni"), "Si/Ni")]
    best, second = None, None
    for (x, y), kind in pairs:
        a, b = scores.get(x, 0), scores.get(y, 0)
        if a * b <= 0:          # 必须同号（一正一负说明强度悬殊，非拉扯）
            continue
        if abs(abs(a) - abs(b)) <= PROBE_DIFF_MAX:
            strength = (abs(a) + abs(b)) / 2.0
            if strength >= PROBE_STR_MIN and (best is None or strength > best):
                best, second = strength, kind
    return second


def apply_probe(raw_scores, kind, answers):
    """
    【BUG-2 修复】返回「完整八维分」，而非只含两个功能的字典。
    旧版返回 s = {fe:.., fi:..} 只有两键，上层 scores = apply_probe(...) 后
    其余六维消失，总分骤降、主导翻转（实测 ESTP → ENTP）。
    """
    s = dict(raw_scores)                 # 保留原有全部键
    for k in ALL_FUNCS:
        s.setdefault(k, 0)
    fe, fi = kind.split("/")
    bank = PROBE_BANK.get(kind, [])
    for idx, choice in enumerate(answers):
        if idx >= len(bank):
            break
        hit = fe if choice == 1 else fi
        s[hit] = s.get(hit, 0) + (-PROBE_HIT_BONUS if hit in EXTROVERT else PROBE_HIT_BONUS)
    return s


# ==================== 交互 ====================
def ask(question):
    print("\n" + question[0])
    print("   A. " + question[1])
    print("   B. " + question[2])
    print("   1=比较符合A  2=非常符合A   0=不确定   3=比较符合B  4=非常符合B")
    m = {"1": "A1", "2": "A2", "0": "N", "3": "B1", "4": "B2"}
    while True:
        try:
            c = input("   你的选择> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n   （中断，按「不确定」计）")
            return "N"
        if c in m:
            return m[c]
        print("   请输入 0~4")


def run_axis(rounds, demo_kind, axis="perceiving"):
    if axis == "perceiving":
        big_q, col1, col2 = S_N_QUESTIONS, SE_SI_QUESTIONS, NE_NI_QUESTIONS
        k1a, k1b, k2a, k2b = "Se", "Si", "Ne", "Ni"
        bmap, pos = SN_MAP, "S"
        title = "感知轴（S/N 大方向 · Se/Si · Ne/Ni）"
    else:
        big_q, col1, col2 = T_F_QUESTIONS, TE_TI_QUESTIONS, FE_FI_QUESTIONS
        k1a, k1b, k2a, k2b = "Te", "Ti", "Fe", "Fi"
        bmap, pos = TF_MAP, "T"
        # 【BUG-3 修复】旧版此处为
        #   big_q, col1, col2 = T_F_QUESTIONS, TE_TI_QUESTIONS, NE_NI_QUESTIONS if False else FE_FI_QUESTIONS
        # 是复制感知轴代码时的残留，`if False else` 永远取 FE_FI_QUESTIONS。
        # 结果虽正确，但属于误导性死代码，已清除。
        title = "判断轴（T/F 大方向 · Te/Ti · Fe/Fi）"

    scores = {k1a: 0, k1b: 0, k2a: 0, k2b: 0}
    votes = []
    print("\n" + "=" * 58)
    print("  " + title)
    print("=" * 58)

    for r in range(rounds):
        print("\n--- 第 %d 轮 / 共 %d 轮 ---" % (r + 1, rounds))
        bq = big_q[r % len(big_q)]
        ans = _demo_answer(bq, demo_kind, axis=axis, kind="big") if demo_kind else ask(bq)
        bd = bmap.get(ans)
        w1 = w2 = 1
        fixed = True
        if bd == pos:
            w1 = 2
            votes.append(1)
        elif bd is not None:
            w2 = 2
            votes.append(-1)
        else:
            fixed = False
            votes.append(0)

        if fixed:
            cols = [(col1, k1a, k1b, w1), (col2, k2a, k2b, w2)]
        else:
            order = random.sample([(col1, k1a, k1b, w1), (col2, k2a, k2b, w2)], 2)
            cols = order

        for col, ka, kb, w in cols:
            q = col[r % len(col)]
            a = _demo_answer(q, demo_kind, axis=axis, kind="func") if demo_kind else ask(q)
            v = OPTION_SCORE[a]
            if v < 0:
                scores[ka] += v * w
            elif v > 0:
                scores[kb] += v * w

    total = sum(votes)
    if axis == "perceiving":
        txt = "偏S" if total >= 2 else ("偏N" if total <= -2 else "均衡/死区")
        print("\n[感知轴] S/N 大方向投票: %+d  ->  %s" % (total, txt))
    else:
        txt = "偏T" if total >= 2 else ("偏F" if total <= -2 else "均衡/死区")
        print("\n[判断轴] T/F 大方向投票: %+d  ->  %s" % (total, txt))
    return scores


def _demo_answer(q, kind, axis, kind2):
    """demo 模式模拟作答（关键词匹配，题库改动可能影响，仅用于演示）"""
    text = "".join(q)
    if kind2 == "big":
        if axis == "perceiving":
            return "A1" if kind[0] in "SI" else "B1"
        return "A1" if kind in ("estp", "estj", "istp", "istj", "intp", "intj") else "B1"
    extro = kind[0] in "E"
    if axis == "perceiving":
        if any(k in text for k in ("Se", "Si", "新鲜", "经验", "当下", "习惯")):
            return "A1" if ("S" in kind and extro) else ("B1" if "S" in kind else "N")
        return "A1" if ("N" in kind and extro) else "B1"
    if any(k in text for k in ("Te", "Ti", "逻辑", "效率", "目标", "原理")):
        return "A1" if ("T" in kind and extro) else "B1"
    return "A1" if ("F" in kind and extro) else "B1"


# ==================== 报告 ====================
def report(scores, tag=""):
    code, stack, dom, flags = determine_type(scores)
    p = norm_all(scores)
    print("\n" + "=" * 58)
    print("  【八维原始分】外倾负/内倾正，绝对值=强度")
    print("=" * 58)
    ranked = sorted(scores.items(), key=lambda kv: abs(kv[1]), reverse=True)
    for k, v in ranked:
        bar = "█" * int(round(p[k] * 20))
        print("   %-3s %+4d  强度%.3f   %-26s %s" % (k, v, p[k], "", bar))
    print("\n   功能说明：")
    for k, _ in ranked[:4]:
        print("     %s = %s" % (k, FUNC_NAME[k]))

    print("\n" + "=" * 58)
    if code is None:
        print("  ★ 无法判定类型")
        print("    ⚠ 提示：")
        for f in flags:
            print("       · " + f)
        return "INVALID", flags
    print("  ★ 类 型：%-6s 堆叠：%s" % (code, "-".join(stack)))
    print("    主导功能：%s" % dom)
    if flags:
        print("    ⚠ 提示：")
        for f in flags:
            print("       · " + f)
    else:
        print("  （无边界警告）")
    try:
        fn = "mbti_report%s.txt" % (("_" + tag) if tag else "")
        with open(fn, "w", encoding="utf-8") as fh:
            fh.write("类型: %s\n堆叠: %s\n主导: %s\n" % (code, "-".join(stack), dom))
            fh.write("原始分: %s\n提示: %s\n" % (scores, "; ".join(flags) or "无"))
        print("\n报告已导出：%s" % fn)
    except Exception as e:
        print("\n（报告导出失败，不影响结果：%s）" % e)
    return code, flags


DEMO_PROFILES = {
    "estp": {"Se": -9, "Si": 2, "Ne": -4, "Ni": 1, "Te": -3, "Ti": 6, "Fe": -2, "Fi": 1},
    "esfp": {"Se": -9, "Si": 2, "Ne": -3, "Ni": 1, "Te": -2, "Ti": 1, "Fe": -2, "Fi": 6},
    "istp": {"Se": -5, "Si": 2, "Ne": -3, "Ni": 1, "Te": -2, "Ti": 8, "Fe": -2, "Fi": 2},
    "intp": {"Se": -2, "Si": 3, "Ne": -6, "Ni": 2, "Te": -2, "Ti": 8, "Fe": -2, "Fi": 2},
    "intj": {"Se": -2, "Si": 2, "Ne": -4, "Ni": 8, "Te": -6, "Ti": 2, "Fe": -1, "Fi": 2},
    "infj": {"Se": -2, "Si": 2, "Ne": -4, "Ni": 8, "Te": -2, "Ti": 2, "Fe": -6, "Fi": 3},
    "estj": {"Se": -3, "Si": 6, "Ne": -2, "Ni": 1, "Te": -8, "Ti": 2, "Fe": -2, "Fi": 2},
    "istj": {"Se": -2, "Si": 8, "Ne": -2, "Ni": 1, "Te": -5, "Ti": 2, "Fe": -2, "Fi": 3},
    "esfj": {"Se": -2, "Si": 7, "Ne": -2, "Ni": 1, "Te": -2, "Ti": 2, "Fe": -8, "Fi": 3},
    "sene": {"Se": -8, "Si": 1, "Ne": -8, "Ni": 1, "Te": -2, "Ti": 4, "Fe": -2, "Fi": 1},
    "nini": {"Se": -2, "Si": 8, "Ne": -3, "Ni": 8, "Te": -2, "Ti": 4, "Fe": -2, "Fi": 2},
}


def selftest():
    print("【自检 1】标杆类型：")
    ok = 0
    expect = {"estp": "ESTP", "esfp": "ESFP", "istp": "ISTP", "intp": "INTP",
              "intj": "INTJ", "infj": "INFJ", "estj": "ESTJ", "istj": "ISTJ",
              "esfj": "ESFJ"}
    for k, v in expect.items():
        c, st, d, f = determine_type(DEMO_PROFILES[k])
        good = (c == v)
        ok += good
        print("  %s %-5s -> %-5s %-16s dom=%s" % ("OK " if good else "BAD", k, c, "-".join(st), d))
    print("  通过 %d/%d" % (ok, len(expect)))

    print("\n【自检 2】BUG-1 全零分不得崩溃：")
    for name, z in [("全零", blank_scores()),
                    ("缺键", {"Se": 0, "Si": 0}),
                    ("全相等", {k: 3 for k in ALL_FUNCS})]:
        try:
            c, st, d, f = determine_type(z)
            print("  OK  %-6s -> code=%s flags=%s" % (name, c, (f or [])[:1]))
        except Exception as e:
            print("  BAD %-6s 抛异常 %s: %s" % (name, type(e).__name__, e))

    print("\n【自检 3】BUG-2 附加题回收须保留八维：")
    raw = dict(DEMO_PROFILES["sene"])
    merged = apply_probe(raw, "Se/Ne", [1, 1])
    lost = [k for k in ALL_FUNCS if k not in merged]
    print("  原始键数=%d  回收后键数=%d  丢失=%s" % (len(raw), len(merged), lost or "无"))
    print("  Se: %d -> %d （外倾命中应更负）" % (raw["Se"], merged["Se"]))
    c1, _, _, _ = determine_type(raw)
    c2, st2, _, _ = determine_type(merged)
    print("  回收前=%s  回收后=%s  %s" % (c1, c2, "OK" if c2 == "ESTP" else "BAD"))

    print("\n【自检 4】附加题触发边界：")
    cases = [
        ({"Se": -8, "Ne": -5, "Ti": 8}, "Se/Ne", "Ti第1/Se≈Ne →应触发"),
        ({"Se": -8, "Ne": -3, "Ti": 8}, None, "差5 →不应触发"),
        ({"Se": -8, "Ne": -5}, "Se/Ne", "真并列 →应触发"),
        ({"Se": -8, "Ne": -4}, None, "差4 →不应触发"),
        ({"Si": 8, "Ni": 7, "Ti": 3}, "Si/Ni", "Si≈Ni高 →应触发"),
        ({"Si": 1, "Ni": 1, "Se": -8}, None, "双低 →不应触发"),
    ]
    for sc, want, desc in cases:
        full = blank_scores()
        full.update(sc)
        got = check_probe_conflict(full)
        print("  %s %-22s -> %s" % ("OK " if got == want else "BAD", desc, got or "不触发"))

    print("\n【自检 5】死代码已清除：")
    # 只扫"未注释的赋值行"，避免文档字符串/注释/本检测行自身造成误报
    # 用 AST 只看"真正会执行的赋值语句"，彻底排除注释/docstring/本函数自身的干扰
    import ast
    hit = 0
    try:
        tree = ast.parse(open(__file__, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for sub in ast.walk(node.value):
                    if (isinstance(sub, ast.IfExp)
                            and getattr(sub.test, "value", None) is False):
                        hit += 1
    except Exception:
        hit = -1
    print("  %s 含死代码 'if False else'" % ("BAD 仍" if hit else "OK  不"))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if args and args[0] == "selftest":
        return selftest()
    if args and args[0] == "demo":
        name = args[1] if len(args) > 1 else "estp"
        prof = DEMO_PROFILES.get(name, DEMO_PROFILES["estp"])
        print("（demo 画像：%s）" % name)
        scores = dict(prof)
        if name in ("sene", "nini"):
            kind = check_probe_conflict(scores)
            print("\n[附加题] 检测到互斥拉扯：%s" % kind)
            if kind:
                bank = PROBE_BANK[kind]
                ans = []
                for i, q in enumerate(bank):
                    print("\n  Q%d %s  A.%s  B.%s" % (i + 1, q[0], q[1], q[2]))
                    ans.append(1)   # demo 默认选 A（外倾功能）
                scores = apply_probe(scores, kind, ans)
                print("\n[附加题] 已回收加分，复判：")
        report(scores, tag="demo_" + name)
        return
    try:
        rounds = max(1, min(10, int(args[0])))
    except (ValueError, IndexError):
        rounds = 8
    print("=" * 58)
    print("  MBTI 八维测评 · 每轴 %d 轮（共约 %d 题）" % (rounds, rounds * 3 * 2))
    print("=" * 58)
    per = run_axis(rounds, None, "perceiving")
    jud = run_axis(rounds, None, "judging")
    scores = blank_scores()
    scores.update(per)
    scores.update(jud)
    kind = check_probe_conflict(scores)
    if kind:
        print("\n" + "=" * 58)
        print("  【附加题】检测到 %s 拉扯，追加 2 题裁决" % kind)
        print("=" * 58)
        ans = []
        for i, q in enumerate(PROBE_BANK[kind]):
            ans.append(1 if ask(q) in ("A1", "A2") else 2)
        scores = apply_probe(scores, kind, ans)
        print("\n[附加题] 已回收，重新判定：")
    report(scores)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n（已取消）")
        sys.exit(130)
