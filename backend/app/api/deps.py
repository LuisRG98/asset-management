
import uuid
from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User


# ============================================================
# AUTENTICACIÓN HTTP BEARER
# ============================================================
# Swagger mostrará el botón "Authorize" para introducir un JWT.
# El usuario debe iniciar sesión primero mediante /auth/login.
#
# auto_error=False permite que nuestra dependencia controle
# el mensaje de error cuando no se envía un token.
# ============================================================

bearer_scheme = HTTPBearer(
    auto_error=False,
)


# ============================================================
# OBTENER USUARIO AUTENTICADO
# ============================================================

def get_authenticated_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    ),
    db: Session = Depends(get_db),
) -> User:
    """
    Valida el JWT y obtiene el usuario autenticado desde PostgreSQL.

    Esta dependencia permite autenticar al usuario incluso cuando
    debe cambiar su contraseña obligatoriamente.

    Se utiliza, por ejemplo, en:
    - GET /auth/me
    - POST /auth/change-password
    """

    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciales inválidas o token ausente",
        headers={
            "WWW-Authenticate": "Bearer",
        },
    )

    # --------------------------------------------------------
    # 1. Comprobar que se haya enviado el token
    # --------------------------------------------------------

    if credentials is None:
        raise credentials_error

    # --------------------------------------------------------
    # 2. Comprobar el esquema de autenticación
    # --------------------------------------------------------

    if credentials.scheme.lower() != "bearer":
        raise credentials_error

    token = credentials.credentials

    # --------------------------------------------------------
    # 3. Decodificar y validar el JWT
    # --------------------------------------------------------

    try:
        payload = decode_access_token(token)

        subject = payload.get("sub")

        if not subject:
            raise credentials_error

        user_id = uuid.UUID(subject)

    except (
        jwt.PyJWTError,
        ValueError,
        TypeError,
        KeyError,
    ):
        raise credentials_error

    # --------------------------------------------------------
    # 4. Buscar al usuario en PostgreSQL
    # --------------------------------------------------------

    user = db.scalar(
        select(User).where(
            User.id == user_id
        )
    )

    # --------------------------------------------------------
    # 5. Verificar que el usuario exista y esté activo
    # --------------------------------------------------------

    if user is None or not user.is_active:
        raise credentials_error

    return user


# ============================================================
# USUARIO AUTENTICADO QUE YA PUEDE USAR EL SISTEMA
# ============================================================

def get_current_user(
    user: User = Depends(get_authenticated_user),
) -> User:
    """
    Obtiene al usuario autenticado.

    Si tiene una contraseña temporal y debe cambiarla,
    bloquea el acceso normal al sistema.
    """

    if user.must_change_password:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Debes cambiar tu contraseña "
                "antes de continuar"
            ),
        )

    return user


# ============================================================
# CONTROL DE ACCESO POR ROLES
# ============================================================

def require_roles(*allowed_roles: str) -> Callable:
    """
    Crea una dependencia que permite acceder a un endpoint
    únicamente a usuarios que tengan alguno de los roles
    indicados.

    Ejemplo:

        current_user: User = Depends(
            require_roles("ADMIN", "SUPERVISOR")
        )
    """

    def dependency(
        current_user: User = Depends(get_current_user),
    ) -> User:

        user_roles = {
            role.name
            for role in current_user.roles
        }

        if not user_roles.intersection(allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes permisos para esta acción",
            )

        return current_user

    return dependency


# ============================================================
# DEPENDENCIA PARA ADMINISTRADORES
# ============================================================

require_admin = require_roles("ADMIN")
    