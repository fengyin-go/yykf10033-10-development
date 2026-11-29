"""代审授权场景验收：授权只覆盖案件 A 的风控复核节点，签出先登记后确认。

直接跑服务层，覆盖题目里的并发顺序：
  1. 主管把案件 A 风控复核节点授权给代理人；
  2. 代理人签出（尚未确认），随后主管撤销授权；
  3. 案件 A 终审、案件 B 风控复核都在代理人待办里，但都不可操作；
  4. 案件 A 发起补评后，旧版本在途意见不得签入新版，新待办回到原审批主管。
"""
from __future__ import annotations

import importlib
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import app.seed as seed_mod
import app.store as store_mod


def _reload_store():
    importlib.reload(seed_mod)
    importlib.reload(store_mod)
    from app.store import store
    return store


def _run_tests():
    results = {"pass": 0, "fail": 0, "errors": []}

    def check(condition, msg):
        if condition:
            results["pass"] += 1
        else:
            results["fail"] += 1
            results["errors"].append(msg)
            print(f"  FAIL: {msg}")

    from app.services import delegation as svc

    supervisor, agent = "审批主管C", "代理人甲"

    # ---------- 1. 只授权案件 A 的风控复核节点 ----------
    print("=== 1. 授权只覆盖案件 A / 风控复核节点 ===")
    store = _reload_store()
    auth, msg = svc.create_delegation(
        supervisor, agent,
        [{"案件": "案件A", "审批节点": "风控复核节点"}],
        remark="主管外出期间代审",
    )
    check(auth is not None, f"授权应登记成功 (msg={msg})")
    check(auth["status"] == "生效", "授权初始状态应为生效")
    check(len(auth["授权范围"]) == 1, "授权范围应只有一条")
    dup, dup_msg = svc.create_delegation(
        supervisor, agent, [{"案件": "案件A", "审批节点": "风控复核节点"}])
    check(dup is None and "已有" in dup_msg, f"同范围重复授权应被拒 (got {dup_msg})")

    # ---------- 2. 授权范围外的提交直接拒绝 ----------
    print("=== 2. 授权范围外的案件/节点越权提交不得签出 ===")
    for approval_id, label in ((10, "案件A终审"), (11, "案件B风控")):
        receipt, why = svc.submit_checkout(
            approval_id, agent, "越权意见", result="通过",
            risk_id=None, version=None)
        check(receipt is None, f"{label} 越权提交应被拒 (got {receipt})")
        check("授权" in why or "越权" in why, f"{label} 应说明授权原因 (got {why})")
    check(len(svc.list_checkouts()) == 0, "越权提交不应留下签出记录")

    # ---------- 3. 范围内签出为在途，回执可读且尚未生效 ----------
    print("=== 3. 授权范围内签出，回执显示在途未确认 ===")
    receipt, msg = svc.submit_checkout(
        9, agent, "案件A风控复核通过", result="初审通过",
        risk_id=10, version=1)
    check(receipt is not None, f"范围内签出应成功 (msg={msg})")
    checkout_id = receipt["id"]
    check(receipt["签出状态"] == "在途", "签出初始状态应为在途")
    check(receipt["是否有效"] is False and receipt["待确认"] is True,
          "未确认的签出不应标记有效")
    check(receipt["签认人"] == agent and receipt["授权来源"] == auth["id"],
          "回执应记录签认人和授权来源")
    check(receipt["风评版本"] == 1 and receipt["风评ID"] == 10,
          "回执应绑定复核所用的风评版本")

    # 同版本重复提交不产生第二条
    again, again_msg = svc.submit_checkout(
        9, agent, "案件A风控复核通过", risk_id=10, version=1)
    check(again is not None and again["id"] == checkout_id,
          "同版本重复提交应返回原回执")
    check(len(svc.list_checkouts(approval_id=9)) == 1, "不应产生重复签出")

    # ---------- 4. 撤销授权：在途签出失效，待办收回 ----------
    print("=== 4. 撤销授权后，在途签出失效且不能确认 ===")
    revoked, revoke_msg = svc.revoke_delegation(auth["id"], "主管提前回岗", actor=supervisor)
    check(revoked is not None and revoked["status"] == "已撤销",
          f"授权应撤销成功 (got {revoke_msg})")
    check("1 条在途签出" in revoke_msg, f"撤销应指出失效的在途签出 (got {revoke_msg})")
    dead, why = svc.confirm_checkout(checkout_id, actor=supervisor)
    check(dead is not None and dead["签出状态"] == "已失效",
          f"撤销后确认应失败并标记失效 (got {dead})")
    check(dead["是否有效"] is False, "撤销后签出不得标记有效")

    # 撤销后不得领取新事项：重提同节点（即使换风评版本）仍被拒
    retry, retry_msg = svc.submit_checkout(
        9, agent, "撤销后再提交", risk_id=10, version=1)
    check(retry is None, f"撤销后不得再签出 (got {retry})")
    check("撤销" in retry_msg, f"拒绝原因应说明授权已撤销 (got {retry_msg})")

    # ---------- 5. 另一条签出在补评后被判旧版本 ----------
    print("=== 5. 授权乙的有效签出遇到 A 补评：旧意见不得签入新版 ===")
    re_auth, _ = svc.create_delegation(
        supervisor, "代理人乙", [{"案件": "案件A", "审批节点": "风控复核节点"}])
    pending, _ = svc.submit_checkout(9, "代理人乙", "乙的v1意见", risk_id=10, version=1)
    check(pending is not None and pending["签出状态"] == "在途", "乙的签出应在途")
    new_risk, reassess_msg = svc.reassess_risk(10, evaluator="风控专员A", remark="补充抵押物")
    check(new_risk is not None and new_risk["版本"] == 2, f"补评应生成 v2 (got {new_risk})")
    check("1 条旧版本" in reassess_msg, f"补评应作废旧版本在途签出 (got {reassess_msg})")
    old_confirm, old_why = svc.confirm_checkout(pending["id"], actor=supervisor)
    check(old_confirm is not None and old_confirm["签出状态"] == "已失效",
          f"补评后旧签出不能确认 (got {old_confirm})")
    check("不得签入新版" in old_confirm["失效原因"] or "补评" in old_confirm["失效原因"],
          f"失效原因应说明版本不符 (got {old_confirm['失效原因']})")

    # 用旧版本强行签出也应被拒
    late, late_msg = svc.submit_checkout(9, "代理人乙", "旧版本", risk_id=10, version=1)
    check(late is None, f"旧版本提交应被拒 (got {late})")

    # ---------- 6. 重新上报：新待办交给仍有资格的人 ----------
    print("=== 6. 补评复核后新待办按授权状态交给仍有资格的人 ===")
    # 案件 A 风控复核：两条授权都已撤销，应回到原授权主管；A 终审与 B 仍归审批主管C
    svc.revoke_delegation(re_auth["id"], "乙的授权一并收回", actor=supervisor)
    from app.services.data_flow import flow_02_risk_to_approval
    new_todo = flow_02_risk_to_approval(new_risk["id"])
    check(new_todo is not None, "补评复核应生成新待办")
    check(new_todo["审批人员"] == supervisor,
          f"撤销后新待办应回到原审批主管 (got {new_todo['审批人员']})")
    check(new_todo["风评版本"] == 2 and new_todo["风评ID"] == new_risk["id"],
          "新待办应绑定 v2 风评")
    replaced = store.find("approval", 9)
    check(replaced["待办状态"] == "已替代", "案件A旧风控待办应标记已替代")

    # 另一分支：授权仍生效时，补评后的新待办给仍持有资格的代理人
    store2 = _reload_store()
    auth2, _ = svc.create_delegation(
        supervisor, "代理人丙", [{"案件": "案件A", "审批节点": "风控复核节点"}])
    v2, _ = svc.reassess_risk(10)
    svc.reassess_risk(10)  # 再补一版 v3，确认取最新版本
    latest_risk = svc.latest_risk("案件A")
    todo2 = flow_02_risk_to_approval(latest_risk["id"])
    check(todo2["审批人员"] == "代理人丙",
          f"授权仍生效时新待办应给代理人 (got {todo2['审批人员']})")
    check(todo2["风评版本"] == latest_risk["版本"], "新待办版本应与最新风评一致")

    # ---------- 7. 已生效代审意见保留签认人和授权来源 ----------
    print("=== 7. 已生效签认经过在撤销后保持完整 ===")
    store3 = _reload_store()
    auth3, _ = svc.create_delegation(
        supervisor, "代理人丁", [{"案件": "案件A", "审批节点": "风控复核节点"}])
    ok_receipt, _ = svc.submit_checkout(9, "代理人丁", "丁确认通过", result="初审通过", risk_id=10, version=1)
    confirmed, confirm_msg = svc.confirm_checkout(ok_receipt["id"], actor=supervisor)
    check(confirmed is not None and confirmed["签出状态"] == "已确认",
          f"有效签出应可确认 (got {confirm_msg})")
    check(confirmed["是否有效"] is True, "确认后签出应有效")
    approval = store3.find("approval", 9)
    check(approval.get("签认人") == "代理人丁", "生效审批单应保留签认人")
    check(approval.get("授权来源") == auth3["id"], "生效审批单应保留授权来源")
    svc.revoke_delegation(auth3["id"], "后续撤销", actor=supervisor)
    after = store3.find("approval", 9)
    check(after.get("签认人") == "代理人丁", "撤销不应清掉已生效的签认人")
    check(after.get("授权来源") == auth3["id"], "撤销不应清掉已生效的授权来源")
    check(after.get("审批意见") == "丁确认通过", "撤销不应改写已生效审批意见")
    still = store3.find("approval_checkout", ok_receipt["id"])
    check(still["签出状态"] == "已确认", "已确认签出不应被撤销改成失效")

    # ---------- 8. 审批接收端待办过滤 ----------
    print("=== 8. 审批接收端按原单范围过滤不可操作的案件节点 ===")
    store4 = _reload_store()
    svc.create_delegation(supervisor, agent, [{"案件": "案件A", "审批节点": "风控复核节点"}])
    todos = svc.todo_for(agent)
    by_id = {item["id"]: item for item in todos}
    check(by_id[9]["可操作"] is True, "案件A风控复核应可操作")
    check(by_id[10]["可操作"] is False, "案件A终审应不可操作")
    check(11 not in by_id, "无关案件B不应进入收件箱")
    check("授权" in by_id[10]["不可操作原因"], "不可操作应给出原因")
    check(all(item["id"] != 4 for item in todos), "已完成的审批不应出现在待办")
    check(by_id[9]["代审授权"]["id"] is not None, "可操作待办应带授权来源")
    check(by_id[10]["代审授权"] is None, "非授权节点不应挂授权")

    # ---------- 汇总 ----------
    print(f"\n{'='*50}")
    print(f"代审授权测试结果: {results['pass']} 通过, {results['fail']} 失败")
    for e in results["errors"]:
        print(f"  - {e}")
    return results


def test_delegation_scenarios():
    """pytest 入口：与脚本入口共用同一组断言。"""
    assert _run_tests()["fail"] == 0


if __name__ == "__main__":
    results = _run_tests()
    sys.exit(1 if results["fail"] else 0)
