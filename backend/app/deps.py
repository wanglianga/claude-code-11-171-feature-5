"""FastAPI 公共依赖：认证与对象加载。"""
from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from .database import get_db
from . import models as m


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> m.User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="未登录")
    token = authorization.removeprefix("Bearer ").strip()
    row = db.get(m.AuthToken, token)
    if row is None:
        raise HTTPException(status_code=401, detail="登录态无效或已过期")
    user = db.get(m.User, row.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="用户不存在")
    return user


def get_staff_user(
    user: m.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> m.User:
    """值班人员边界：平台管理员、任一社区主或在岗审核员（沿用父应用角色体系）。

    与父应用 services.require_moderator 一致：社区主身份直接由
    Community.owner_id 认定，不要求另有成员记录。
    精选知识的内部诊断材料只对值班人员开放；普通成员与匿名访客一律拒绝。
    """
    if user.is_platform_admin:
        return user
    owns_community = db.scalar(
        select(m.Community.id).where(m.Community.owner_id == user.id).limit(1)
    )
    moderator_post = db.scalar(
        select(m.Membership.id).where(
            m.Membership.user_id == user.id,
            m.Membership.status == m.MEMBERSHIP_APPROVED,
            m.Membership.role == m.ROLE_MODERATOR,
        ).limit(1)
    )
    if owns_community is None and moderator_post is None:
        raise HTTPException(status_code=403, detail="内部诊断材料仅限值班审核人员")
    return user


def load_community(community_id: int, db: Session) -> m.Community:
    community = db.get(m.Community, community_id)
    if community is None:
        raise HTTPException(status_code=404, detail="社区不存在")
    return community


def load_post(post_id: int, db: Session) -> m.Post:
    post = db.get(m.Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="共享稿不存在")
    return post


def load_share(share_id: int, db: Session) -> m.Share:
    share = db.get(m.Share, share_id)
    if share is None:
        raise HTTPException(status_code=404, detail="分享不存在")
    return share
