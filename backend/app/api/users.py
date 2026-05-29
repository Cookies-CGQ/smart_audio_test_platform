from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_admin
from ..models import User
from ..schemas import UserOut, UserUpdateIn

router = APIRouter(prefix="/api/users", tags=["users"])


def _active_admin_count(db: Session) -> int:
    return db.query(func.count(User.id)).filter(User.role == "admin", User.is_active.is_(True)).scalar() or 0


@router.get("", response_model=list[UserOut])
def list_users(_: User = Depends(require_admin), db: Session = Depends(get_db)):
    return db.query(User).order_by(User.id.asc()).all()


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserUpdateIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    if data.role is not None and data.role not in {"admin", "user"}:
        raise HTTPException(status_code=400, detail="角色只能是 admin 或 user")

    if user.id == admin.id:
        if data.is_active is False:
            raise HTTPException(status_code=400, detail="不能禁用当前登录的管理员")
        if data.role is not None and data.role != user.role:
            raise HTTPException(status_code=400, detail="不能修改当前登录管理员自己的角色")

    next_role = data.role if data.role is not None else user.role
    next_active = data.is_active if data.is_active is not None else user.is_active
    if user.role == "admin" and user.is_active and (next_role != "admin" or not next_active):
        if _active_admin_count(db) <= 1:
            raise HTTPException(status_code=400, detail="系统必须至少保留一个启用状态的管理员")

    if data.role is not None:
        user.role = data.role
    if data.display_name is not None:
        user.display_name = data.display_name
    if data.is_active is not None:
        user.is_active = data.is_active
    db.commit()
    db.refresh(user)
    return user


@router.delete("/{user_id}")
def delete_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="不能删除当前登录的管理员")
    if user.role == "admin" and user.is_active and _active_admin_count(db) <= 1:
        raise HTTPException(status_code=400, detail="不能删除最后一个启用状态的管理员")
    db.delete(user)
    db.commit()
    return {"ok": True}
