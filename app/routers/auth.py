import bcrypt

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.client import Client
from app.models.manicure import Manicure
from app.schemas.user import UserCreate, UserResponse, LoginRequest
from app.auth_security import criar_token_acesso


router = APIRouter(prefix="/api/auth", tags=["Auth"])


def hash_password(password: str) -> str:
    return bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(
        password.encode("utf-8"),
        hashed_password.encode("utf-8")
    )


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register(
    user: UserCreate,
    db: Session = Depends(get_db)
):
    role = user.role.strip().upper()

    if role not in ("CLIENTE", "MANICURE"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Perfil inválido. Escolha CLIENTE ou MANICURE."
        )

    existing_user = db.query(User).filter(
        User.phone == user.phone
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Telefone já cadastrado."
        )

    try:
        if role == "CLIENTE":
            existing_client = db.query(Client).filter(
                Client.phone == user.phone
            ).first()

            if existing_client:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Já existe um cliente com esse telefone."
                )

            new_client = Client(
                name=user.name,
                phone=user.phone,
                consent_whatsapp=user.consent_whatsapp,
                active=True
            )

            db.add(new_client)
            db.flush()

            new_user = User(
                phone=user.phone,
                password_hash=hash_password(user.password),
                role="CLIENTE",
                client_id=new_client.id,
                manicure_id=None
            )

        else:
            existing_manicure = db.query(Manicure).filter(
                Manicure.phone == user.phone
            ).first()

            if existing_manicure:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Já existe uma manicure com esse telefone."
                )

            new_manicure = Manicure(
                name=user.name,
                phone=user.phone,
                address=user.address,
                description=user.description,
                active=True
            )

            db.add(new_manicure)
            db.flush()

            new_user = User(
                phone=user.phone,
                password_hash=hash_password(user.password),
                role="MANICURE",
                client_id=None,
                manicure_id=new_manicure.id
            )

        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        return new_user

    except Exception:
        db.rollback()
        raise


@router.post("/login")
def login(
    login_data: LoginRequest,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.phone == login_data.phone
    ).first()

    if not user or not verify_password(
        login_data.password,
        user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Telefone ou senha inválidos."
        )

    requested_role = login_data.role.strip().upper()

    if requested_role not in ("CLIENTE", "MANICURE"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Perfil inválido. Escolha Cliente ou Manicure."
        )

    if user.role.upper() != requested_role:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "O perfil selecionado não corresponde a esta conta. "
                "Selecione o perfil correto."
            )
        )

    if requested_role == "CLIENTE" and user.client_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta conta não está vinculada a um cliente."
        )

    if requested_role == "MANICURE" and user.manicure_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta conta não está vinculada a uma manicure."
        )

    token = criar_token_acesso(user)

    return {
        "access_token": token,
        "token_type": "bearer",
        "id": user.id,
        "phone": user.phone,
        "role": user.role,
        "client_id": user.client_id,
        "manicure_id": user.manicure_id
    }