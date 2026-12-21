# -*- coding: utf-8 -*-
"""
端到端模拟：八维原始分 -> 归一化 -> 堆叠判定 -> 附加题闭环 -> 出类型
展示每一步的输入与输出。接口对齐 type_engine.py 真实实现。
"""
from type_engine import judge_by_stack, resolve_probe, norm, PROBE_HIT_BONUS

ORDER = ["Se", "Si", "Ne", "Ni", "Te", "Ti", "Fe", "Fi"]
AXIS_MAX = {"Se":16,"Si":16,"Ne":16,"Ni":16,"Te":16,"Ti":16,"Fe":16,"Fi":16}


def show_scores(raw, title):
    print(f"\n{title}")
    for k in ORDER:
        v = raw.get(k, 0)
        print(f"    {k}: {v:>4}   (归一化 {norm(k, raw):.3f})")


def show_result(res, tag=""):
    if res.get("type"):
        s = res["stack"]
        print(f"    {tag}类型: {res['type']}   堆叠: {s['dom']}-{s['aux']}-{s['ter']}-{s['inf']}")
        print(f"    {tag}主导:{res['dominant']}({res['dom_strength']})  次高:{res['second']}({res['second_strength']})")
    else:
        print(f"    {tag}⚠ 未直接定类型: {res.get('warning')}")
    if res.get("need_probe") and res.get("probe"):
        p = res["probe"]
        print(f"    {tag}📌 需附加题 kind={p.get('kind')}")


def main():
    print("=" * 60)
    print("案例A：普通用户（无并列）—— Se 主导 + Ti 辅助")
    print("=" * 60)
    rawA = {"Se": -9, "Si": 3, "Ne": -2, "Ni": 1,   # 感知轴：S外倾主导
            "Te": -2, "Ti": 8, "Fe": -1, "Fi": 3}   # 判断轴：T内倾主导
    show_scores(rawA, "【第1步】八维原始分（感知轴+判断轴累加）")
    print("\n【第2步】堆叠判定")
    resA = judge_by_stack(rawA)
    show_result(resA, "")

    print("\n" + "=" * 60)
    print("案例B：Se 与 Ne 同分并列的边界用户 —— 触发附加题闭环")
    print("=" * 60)
    rawB = {"Se": -6, "Si": 2, "Ne": -6, "Ni": 1,
            "Te": -1, "Ti": 6, "Fe": 0, "Fi": 3}
    show_scores(rawB, "【第1步】原始分（Se 与 Ne 外倾强度相同，均 0.375）")
    print("\n【第2步】判定")
    resB = judge_by_stack(rawB)
    show_result(resB, "")

    probe = resB.get("probe")
    if probe and probe.get("kind") == "IMPOSSIBLE":
        print("\n【第3步】抛出 Se/Ne 定向附加题：")
        qs = probe.get("questions", [])
        for i, q in enumerate(qs, 1):
            if isinstance(q, dict):
                print(f"    Q{i} [{q.get('axis')}] {q.get('q')}")
                print(f"        {q.get('options')}")
            else:
                print(f"    Q{i} {q}")

        # 模拟用户两题都选 Se
        answers = [{"pick": "Se"}, {"pick": "Se"}]
        print(f"\n【第4步】👤 模拟作答: {answers}")

        new_raw = resolve_probe(rawB, probe, answers)
        print(f"\n【第5步】回收加分(命中+{PROBE_HIT_BONUS})，回灌后：")
        for k in ["Se", "Ne"]:
            print(f"    {k}: {rawB[k]} -> {new_raw.get(k)}   (归一化 {norm(k,new_raw):.3f})")

        print("\n【第6步】复判")
        resC = judge_by_stack(new_raw)
        show_result(resC, "复判→ ")

    print("\n" + "=" * 60)
    print("案例C：Te+Si（你的标杆用例，验证 ESTJ 不再误判 ISTJ）")
    print("=" * 60)
    rawD = {"Se": -3, "Si": 6, "Ne": 1, "Ni": -1,
            "Te": 8, "Ti": -1, "Fe": -2, "Fi": 2}
    show_scores(rawD, "【原始分】")
    print("\n【判定】")
    show_result(judge_by_stack(rawD), "")


if __name__ == "__main__":
    main()
