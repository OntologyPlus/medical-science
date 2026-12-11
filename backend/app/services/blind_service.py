"""盲态数据隔离：未授权用户不得看到试验分组标签与组间推断。"""
from __future__ import annotations

from typing import Optional

from app.models.monitoring import BlindStatus, Study
from app.models.user import User


def study_is_blinded(study: Optional[Study]) -> bool:
    return bool(study and study.blind_status == BlindStatus.blinded)


def blind_status_confirmed(study: Optional[Study]) -> bool:
    return bool(study and study.blind_status in (BlindStatus.blinded, BlindStatus.unblinded))


def can_view_arm_labels(user: Optional[User], study: Optional[Study]) -> bool:
    if not study:
        return False
    if not blind_status_confirmed(study):
        return False
    if not study_is_blinded(study):
        return True
    from app.services.security_scope import current_scope
    scope = current_scope.get()
    return bool(user and scope and scope.user_id == user.id and study.id in scope.unblinded_studies)


def can_view_group_analyses(user: Optional[User], study: Optional[Study]) -> bool:
    """仅允许合并呈现的角色看不到分组结果、匿名组别及组间 p 值。"""
    return can_view_arm_labels(user, study)


def mask_arm_value(arm: Optional[str], index: int) -> str:
    return f"组别{index + 1}"


def arm_label_map(raw_labels: list[str]) -> dict[str, str]:
    mapping = {}
    for i, arm in enumerate(sorted(raw_labels, key=lambda x: x or "")):
        mapping[arm] = mask_arm_value(arm, i)
    return mapping


def mask_group_compare(result: dict, user: Optional[User], study: Optional[Study]) -> dict:
    result = dict(result or {})
    if can_view_group_analyses(user, study):
        result["blinded"] = False
        result["unblind_authorized"] = study_is_blinded(study)
        result["visibility"] = "group_authorized"
        return result

    # 盲态或盲态未确认：不返回分组结果与 p 值
    result["groups"] = {}
    result["p_values"] = {}
    result["blinded"] = True
    result["unblind_authorized"] = False
    result["visibility"] = "pooled_only"
    result["visibility_note"] = (
        "盲态状态待确认，暂不返回分组结果"
        if study and not blind_status_confirmed(study)
        else "当前角色仅可查看合并描述性统计，不返回分组结果与组间 p 值"
    )
    return result


def mask_group_compare_list(rows: list, user: Optional[User], study: Optional[Study]) -> dict:
    """monitoring_service 返回的按访视列表结构。"""
    if can_view_group_analyses(user, study):
        return {
            "visits": rows,
            "blinded": False,
            "unblind_authorized": study_is_blinded(study),
            "visibility": "group_authorized",
        }
    return {
        "visits": [],
        "blinded": True,
        "unblind_authorized": False,
        "visibility": "pooled_only",
        "visibility_note": (
            "盲态状态待确认，暂不返回分组结果"
            if study and not blind_status_confirmed(study)
            else "当前角色仅可查看合并描述性统计，不返回分组结果与组间 p 值"
        ),
        "p_values_removed": True,
    }


def apply_safety_visibility(result: dict, user: Optional[User], study: Optional[Study]) -> dict:
    result = dict(result or {})
    if can_view_group_analyses(user, study):
        result["group_visibility"] = "authorized"
        result["blinded"] = False
        return result
    result["by_arm_group"] = []
    result["group_visibility"] = "pooled_only"
    result["blinded"] = True
    result["visibility_note"] = (
        "盲态状态待确认，暂不返回分组汇总"
        if study and not blind_status_confirmed(study)
        else "当前角色仅可查看合并安全性汇总"
    )
    return result


def mask_arm_on_records(records: list[dict], user: Optional[User], study: Optional[Study], field: str = "arm_group") -> list[dict]:
    if can_view_arm_labels(user, study):
        return records
    if not can_view_group_analyses(user, study):
        out = []
        for r in records:
            item = dict(r)
            item[field] = None
            item[f"{field}_masked"] = True
            out.append(item)
        return out
    labels = [r.get(field) or "Unknown" for r in records]
    mapping = arm_label_map(list(set(labels)))
    out = []
    for r in records:
        item = dict(r)
        raw = item.get(field) or "Unknown"
        item[field] = mapping.get(raw, "组别")
        out.append(item)
    return out
