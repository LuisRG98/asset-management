
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_admin
from app.db.session import get_db
from app.models import Role, User
from app.schemas.user import (
    UserCreate,
    UserResponse,
    UserStatusUpdate,
    UserUpdate,
    UserCreatedResponse,
    UserApprovalAvailabilityUpdate,
)
from app.services.user_service import (
    create_user,
    get_user_by_id,
    list_users,
    set_user_status,
    update_user,
)


router = APIRouter(
    prefix="/users",
    tags=["Users"],
)


def to_user_response(user: User) -> UserResponse:
    reporting = user.reporting

    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        is_active=user.is_active,
        must_change_password=user.must_change_password,
        is_available_for_approvals=(
            user.is_available_for_approvals
        ),
        roles=[role.name for role in user.roles],
        primary_supervisor_id=(
            reporting.primary_supervisor_id
            if reporting else None
        ),
        alternate_supervisor_id=(
            reporting.alternate_supervisor_id
            if reporting else None
        ),
        secretary_id=(
            reporting.secretary_id
            if reporting else None
        ),
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


@router.post(
    "",
    response_model=UserCreatedResponse,
    status_code=201,
)
def create_user_endpoint(
    data: UserCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    user, temporary_password = create_user(db, data)

    response = to_user_response(user)

    return UserCreatedResponse(
        **response.model_dump(),
        temporary_password=temporary_password,
    )


@router.get(
    "/supervisors",
    response_model=list[UserResponse],
)
def get_supervisors(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    users = db.scalars(
        select(User)
        .options(
            selectinload(User.roles),
            selectinload(User.reporting),
        )
        .where(User.is_active.is_(True))
        .order_by(User.full_name)
    ).unique().all()

    supervisors = [
        user
        for user in users
        if (
            "SUPERVISOR"
            in {role.name for role in user.roles}
        )
        and (
            "WAREHOUSE"
            not in {role.name for role in user.roles}
        )
    ]

    return [
        to_user_response(user)
        for user in supervisors
    ]


@router.get(
    "/secretaries",
    response_model=list[UserResponse],
)
def get_secretaries(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    users = db.scalars(
        select(User)
        .options(
            selectinload(User.roles),
            selectinload(User.reporting),
        )
        .where(User.is_active.is_(True))
        .order_by(User.full_name)
    ).unique().all()

    secretaries = [
        user
        for user in users
        if (
            "SECRETARY"
            in {role.name for role in user.roles}
        )
        and (
            "WAREHOUSE"
            not in {role.name for role in user.roles}
        )
    ]

    return [
        to_user_response(user)
        for user in secretaries
    ]


@router.get(
    "",
    response_model=list[UserResponse],
)
def get_users(
    search: str | None = Query(
        default=None,
        max_length=100,
    ),
    role: str | None = Query(
        default=None,
        max_length=30,
    ),
    active: bool | None = None,
    limit: int = Query(
        default=50,
        ge=1,
        le=100,
    ),
    offset: int = Query(
        default=0,
        ge=0,
    ),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    users = list_users(
        db=db,
        search=search,
        role=role,
        active=active,
    )

    return [
        to_user_response(user)
        for user in users[offset:offset + limit]
    ]


@router.get(
    "/{user_id}",
    response_model=UserResponse,
)
def get_user_endpoint(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    user = get_user_by_id(db, user_id)

    return to_user_response(user)


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
)
def update_user_endpoint(
    user_id: uuid.UUID,
    data: UserUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    user = get_user_by_id(db, user_id)

    updated_user = update_user(
        db,
        user,
        data,
    )

    updated_user = get_user_by_id(
        db,
        updated_user.id,
    )

    return to_user_response(updated_user)


@router.patch(
    "/{user_id}/status",
    response_model=UserResponse,
)
def update_user_status_endpoint(
    user_id: uuid.UUID,
    data: UserStatusUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if user_id == admin.id and not data.is_active:
        raise HTTPException(
            status_code=400,
            detail="No puedes desactivar tu propia cuenta",
        )

    user = get_user_by_id(db, user_id)

    updated_user = set_user_status(
        db,
        user,
        data.is_active,
    )

    updated_user = get_user_by_id(
        db,
        updated_user.id,
    )

    return to_user_response(updated_user)


@router.patch(
    "/{user_id}/approval-availability",
    response_model=UserResponse,
)
def update_approval_availability(
    user_id: uuid.UUID,
    data: UserApprovalAvailabilityUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """
    Permite al administrador habilitar o deshabilitar
    la disponibilidad de un supervisor para aprobar solicitudes.
    """

    user = get_user_by_id(db, user_id)

    roles = {
        role.name
        for role in user.roles
    }

    if (
        "SUPERVISOR" not in roles
        or "WAREHOUSE" in roles
    ):
        raise HTTPException(
            status_code=400,
            detail=(
                "El usuario seleccionado no es "
                "un supervisor válido"
            ),
        )

    user.is_available_for_approvals = (
        data.is_available_for_approvals
    )

    db.commit()
    db.refresh(user)

    user = get_user_by_id(
        db,
        user.id,
    )

    return to_user_response(user)
