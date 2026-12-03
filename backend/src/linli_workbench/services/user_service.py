from __future__ import annotations

from sqlalchemy import or_, select

from linli_workbench.core.exceptions import AppError
from linli_workbench.core.request_context import get_current_user_id
from linli_workbench.persistence.db import models as m
from linli_workbench.persistence.db.engine import get_async_session_factory
from linli_workbench.schemas.user import UserSummary


class UserService:
    async def list_users(
        self,
        *,
        q: str | None = None,
        dept_id: int | None = None,
        limit: int = 50,
    ) -> list[UserSummary]:
        current_id = get_current_user_id()
        if current_id is None:
            raise AppError("缺少用户身份，请传 X-Linli-User-Id（数值）", status_code=401)

        factory = get_async_session_factory()
        async with factory() as session:
            me = await session.get(m.SysUserRow, current_id)
            if me is None or not me.tenant_id:
                return []

            stmt = (
                select(m.SysUserRow)
                .where(
                    m.SysUserRow.tenant_id == me.tenant_id,
                    m.SysUserRow.user_id != current_id,
                    m.SysUserRow.del_flag != "1",
                    or_(m.SysUserRow.status.is_(None), m.SysUserRow.status == "0"),
                )
                .limit(min(max(limit, 1), 100))
            )
            if dept_id is not None:
                stmt = stmt.where(m.SysUserRow.dept_id == dept_id)
            if q and q.strip():
                pattern = f"%{q.strip()}%"
                stmt = stmt.where(
                    or_(
                        m.SysUserRow.nick_name.like(pattern),
                        m.SysUserRow.user_name.like(pattern),
                    )
                )
            result = await session.execute(stmt.order_by(m.SysUserRow.user_id))
            rows = result.scalars().all()

        return [
            UserSummary(
                userId=int(row.user_id),
                nickName=(row.nick_name or row.user_name or f"用户{row.user_id}"),
                email=row.email,
                deptId=row.dept_id,
            )
            for row in rows
            if row.user_id is not None
        ]

    async def validate_participant_user_ids(self, user_ids: list[int]) -> list[int]:
        current_id = get_current_user_id()
        if current_id is None:
            raise AppError("缺少用户身份，请传 X-Linli-User-Id（数值）", status_code=401)

        deduped: list[int] = []
        seen: set[int] = set()
        for raw in user_ids:
            uid = int(raw)
            if uid in seen:
                continue
            if uid == current_id:
                raise AppError("不能邀请自己为协作者", status_code=422)
            seen.add(uid)
            deduped.append(uid)

        if not deduped:
            return []

        factory = get_async_session_factory()
        async with factory() as session:
            me = await session.get(m.SysUserRow, current_id)
            if me is None or not me.tenant_id:
                raise AppError("当前用户缺少租户信息，无法邀请协作者", status_code=422)

            result = await session.execute(
                select(m.SysUserRow).where(
                    m.SysUserRow.user_id.in_(deduped),
                    m.SysUserRow.tenant_id == me.tenant_id,
                    m.SysUserRow.del_flag != "1",
                    or_(m.SysUserRow.status.is_(None), m.SysUserRow.status == "0"),
                )
            )
            found = {int(row.user_id) for row in result.scalars().all() if row.user_id is not None}

        missing = [uid for uid in deduped if uid not in found]
        if missing:
            raise AppError(f"协作者用户不存在或不可用：{missing}", status_code=422)
        return deduped
