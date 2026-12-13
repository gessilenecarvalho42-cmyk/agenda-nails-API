from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.manicure import Manicure
from app.models.user import User
from app.schemas.manicure import (
    ManicureCreate,
    ManicureUpdate,
    ManicureResponse,
)
from app.auth_security import obter_usuario_atual


router = APIRouter(
    prefix="/api/manicures",
    tags=["Manicures"]
)


def verificar_manicure_propria(usuario: User, manicure_id: int):
    if (
        usuario.role != "MANICURE"
        or usuario.manicure_id != manicure_id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para alterar esta manicure."
        )


@router.post(
    "/",
    response_model=ManicureResponse,
    status_code=status.HTTP_201_CREATED
)
def create_manicure(
    manicure: ManicureCreate,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    if usuario.role != "MANICURE":
        raise HTTPException(
            status_code=403,
            detail="Apenas manicures podem realizar esta operação."
        )

    if usuario.manicure_id is not None:
        raise HTTPException(
            status_code=403,
            detail="Esta conta já possui um cadastro de manicure."
        )

    phone = manicure.phone.strip()

    existing_manicure = db.query(Manicure).filter(
        Manicure.phone == phone
    ).first()

    if existing_manicure:
        raise HTTPException(
            status_code=409,
            detail="Este telefone já está cadastrado."
        )

    existing_user = db.query(User).filter(
        User.phone == phone,
        User.id != usuario.id
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Este telefone já está utilizado por outra conta."
        )

    new_manicure = Manicure(
        name=manicure.name,
        phone=phone,
        address=manicure.address,
        description=manicure.description,
        active=True
    )

    try:
        db.add(new_manicure)
        db.flush()

        usuario.manicure_id = new_manicure.id
        usuario.phone = phone

        db.commit()
        db.refresh(new_manicure)

        return new_manicure

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Não foi possível cadastrar esta manicure."
        )


@router.get(
    "/",
    response_model=list[ManicureResponse]
)
def list_manicures(
    db: Session = Depends(get_db)
):
    return (
        db.query(Manicure)
        .filter(Manicure.active.is_(True))
        .all()
    )


@router.get(
    "/{manicure_id}",
    response_model=ManicureResponse
)
def get_manicure(
    manicure_id: int,
    db: Session = Depends(get_db)
):
    manicure = db.query(Manicure).filter(
        Manicure.id == manicure_id,
        Manicure.active.is_(True)
    ).first()

    if not manicure:
        raise HTTPException(
            status_code=404,
            detail="Manicure não encontrada."
        )

    return manicure


@router.put(
    "/{manicure_id}",
    response_model=ManicureResponse
)
def update_manicure(
    manicure_id: int,
    manicure_data: ManicureUpdate,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    verificar_manicure_propria(usuario, manicure_id)

    manicure = db.query(Manicure).filter(
        Manicure.id == manicure_id,
        Manicure.active.is_(True)
    ).first()

    if not manicure:
        raise HTTPException(
            status_code=404,
            detail="Manicure não encontrada."
        )

    if manicure_data.name is not None:
        manicure.name = manicure_data.name

    if manicure_data.phone is not None:
        new_phone = manicure_data.phone.strip()

        existing_manicure = db.query(Manicure).filter(
            Manicure.phone == new_phone,
            Manicure.id != manicure_id
        ).first()

        if existing_manicure:
            raise HTTPException(
                status_code=409,
                detail="Este telefone já pertence a outra manicure."
            )

        existing_user = db.query(User).filter(
            User.phone == new_phone,
            User.id != usuario.id
        ).first()

        if existing_user:
            raise HTTPException(
                status_code=409,
                detail="Este telefone já está utilizado por outra conta."
            )

        manicure.phone = new_phone
        usuario.phone = new_phone

    if manicure_data.address is not None:
        manicure.address = manicure_data.address

    if manicure_data.description is not None:
        manicure.description = manicure_data.description

    try:
        db.commit()
        db.refresh(manicure)

        return manicure

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Não foi possível atualizar os dados da manicure."
        )


@router.delete(
    "/{manicure_id}",
    response_model=ManicureResponse
)
def delete_manicure(
    manicure_id: int,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    verificar_manicure_propria(usuario, manicure_id)

    manicure = db.query(Manicure).filter(
        Manicure.id == manicure_id
    ).first()

    if not manicure:
        raise HTTPException(
            status_code=404,
            detail="Manicure não encontrada."
        )

    manicure.name = "Manicure anonimizada"
    manicure.phone = f"ANONIMIZADO-{manicure.id}"
    manicure.address = None
    manicure.description = None
    manicure.active = False

    db.commit()
    db.refresh(manicure)

    return manicure