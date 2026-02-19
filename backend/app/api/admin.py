import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.api.deps import get_current_admin, get_db
from app.models.course import Course, GenerationLog
from app.models.user import User

router = APIRouter()
logger = logging.getLogger(__name__)


class UserAdminResponse(BaseModel):
    id: str
    email: str
    username: str
    is_admin: bool
    is_active: bool
    created_at: datetime
    course_count: int = 0

    model_config = {"from_attributes": True}


class StatsResponse(BaseModel):
    total_users: int
    total_courses: int
    completed_courses: int
    failed_courses: int
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float


class LogResponse(BaseModel):
    id: int
    course_id: str
    agent: str
    message: str
    level: str
    timestamp: datetime

    model_config = {"from_attributes": True}


@router.get("/users", response_model=list[UserAdminResponse])
async def list_users(
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    users = result.scalars().all()

    user_responses = []
    for user in users:
        count_result = await db.execute(
            select(func.count()).select_from(Course).where(Course.user_id == user.id)
        )
        course_count = count_result.scalar() or 0
        user_dict = {
            "id": user.id,
            "email": user.email,
            "username": user.username,
            "is_admin": user.is_admin,
            "is_active": user.is_active,
            "created_at": user.created_at,
            "course_count": course_count,
        }
        user_responses.append(UserAdminResponse(**user_dict))

    return user_responses


@router.patch("/users/{user_id}/toggle-admin", response_model=UserAdminResponse)
async def toggle_admin(
    user_id: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot modify your own admin status")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_admin = not user.is_admin
    await db.flush()

    count_result = await db.execute(
        select(func.count()).select_from(Course).where(Course.user_id == user.id)
    )
    course_count = count_result.scalar() or 0

    logger.info(f"Admin {admin.username} toggled admin for {user.username} -> {user.is_admin}")
    return UserAdminResponse(
        id=user.id,
        email=user.email,
        username=user.username,
        is_admin=user.is_admin,
        is_active=user.is_active,
        created_at=user.created_at,
        course_count=course_count,
    )


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: str,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot delete yourself")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    await db.delete(user)
    logger.info(f"Admin {admin.username} deleted user {user.username}")


@router.get("/stats", response_model=StatsResponse)
async def get_stats(
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    total_users = await db.scalar(select(func.count()).select_from(User)) or 0
    total_courses = await db.scalar(select(func.count()).select_from(Course)) or 0
    completed = await db.scalar(
        select(func.count()).select_from(Course).where(Course.status == "completed")
    ) or 0
    failed = await db.scalar(
        select(func.count()).select_from(Course).where(Course.status == "failed")
    ) or 0
    total_input = await db.scalar(select(func.sum(Course.input_tokens))) or 0
    total_output = await db.scalar(select(func.sum(Course.output_tokens))) or 0
    total_cost = await db.scalar(select(func.sum(Course.estimated_cost_usd))) or 0.0

    return StatsResponse(
        total_users=total_users,
        total_courses=total_courses,
        completed_courses=completed,
        failed_courses=failed,
        total_input_tokens=total_input,
        total_output_tokens=total_output,
        total_cost_usd=round(total_cost, 4),
    )


@router.get("/logs", response_model=list[LogResponse])
async def get_logs(
    limit: int = 100,
    course_id: Optional[str] = None,
    admin: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    query = select(GenerationLog).order_by(GenerationLog.timestamp.desc()).limit(limit)
    if course_id:
        query = query.where(GenerationLog.course_id == course_id)

    result = await db.execute(query)
    return result.scalars().all()
