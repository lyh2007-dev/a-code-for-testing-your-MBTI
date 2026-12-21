# -*- coding: utf-8 -*-
"""
八维 -> 四字母类型  判定引擎  v3  (堆叠判定 + 附加题回收闭环)
================================================================

v3 相对 v2 的两处修正:
  [1] 堆叠表校准: 感知功能主导时, 辅助必为【内倾判断 Ti/Fi】(不是 Te/Fe)。
      Se主导: Ti高->ESTP(Se-Ti) / Fi高->ESFP(Se-Fi)
      Ne主导: Ti高->ENTP(Ne-Ti) / Fi高->ENFP(Ne-Fi)
      Si主导: Te高->ISTJ(Si-Te) / Fe高->ISFJ(Si-Fe)
      Ni主导: Te高->INTJ(Ni-Te) / Fe高->INFJ(Ni-Fe)
      判断功能主导时, 辅助必为【感知功能】:
      Te/Ti主导 -> 辅助 Se/Ne (S->xSTP/xSTJ, N->xNTJ/xNTP)  见 AUX 规则
  [2] 附加题答案接回判定: probe 不再只是"抛出", 提供 resolve_probe()
      把附加题作答折算成功能加分, 回灌后重新判定, 形成闭环。

判定主流程:
  全局最高分功能 = 主导(dom) -> 主导态度定首字母 -> 查堆叠表推完整类型
  同主导两型 -> 由"辅助功能谁更强"二选一
"""

# ------------------------------------------------------------------
# 1. 标准功能堆叠表 (已校准)
#    每个主导功能对应 2 个候选型, 差异在【辅助功能】。
#    感知主导 -> 辅助是判断; 判断主导 -> 辅助是感知。
# ------------------------------------------------------------------
STACK16 = {
    # 感知主导: 辅助为【内倾判断】Ti/Fi (感知外倾->判断内倾 交替)
    "Se": [("ESTP", "Ti", "Fe", "Ni"),   # Ti高 -> ESTP (Se-Ti-Ne-Si... 标准Se-Ti)
           ("ESFP", "Fi", "Te", "Ni")],  # Fi高 -> ESFP (Se-Fi)
    "Ne": [("ENTP", "Ti", "Fe", "Si"),   # Ti高 -> ENTP
           ("ENFP", "Fi", "Te", "Si")],  # Fi高 -> ENFP
    "Si": [("ISTJ", "Te", "Fi", "Ne"),   # Te高 -> ISTJ (Si-Te)
           ("ISFJ", "Fe", "Ti", "Ne")],  # Fe高 -> ISFJ (Si-Fe)
    "Ni": [("INTJ", "Te", "Fi", "Se"),   # Te高 -> INTJ (Ni-Te)
           ("INFJ", "Fe", "Ti", "Se")],  # Fe高 -> INFJ (Ni-Fe)
    # 判断主导: 辅助为【感知功能】
    "Te": [("ESTJ", "Si", "Ne", "Fi"),   # 感知辅助 Si -> ESTJ
           ("ENTJ", "Ni", "Se", "Fi")],  # 感知辅助 Ni -> ENTJ
    "Ti": [("ISTP", "Se", "Fe", "Ni"),   # 感知辅助 Se -> ISTP
           ("INTP", "Ne", "Si", "Fe")],  # 感知辅助 Ne -> INTP
    "Fe": [("ESFJ", "Si", "Ne", "Ti"),   # 感知辅助 Si -> ESFJ
           ("ENFJ", "Ni", "Se", "Ti")],  # 感知辅助 Ni -> ENFJ
    "Fi": [("ISFP", "Se", "Ni", "Te"),   # 感知辅助 Se -> ISFP
           ("INFP", "Ne", "Si", "Te")],  # 感知辅助 Ne -> INFP
}

PERCEIVING = {"Se", "Si", "Ne", "Ni"}
JUDGING = {"Te", "Ti", "Fe", "Fi"}
EXTRAVERTED = {"Se", "Ne", "Te", "Fe"}
INTROVERTED = {"Si", "Ni", "Ti", "Fi"}

AXIS_MAX = {fn: 16 for fn in ("Se", "Si", "Ne", "Ni", "Te", "Ti", "Fe", "Fi")}

IMPOSSIBLE_PAIRS = [{"Se", "Ne"}, {"Si", "Ni"}]

