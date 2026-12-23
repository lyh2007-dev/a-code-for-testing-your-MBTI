#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mbti_single.py —— MBTI 八维测评 · 单文件零依赖版【修复版】
==================================================
无需任何外部文件、无需 pip 安装，拷贝这一个文件即可运行。
符号约定（全局统一）：
    外倾功能 (Se/Ne/Te/Fe) 记负分，内倾功能 (Si/Ni/Ti/Fi) 记正分，绝对值 = 强度
归一化：abs(分数) / 16，上限1.0，与 type_engine.py 对齐
流程：
    ① 感知轴答题 -> Se/Si/Ne/Ni
    ② 判断轴答题 -> Te/Ti/Fe/Fi
    ③ 堆叠判定   -> 四字母类型 + 功能堆叠
    ④ 附加题闭环 -> 互斥并列时作答回收复判
    ⑤ 输出报告
用法：
    python mbti_single.py                # 完整交互测评（每轴 8 轮）
    python mbti_single.py 10             # 每轴 10 轮
    python mbti_single.py demo estp      # 秒看报告，不交互
    python mbti_single.py demo sene      # 看互斥附加题闭环
    python mbti_single.py selftest       # 内置用例自检
"""
import sys
import random
# Windows 控制台 UTF-8 兜底（防止中文乱码 / GBK 编码报错）
try:
    if sys.platform.startswith("win"):
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")
except Exception:
    pass
# ==================================================================
# 第一部分：感知轴（S/N 大方向 + Se/Si + Ne/Ni）
# ==================================================================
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
# Se(-) / Si(+)  外倾感觉 vs 内倾感觉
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
# Ne(-) / Ni(+)  外倾直觉 vs 内倾直觉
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
# 互斥附加题：Se vs Ne
PROBE_SE_NE = [
    ("在陌生城市闲逛，你更可能", "钻进一家店摸摸看看，感受当下的质感", "看到一样东西，联想到它还能变成什么"),
    ("面对一个新出现的机会，你第一反应是", "先去现场实际体验一把", "先想它能衍生出哪些可能性"),
]
# 互斥附加题：Si vs Ni
PROBE_SI_NI = [
    ("遇到类似的老问题，你更常", "直接参照上次奏效的办法", "跳过细节，直接得到这次的结论"),
    ("做决定时，你更依赖", "过去积累的具体案例", "对这件事走向的整体预感"),
]
# ==================================================================
# 第二部分：判断轴（T/F 大方向 + Te/Ti + Fe/Fi）
# ==================================================================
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
# Te(-) / Ti(+)  外倾思考 vs 内倾思考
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
# Fe(-) / FI(+)  外倾情感 vs 内倾情感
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
# ==================================================================
# 第三部分：计分工具
# ==================================================================
OPTION_SCORE = {"A1": -1, "A2": -2, "B1": 1, "B2": 2, "N": 0}
MAX_RAW = 4 * 5
SN_MAP = {"A1": "S", "A2": "S", "B1": "N", "B2": "N", "N": None}
TF_MAP = {"A1": "T", "A2": "T", "B1": "F", "B2": "F", "N": None}
FUNC_NAME = {
    "Se": "外倾感觉·当下现实即时体验", "Si": "内倾感觉·经验沉淀与熟悉感",
    "Ne": "外倾直觉·发散联想多种可能", "Ni": "内倾直觉·收敛洞察本质趋势",
    "Te": "外倾思考·外部效率标准执行", "Ti": "内倾思考·内在逻辑自洽",
    "Fe": "外倾情感·人际和谐氛围协调", "Fi": "内倾情感·个人价值内心准则",
}
EXTROVERT = {"Se", "Ne", "Te", "Fe"}

def norm(v):
    """【修复】把功能原始分归一化为 0~1 的强度（外倾取绝对值），分母16，对齐type_engine"""
    return min(abs(v) / 16.0, 1.0)

# ==================================================================
# 第四部分：类型判定引擎（标准八维功能堆叠）
# ==================================================================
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
def determine_type(scores):
    """
    堆叠判定：全局最高分功能 = 主导功能
      · 主导功能的态度决定类型首字母 E/I
      · 感知主导 -> 辅助为内倾判断 Ti/Fi (Se,Ne) 或 Te/Fe (Si,Ni)
      · 判断主导 -> 辅助为感知功能
    返回 (type, stack, dom, flags)
    """
    order = sorted(scores.items(), key=lambda kv: norm(kv[1]), reverse=True)
    dom, dom_v = order[0]
    second, second_v = order[1]
    flags = []
    # 主导不明确：最高与次高强度过于接近
    if norm(dom_v) - norm(second_v) < 0.06:
        flags.append("主导功能不明确（最高两项强度接近）")
    attitude = "E" if dom in EXTROVERT else "I"
    p = {k: norm(v) for k, v in scores.items()}
    if dom in ("Se", "Ne"):          # 感知外倾主导 -> 辅助 Ti/Fi
        t, f = p["Ti"], p["Fi"]
        if abs(t - f) < 0.05:
            flags.append("辅助判断 Ti/Fi 接近，类型在 xSTP/xSFP 间不稳定")
        code = ("E" + "S" + ("T" if t >= f else "F") + "P") if dom == "Se" \
            else ("E" + "N" + ("T" if t >= f else "F") + "P")
    elif dom in ("Si", "Ni"):        # 感知内倾主导 -> 辅助 Te/Fe
        t, f = p["Te"], p["Fe"]
        if abs(t - f) < 0.05:
            flags.append("辅助判断 Te/Fe 接近，类型在 xSTJ/xSFJ 间不稳定")
        code = ("I" + "S" + ("T" if t >= f else "F") + "J") if dom == "Si" \
            else ("I" + "N" + ("T" if t >= f else "F") + "J")
    elif dom in ("Te", "Fe"):        # 判断外倾主导 -> 辅助 Si/Ni
        s, n = p["Si"], p["Ni"]
        if abs(s - n) < 0.05:
            flags.append("辅助感知 Si/Ni 接近，类型在 xSTJ/xNTJ 间不稳定")
        letter_s = "S" if s >= n else "N"
        code = ("E" + letter_s + ("T" if dom == "Te" else "F") + "J")
    else:                            # Ti / Fi 主导 -> 辅助 Se/Ne
        se, ne = p["Se"], p["Ne"]
        if abs(se - ne) < 0.05:
            flags.append("辅助感知 Se/Ne 接近，类型在 xSTP/xNTP 间不稳定")
        letter_n = "S" if se >= ne else "N"
        code = ("I" + letter_n + ("T" if dom == "Ti" else "F") + "P")
    # 态度临界：主导与次高强度接近且态度相反
    if norm(second_v) > norm(dom_v) * 0.85 and \
            (second in EXTROVERT) != (dom in EXTROVERT):
        flags.append("主导与次高功能态度相反且接近，首字母判定存疑")
    return code, STACK16[code], dom, flags
# ---- 互斥附加题：触发与回收 --------------------------------------
def check_probe_conflict(scores):
    """
    检测需要附加题验证的互斥并列：
      Se 与 Ne 同为最高且分差 < 0.25(归一化) -> 返 'Se/Ne'
      Si 与 Ni 同理 -> 'Si/Ni'
    """
    p = {k: norm(v) for k, v in scores.items()}
    top = sorted(p.items(), key=lambda kv: kv[1], reverse=True)[:2]
    (a, av), (b, bv) = top
    if abs(av - bv) < 0.25:
        if {a, b} == {"Se", "Ne"}:
            return "Se/Ne"
        if {a, b} == {"Si", "Ni"}:
            return "Si/Ni"
    return None
PROBE_BANK = {"Se/Ne": PROBE_SE_NE, "Si/Ni": PROBE_SI_NI}
PROBE_HIT_BONUS = 3
def apply_probe(raw_scores, kind, answers):
    """
    附加题回收：命中的功能按态度方向加分
    （外倾往更负增强，内倾往更正增强，保证 norm=abs 后强度上升）
    """
    s = dict(raw_scores)
    fe, fi = (kind.split("/"))
    for idx, choice in enumerate(answers):
        if idx >= len(PROBE_BANK[kind]):
            break
        hit = fe if choice == 1 else fi
        s[hit] = s.get(hit, 0) + (-PROBE_HIT_BONUS if hit in EXTROVERT else PROBE_HIT_BONUS)
    return s
# ==================================================================
# 第五部分：答题流程
# ==================================================================
def ask(question, opts):
    """交互出题。question: (题干, A选项, B选项) -> 返回 A1/A2/B1/B2/N"""
    print("\n" + question[0])
    print("   A. " + question[1])
    print("   B. " + question[2])
    print("   1=比较符合A  2=非常符合A   0=不确定   3=比较符合B  4=非常符合B")
    while True:
        try:
            c = input("   你的选择> ").strip()
        except EOFError:
            return "N"
        m = {"1": "A1", "2": "A2", "0": "N", "3": "B1", "4": "B2"}
        if c in m:
            return m[c]
        print("   请输入 0~4")
def score_pair(qlist, big_map, key_a, key_b, answers):
    """按答案累计两个功能分。big_map: 大方向题映射；key_a/key_b: 两列功能名"""
    raw = {key_a: 0, key_b: 0}
    big = []
    for q, ans in zip(qlist, answers):
        v = OPTION_SCORE[ans]
        if v == 0:
            continue
        if big_map[ans] is not None:
            big.append(1 if big_map[ans] == "T" or big_map[ans] == "S" else -1)
        # 功能题：A 侧记 key_a(外倾负)，B 侧记 key_b(内倾正)
        if ans in ("A1", "A2"):
            raw[key_a] += v          # v 为负
        elif ans in ("B1", "B2"):
            raw[key_b] += v          # v 为正
    big_dir = sum(big)
    return raw, big_dir
def run_axis(rounds, demo_kind, axis="perceiving"):
    """
    跑一个轴，返回八维分中属于该轴的 4 个功能原始分。
    每轮: 大方向题 x1 -> 功能题A -> 功能题B
    大方向: 偏S/T -> 对应外倾列 x2 ; 偏N/F -> 内倾列 x2 ; 居中 -> 都 x1 且功能题随机序
    """
    if axis == "perceiving":
        big_q, col1, col2 = S_N_QUESTIONS, SE_SI_QUESTIONS, NE_NI_QUESTIONS
        k1a, k1b, k2a, k2b = "Se", "Si", "Ne", "Ni"
        bmap = SN_MAP
        title = "感知轴（S/N 大方向 · Se/Si · Ne/Ni）"
    else:
        big_q, col1, col2 = T_F_QUESTIONS, TE_TI_QUESTIONS, FE_FI_QUESTIONS
        k1a, k1b, k2a, k2b = "Te", "Ti", "Fe", "Fi"
        bmap = TF_MAP
        title = "判断轴（T/F 大方向 · Te/Ti · Fe/Fi）"
    scores = {k1a: 0, k1b: 0, k2a: 0, k2b: 0}
    big_votes = []
    print("\n" + "=" * 58)
    print("  " + title)
    print("=" * 58)
    for r in range(rounds):
        print("\n--- 第 %d 轮 / 共 %d 轮 ---" % (r + 1, rounds))
        # 大方向题
        bq = big_q[r % len(big_q)]
        if demo_kind:
            ans = _demo_answer(bq, demo_kind, axis=axis, kind="big")
        else:
            ans = ask(bq, None)
        bd = bmap[ans]
        w1 = w2 = 1
        order_fixed = True
        if bd == ("S" if axis == "perceiving" else "T"):
            w1 = 2                       # 偏S -> Se/Si x2 ; 偏T -> Te/Ti x2
            big_votes.append(1)
        elif bd == ("N" if axis == "perceiving" else "F"):
            w2 = 2
            big_votes.append(-1)
        else:
            order_fixed = False
            big_votes.append(0)
        # 功能题顺序
        first, second = (col1, col2) if order_fixed else random.sample([col1, col2], 2)
        ka1, kb1 = (k1a, k1b) if first is col1 else (k2a, k2b)
        ka2, kb2 = (k1a, k1b) if second is col1 else (k2a, k2b)
        wa = w1 if first is col1 else w2
        wb = w1 if second is col1 else w2
        for col, ka, kb, w in ((first, ka1, kb1, wa), (second, ka2, kb2, wb)):
            q = col[r % len(col)]
            if demo_kind:
                a = _demo_answer(q, demo_kind, axis=axis, kind="func")
            else:
                a = ask(q, None)
            v = OPTION_SCORE[a]
            if v < 0:
                scores[ka] += v * w
            elif v > 0:
                scores[kb] += v * w
    total = sum(big_votes)
    if axis == "perceiving":
        print("\n[感知轴] S/N 大方向投票: %+d  ->  %s" %
              (total, "偏S" if total >= 2 else ("偏N" if total <= -2 else "均衡/死区")))
    else:
        print("\n[判断轴] T/F 大方向投票: %+d  ->  %s" %
              (total, "偏T" if total >= 2 else ("偏F" if total <= -2 else "均衡/死区")))
    return scores
def _demo_answer(q, kind, axis, kind2):
    """demo 模式：按画像关键字给一个确定的倾向答案"""
    text = "".join(q)
    if kind2 == "big":
        if axis == "perceiving":
            return "A1" if kind[0] in "SI" else "B1"
        return "A1" if kind in ("estj",) or "T" in kind.upper()[:0] else "B1"
    # 功能题：按画像首字母决定外倾/内倾，按具体功能决定走哪一列
    extro = kind[0] in "E"
    if axis == "perceiving":
        if "Se" in text or "Si" in text or "新鲜" in text or "经验" in text:
            return "A1" if "S" in kind and extro else ("B1" if "S" in kind else "N")
        return "A1" if "N" in kind and extro else "B1"
    else:
        if "Te" in text or "Ti" in text or "逻辑" in text or "效率" in text or "目标" in text:
            return "A1" if "T" in kind and extro else "B1"
        return "A1" if "F" in kind and extro else "B1"
# ---- demo 画像（直接给八维分，保证结果可预期） -------------------
DEMO_PROFILES = {
    "estp": {"Se": -9, "Si": 2, "Ne": -4, "Ni": 1, "Te": -3, "Ti": 6, "Fe": -2, "Fi": 1},
    "esfp": {"Se": -9, "Si": 2, "Ne": -3, "Ni": 1, "Te": -2, "Ti": 1, "Fe": -2, "Fi": 6},
    "istp": {"Se": -5, "Si": 2, "Ne": -3, "Ni": 1, "Te": -2, "Ti": 8, "Fe": -2, "Fi": 2},
    "intp": {"Se": -2, "Si": 3, "Ne": -6, "Ni": 2, "Te": -2, "Ti": 8, "Fe": -2, "Fi": 2},
    "intj": {"Se": -2, "Si": 2, "Ne": -4, "Ni": 8, "Te": -6, "Ti": 2, "Fe": -1, "Fi": 2},
    "infj": {"Se": -2, "Si": 2, "Ne": -4, "Ni": 8, "Te": -2, "Ti": 2, "Fe": -6, "Fi": 3},
    "estj": {"Se": -3, "Si": 6, "Ne": -2, "Ni": 1, "Te": -8, "Ti": 2, "Fe": -2, "Fi": 2},
    "istj": {"Se": -2, "Si": 8, "Ne": -2, "Ni": 1, "Te": -5, "Ti": 2, "Fe": -2, "Fi": 3},
    "esfj": {"Se": -2, "Si": 7, "Ne": -2, "Ni": 1, "Te": -2, "Ti": 2, "Fe": -7, "Fi": 3},
    "sene": {"Se": -8, "Si": 1, "Ne": -8, "Ni": 1, "Te": -2, "Ti": 4, "Fe": -2, "Fi": 2},
    "nini": {"Se": -2, "Si": 6, "Ne": -2, "Ni": 6, "Te": -4, "Ti": 2, "Fe": -2, "Fi": 2},
}
# ==================================================================
# 第六部分：报告输出
# ==================================================================
def print_report(scores, t, stack, dom, flags, probe_info=None):
    print("\n" + "=" * 58)
    print("  测 评 报 告")
    print("=" * 58)
    print("\n【八维原始分】外倾为负 / 内倾为正，绝对值 = 强度")
    for k in ("Se", "Si", "Ne", "Ni", "Te", "Ti", "Fe", "Fi"):
        v = scores.get(k, 0)
        tag = "外倾" if k in EXTROVERT else "内倾"
        bar = "█" * int(norm(v) * 16)
        print("   %-3s [%s] %+4d  %-18s %s" % (k, tag, v, bar, FUNC_NAME[k]))
    order = sorted(scores.items(), key=lambda kv: norm(kv[1]), reverse=True)
    print("\n【功能强度排序】")
    print("   " + "  ".join("%s(%.2f)" % (k, norm(v)) for k, v in order))
    if probe_info:
        print("\n【附加题】%s" % probe_info)
    print("\n【判定结果】")
    print("   主导功能 : %s" % dom)
    print("   功能堆叠 : %s" % "-".join(stack))
    print("   ★ 类 型  : %s" % t)
    if flags:
        print("\n   ⚠ 提示：")
        for f in flags:
            print("     - %s" % f)
    else:
        print("\n   （判定无明显冲突）")
    print("\n" + "=" * 58)
# ==================================================================
# 第七部分：主流程
# ==================================================================
def run_probe_flow(scores):
    """检测互斥并列 -> 出题 -> 回收 -> 返回(new_scores, 说明)"""
    kind = check_probe_conflict(scores)
    if not kind:
        return scores, None
    print("\n" + "=" * 58)
    print("  检测到 %s 强度并列（均为最高），需附加题验证" % kind)
    print("=" * 58)
    answers = []
    for i, q in enumerate(PROBE_BANK[kind], 1):
        print("\n附加题 %d/%d" % (i, len(PROBE_BANK[kind])))
        print("   A. " + q[1])
        print("   B. " + q[2])
        while True:
            c = input("   1=A  2=非常A  3=B  4=非常B  > ").strip()
            if c in ("1", "2", "3", "4"):
                answers.append(1 if c in ("1", "2") else 2)
                break
    new = apply_probe(scores, kind, answers)
    return new, "已作答 %d 道 %s 附加题，命中功能加分后复判" % (len(answers), kind)
def selftest():
    cases = [
        ("estp", "ESTP"), ("esfp", "ESFP"), ("istp", "ISTP"), ("istj", "ISTJ"),
        ("intp", "INTP"), ("intj", "INTJ"), ("infj", "INFJ"), ("estj", "ESTJ"),
    ]
    print("【自检】标杆用例：")
    ok = 0
    for key, expect in cases:
        s = dict(DEMO_PROFILES[key])
        t, stack, dom, flags = determine_type(s)
        flag = "OK " if t == expect else "NG "
        if t == expect:
            ok += 1
        print("  %s %-6s -> %-5s %-16s dom=%s" % (flag, key, t, "-".join(stack), dom))
    print("  通过 %d/%d" % (ok, len(cases)))
    print("\n【自检】互斥附加题闭环：")
    s = dict(DEMO_PROFILES["sene"])
    k = check_probe_conflict(s)
    print("  sene 初始冲突: %s" % k)
    s2 = apply_probe(s, k, [1, 1])
    t2, st2, d2, _ = determine_type(s2)
    print("  作答 选Se/Se -> %s (%s)" % (t2, "-".join(st2)))
    s3 = apply_probe(s, k, [2, 2])
    t3, st3, d3, _ = determine_type(s3)
    print("  作答 选Ne/Ne -> %s (%s)" % (t3, "-".join(st3)))
    s = dict(DEMO_PROFILES["nini"])
    k = check_probe_conflict(s)
    s2 = apply_probe(s, k, [1, 1])
    t2, st2, d2, _ = determine_type(s2)
    print("  nini 冲突=%s -> 选Si/Si -> %s (%s)" % (k, t2, "-".join(st2)))
    print("\n自检结束。")
def main():
    args = sys.argv[1:]
    if args and args[0] == "selftest":
        selftest()
        return
    if args and args[0] == "demo":
        key = args[1] if len(args) > 1 else "estp"
        s = dict(DEMO_PROFILES.get(key, DEMO_PROFILES["estp"]))
        t, stack, dom, flags = determine_type(s)
        s2, info = run_probe_flow_auto(s)
        if info:
            t, stack, dom, flags = determine_type(s2)
        print_report(s2 if info else s, t, stack, dom, flags, info)
        return
    rounds = 8
    if args and args[0].isdigit():
        rounds = max(3, min(10, int(args[0])))
    print("=" * 58)
    print("  MBTI 八维测评 · 单文件版（每轴 %d 轮，共约 %d 题）" % (rounds, rounds * 3 * 2))
    print("  答题：1=比较符合A 2=非常A 0=不确定 3=比较B 4=非常B")
    print("=" * 58)
    p = run_axis(rounds, None, axis="perceiving")
    j = run_axis(rounds, None, axis="judging")
    scores = {**p, **j}
    scores, info = run_probe_flow(scores)
    t, stack, dom, flags = determine_type(scores)
    print_report(scores, t, stack, dom, flags, info)
def run_probe_flow_auto(scores):
    """demo 用：附加题自动选第一项"""
    kind = check_probe_conflict(scores)
    if not kind:
        return scores, None
    return apply_probe(scores, kind, [1] * len(PROBE_BANK[kind])), \
        "（demo）自动作答 %s 附加题后复判" % kind
if __name__ == "__main__":
    main()