import os
from dotenv import load_dotenv
load_dotenv()
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User


SECRET_KEY = os.getenv("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError(
        "Configure a variável de ambiente SECRET_KEY antes de iniciar a API."
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60

bearer_scheme = HTTPBearer()


def criar_token_acesso(user: User) -> str:
    expiracao = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    dados = {
        "sub": str(user.id),
        "exp": expiracao,
    }

    return jwt.encode(
        dados,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def obter_usuario_atual(
    credenciais: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    erro = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Autenticação inválida ou expirada.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    token = credenciais.credentials

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM],
        )

        sub = payload.get("sub")

        if not sub:
            raise erro

        user_id = int(sub)

    except (JWTError, ValueError) as exc:
        print(
            "Erro ao validar token:",
            type(exc).__name__,
            str(exc),
        )
        raise erro

    usuario = db.query(User).filter(
        User.id == user_id
    ).first()

    if not usuario:
        print(
            "Erro: usuário do token não encontrado. ID:",
            user_id,
        )
        raise erro

    print(
        "Usuário autenticado:",
        usuario.id,
        usuario.role,
    )

    return usuario

    