# 互斥对附加题 (定向区分)
IMPOSSIBLE_PROBE = {
    frozenset({"Se", "Ne"}): [
        ("面对一个陌生地方，你更想：",
         [("亲手摸一摸、走一走、感受当下的细节", "Se"),
          ("脑中自动冒出'这里还能变成什么样'的点子", "Ne")]),
        ("拿到一个新物件，第一反应更接近：",
         [("先把它用起来、摆弄起来看手感", "Se"),
          ("先联想它能衍生出哪些别的用法", "Ne")]),
    ],
    frozenset({"Si", "Ni"}): [
        ("遇到新情况时，你更常：",
         [("回想过去类似经历、参照旧经验", "Si"),
          ("跳过细节直接得到'会怎样'的预判", "Ni")]),
        ("你对'熟悉感'的态度更接近：",
         [("熟悉的环境流程让我踏实", "Si"),
          ("更在意事情收敛成什么图景而非是否熟悉", "Ni")]),
    ],
}

ATTITUDE_PROBE = {
    ("Se", "Si"): ("你更信任：", [("此刻眼前正在发生的", "Se"), ("过去反复验证的经验", "Si")]),
    ("Ne", "Ni"): ("面对未知，你更常：", [("发散出许多种可能", "Ne"), ("收敛成一个直觉判断", "Ni")]),
    ("Te", "Ti"): ("判断对错更依赖：", [("外部可衡量的标准/效率", "Te"), ("内在逻辑是否自洽", "Ti")]),
    ("Fe", "Fi"): ("做决定更看重：", [("周围人的感受与氛围", "Fe"), ("自己内心的价值准则", "Fi")]),
}

# 附加题每命中一次给目标功能的加分 (回灌用)
PROBE_HIT_BONUS = 3


# ------------------------------------------------------------------
# 2. 工具
# ------------------------------------------------------------------
def norm(fn, raw):
    return abs(raw.get(fn, 0)) / AXIS_MAX.get(fn, 16)


def attitude(fn):
    return "E" if fn in EXTRAVERTED else "I"


def category(fn):
    return "P" if fn in PERCEIVING else "J"


# ------------------------------------------------------------------
# 3. 主判定
# ------------------------------------------------------------------
def judge_by_stack(raw):
    strength = {fn: norm(fn, raw) for fn in raw}
    order = sorted(strength.items(), key=lambda x: x[1], reverse=True)
    dom, dom_s = order[0]
    second, second_s = order[1]
    gap = dom_s - second_s

    result = {
        "strength": {k: round(v, 3) for k, v in strength.items()},
        "raw": dict(raw),
        "dominant": dom, "dom_strength": round(dom_s, 3),
        "second": second, "second_strength": round(second_s, 3),
        "need_probe": False, "probe": None, "warning": None,
        "type": None, "stack": None,
    }

    # 主导不明确
    if gap < 0.06:
        result["warning"] = f"主导不明确({dom}={dom_s:.2f}≈{second}={second_s:.2f})，建议补题"
        result["need_probe"] = True

    # 互斥感知组合同为最高 -> 强制附加题
    top2 = {dom, second}
    for pair in IMPOSSIBLE_PAIRS:
        if top2 == pair and gap < 0.25:
            hit = frozenset(pair)
            result["need_probe"] = True
            result["probe"] = {"kind": "IMPOSSIBLE", "pair": sorted(hit),
                               "questions": IMPOSSIBLE_PROBE[hit]}
            result["warning"] = f"{'/'.join(sorted(hit))}同为最高且接近，同态度感知互斥，需附加题"
            result["type"] = None
            result["stack"] = None
            return result

    # 主导与次高态度相反且接近 -> 态度附加题
    if attitude(dom) != attitude(second) and gap < 0.12:
        key = tuple(sorted([dom, second], key=lambda f: strength[f], reverse=True))
        if key in ATTITUDE_PROBE:
            q, opts = ATTITUDE_PROBE[key]
            result["need_probe"] = True
            result["probe"] = {"kind": "ATTITUDE", "question": q, "options": opts}

    # 查堆叠表: 同主导两型, 由"辅助功能谁更强"选
    cands = STACK16[dom]
    if len(cands) == 1:
        t, a, tr, i = cands[0]
        result["type"] = t
        result["stack"] = {"dom": dom, "aux": a, "ter": tr, "inf": i}
    else:
        aux_scores = {c[1]: strength.get(c[1], 0) for c in cands}
        chosen = max(aux_scores, key=aux_scores.get)
        for t, a, tr, i in cands:
            if a == chosen:
                result["type"] = t
                result["stack"] = {"dom": dom, "aux": a, "ter": tr, "inf": i}
                break
    return result


