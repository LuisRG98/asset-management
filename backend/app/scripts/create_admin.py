
from getpass import getpass

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Role, User


def main() -> None:
    db = SessionLocal()

    try:
        admin_role = db.get(Role, "ADMIN")

        if admin_role is None:
            print(
                "El rol ADMIN no existe. "
                "Primero debes aplicar la migración."
            )
            return

        existing_admin = db.scalar(
            select(User)
            .join(User.roles)
            .where(Role.name == "ADMIN")
        )

        if existing_admin:
            print("Ya existe un administrador.")
            return

        full_name = input("Nombre completo: ").strip()
        email = input("Correo electrónico: ").strip().lower()

        password = getpass("Contraseña inicial: ")
        confirmation = getpass("Confirmar contraseña: ")

        if password != confirmation:
            print("Las contraseñas no coinciden.")
            return

        if len(password) < 12:
            print("La contraseña debe tener al menos 12 caracteres.")
            return

        user = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            is_active=True,
            must_change_password=False,
            roles=[admin_role],
        )

        db.add(user)
        db.commit()

        print("Administrador creado correctamente.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
