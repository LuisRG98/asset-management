
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.security import (
    generate_temporary_password,
    hash_password,
)
from app.models import Role, User, UserReporting
from app.schemas.user import UserCreate, UserUpdate


def validate_supervisor(
    db: Session,
    supervisor_id: uuid.UUID | None,
    employee_id: uuid.UUID | None = None,
) -> User | None:
    if supervisor_id is None:
        return None

    if employee_id and supervisor_id == employee_id:
        raise HTTPException(
            status_code=400,
            detail="Un usuario no puede ser su propio supervisor",
        )

    supervisor = db.scalar(
        select(User)
        .options(selectinload(User.roles))
        .where(User.id == supervisor_id)
    )

    if supervisor is None or not supervisor.is_active:
        raise HTTPException(
            status_code=400,
            detail="El supervisor no existe o está inactivo",
        )

    role_names = {role.name for role in supervisor.roles}

    if "SUPERVISOR" not in role_names:
        raise HTTPException(
            status_code=400,
            detail="El usuario asignado no tiene rol SUPERVISOR",
        )

    if "WAREHOUSE" in role_names:
        raise HTTPException(
            status_code=400,
            detail="Un usuario WAREHOUSE no puede ser supervisor",
        )

    return supervisor


def validate_secretary(
    db: Session,
    secretary_id: uuid.UUID | None,
    employee_id: uuid.UUID | None = None,
) -> User | None:
    if secretary_id is None:
        return None

    if employee_id and secretary_id == employee_id:
        raise HTTPException(
            status_code=400,
            detail="Un usuario no puede ser su propia secretaria",
        )

    secretary = db.scalar(
        select(User)
        .options(selectinload(User.roles))
        .where(User.id == secretary_id)
    )

    if secretary is None or not secretary.is_active:
        raise HTTPException(
            status_code=400,
            detail="La secretaria no existe o está inactiva",
        )

    role_names = {role.name for role in secretary.roles}

    if "SECRETARY" not in role_names:
        raise HTTPException(
            status_code=400,
            detail="El usuario asignado no tiene rol SECRETARY",
        )

    if "WAREHOUSE" in role_names:
        raise HTTPException(
            status_code=400,
            detail="Un usuario WAREHOUSE no puede ser secretaria",
        )

    return secretary


def validate_roles(
    db: Session,
    role_names: list[str],
) -> list[Role]:
    if (
        "WAREHOUSE" in role_names
        and "SUPERVISOR" in role_names
    ):
        raise HTTPException(
            status_code=400,
            detail="WAREHOUSE y SUPERVISOR son incompatibles",
        )

    if (
        "WAREHOUSE" in role_names
        and "SECRETARY" in role_names
    ):
        raise HTTPException(
            status_code=400,
            detail="WAREHOUSE y SECRETARY son incompatibles",
        )

    roles = db.scalars(
        select(Role).where(Role.name.in_(role_names))
    ).all()

    found_names = {role.name for role in roles}
    missing = set(role_names) - found_names

    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Roles no encontrados: {sorted(missing)}",
        )

    return list(roles)


def create_user(
    db: Session,
    data: UserCreate,
) -> tuple[User, str]:
    existing = db.scalar(
        select(User).where(User.email == data.email)
    )

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Ya existe un usuario con ese correo",
        )

    validate_supervisor(
        db,
        data.primary_supervisor_id,
    )

    validate_supervisor(
        db,
        data.alternate_supervisor_id,
    )

    roles = validate_roles(db, data.roles)

    temporary_password = generate_temporary_password()

    user = User(
        full_name=data.full_name,
        email=data.email,
        password_hash=hash_password(temporary_password),
        is_active=True,
        must_change_password=True,
        roles=roles,
    )

    db.add(user)
    db.flush()

    # Validamos después del flush para poder comprobar
    # que el usuario no se asigne a sí mismo.
    validate_secretary(
        db,
        data.secretary_id,
        user.id,
    )

    if (
        data.primary_supervisor_id
        or data.alternate_supervisor_id
        or data.secretary_id
    ):
        reporting = UserReporting(
            user_id=user.id,
            primary_supervisor_id=data.primary_supervisor_id,
            alternate_supervisor_id=data.alternate_supervisor_id,
            secretary_id=data.secretary_id,
        )
        db.add(reporting)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=(
                "No se pudo crear el usuario por una "
                "restricción de datos"
            ),
        )

    db.refresh(user)

    return user, temporary_password


def get_user_by_id(
    db: Session,
    user_id: uuid.UUID,
) -> User:
    user = db.scalar(
        select(User)
        .options(
            selectinload(User.roles),
            selectinload(User.reporting),
        )
        .where(User.id == user_id)
    )

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Usuario no encontrado",
        )

    return user


def list_users(
    db: Session,
    search: str | None = None,
    role: str | None = None,
    active: bool | None = None,
) -> list[User]:
    query = (
        select(User)
        .options(
            selectinload(User.roles),
            selectinload(User.reporting),
        )
        .order_by(User.full_name)
    )

    if search:
        search_term = f"%{search.strip()}%"
        query = query.where(
            User.full_name.ilike(search_term)
            | User.email.ilike(search_term)
        )

    if active is not None:
        query = query.where(User.is_active == active)

    if role:
        query = query.join(User.roles).where(
            Role.name == role.upper()
        )

    return list(db.scalars(query).unique().all())


def update_user(
    db: Session,
    user: User,
    data: UserUpdate,
) -> User:
    values = data.model_dump(exclude_unset=True)

    roles_data = values.pop("roles", None)

    primary_id = values.pop(
        "primary_supervisor_id",
        None,
    )

    alternate_id = values.pop(
        "alternate_supervisor_id",
        None,
    )

    # Diferenciamos entre campo omitido y campo enviado como null.
    secretary_provided = "secretary_id" in values
    secretary_id = values.pop("secretary_id", None)

    for field, value in values.items():
        setattr(user, field, value)

    if roles_data is not None:
        user.roles = validate_roles(db, roles_data)

    if primary_id is not None:
        validate_supervisor(
            db,
            primary_id,
            user.id,
        )

    if alternate_id is not None:
        validate_supervisor(
            db,
            alternate_id,
            user.id,
        )

    if secretary_provided and secretary_id is not None:
        validate_secretary(
            db,
            secretary_id,
            user.id,
        )

    if (
        primary_id is not None
        or alternate_id is not None
        or secretary_provided
    ):
        reporting = user.reporting

        if reporting is None:
            reporting = UserReporting(
                user_id=user.id,
            )
            db.add(reporting)
            user.reporting = reporting

        if primary_id is not None:
            reporting.primary_supervisor_id = primary_id

        if alternate_id is not None:
            reporting.alternate_supervisor_id = alternate_id

        if secretary_provided:
            reporting.secretary_id = secretary_id

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=(
                "No se pudo actualizar el usuario. "
                "Verifica que el correo no esté duplicado "
                "y que las asignaciones sean válidas."
            ),
        )

    db.refresh(user)

    return user


def set_user_status(
    db: Session,
    user: User,
    is_active: bool,
) -> User:
    user.is_active = is_active

    db.commit()
    db.refresh(user)

    return user