# ------------------------------------------------------------------
# 4. 附加题回收: 把答案折算成分数回灌, 重新判定 (闭环)
# ------------------------------------------------------------------
def resolve_probe(raw, probe, answers):
    """
    raw:     原始八维分
    probe:   judge_by_stack 返回的 result['probe']
    answers: 用户对附加题的作答列表
             - IMPOSSIBLE 型: [{'q':..., 'pick':'Se'}, {...}]  pick 为所选功能
             - ATTITUDE 型:   [{'pick':'Se'}]
    返回: 加分后的新 raw (调用方可再喂给 judge_by_stack 复判)
    """
    new_raw = dict(raw)
    if not probe or not answers:
        return new_raw

    def _bump(f):
        """附加题命中=增强该功能在自身方向上的强度。
        外倾功能原始分为负(E负)，命中往更负走；内倾功能为正，往更正走。
        这样 norm=abs()/MAX 算出的强度才会随命中而上升。"""
        if f not in new_raw:
            return
        if attitude(f) == "E":       # 外倾: Se/Ne/Te/Fe  -> 朝负方向增强
            new_raw[f] -= PROBE_HIT_BONUS
        else:                        # 内倾: Si/Ni/Ti/Fi  -> 朝正方向增强
            new_raw[f] += PROBE_HIT_BONUS

    if probe["kind"] in ("IMPOSSIBLE", "SE_NE"):
        for ans in answers:
            _bump(ans.get("pick"))
    elif probe["kind"] == "ATTITUDE":
        _bump(answers[0].get("pick"))
    return new_raw


def judge_with_probe(raw, max_rounds=2):
    """
    带附加题闭环的完整判定:
    若需附加题, 此处仅返回题目(由调用方收集答案);
    拿到答案后用 resolve_probe 回灌并复判, 最多 max_rounds 轮。
    返回 (result, state)  state 供交互层保存/续跑。
    """
    result = judge_by_stack(raw)
    return result, {"raw": dict(raw), "round": 0, "pending_probe": result.get("probe")}


# ------------------------------------------------------------------
# 5. 演示
# ------------------------------------------------------------------
def demo():
    cases = {
        # 统一符号约定: 外倾(Se/Ne/Te/Fe)为负, 内倾(Si/Ni/Ti/Fi)为正; 绝对值=强度
        "Se>Fi (期望ESFP)":   {"Se": -8, "Si": 1, "Ne": -2, "Ni": 0, "Te": -1, "Ti": 0, "Fe": -2, "Fi": 5},
        "Fi>Se (期望ISFP)":   {"Se": -4, "Si": 1, "Ne": -1, "Ni": 0, "Te": 0, "Ti": 0, "Fe": -1, "Fi": 7},
        "Ti>Se (期望ISTP)":   {"Se": -3, "Si": 1, "Ne": -1, "Ni": 0, "Te": 0, "Ti": 7, "Fe": -1, "Fi": 1},
        "Ni+Fe (期望INFJ)":   {"Se": 0, "Si": 1, "Ne": -2, "Ni": 7, "Te": -1, "Ti": 0, "Fe": -6, "Fi": 2},
        "Te+Si (期望ESTJ)":   {"Se": -1, "Si": 6, "Ne": -1, "Ni": 0, "Te": -8, "Ti": 1, "Fe": 0, "Fi": 2},
        "Ti+Ne (期望INTP)":   {"Se": 0, "Si": 1, "Ne": -6, "Ni": 1, "Te": 0, "Ti": 7, "Fe": 0, "Fi": 1},
        "Se=Ne并列(附加题)":   {"Se": -6, "Si": 0, "Ne": -6, "Ni": 0, "Te": -1, "Ti": 0, "Fe": -1, "Fi": 1},
        "Si=Ni并列(附加题)":   {"Se": 0, "Si": 6, "Ne": 0, "Ni": 6, "Te": -1, "Ti": 0, "Fe": -1, "Fi": 1},
    }
    for name, raw in cases.items():
        r = judge_by_stack(raw)
        print(f"\n=== {name} ===")
        print(f"  主导:{r['dominant']}({r['dom_strength']}) 次高:{r['second']}({r['second_strength']})")
        print(f"  类型:{r['type']}  堆叠:{r['stack']}")
        if r["warning"]:
            print(f"  ⚠ {r['warning']}")
        # 演示附加题回收: 若触发, 模拟用户全选第一个选项
        if r["need_probe"] and r["probe"]:
            p = r["probe"]
            if p["kind"] in ("IMPOSSIBLE", "SE_NE"):
                answers = [{"pick": opts[0][1]} for _q, opts in p["questions"]]
                print(f"  📌 {p['kind']}附加题, 模拟作答 {answers}")
            else:
                answers = [{"pick": p["options"][0][1]}]
                print(f"  📌 态度附加题, 模拟作答 {answers}")
            new_raw = resolve_probe(raw, p, answers)
            r2 = judge_by_stack(new_raw)
            print(f"  -> 回收后复判: 类型:{r2['type']} 堆叠:{r2['stack']} "
                  f"(主导{r2['dominant']})")


if __name__ == "__main__":
    demo()
