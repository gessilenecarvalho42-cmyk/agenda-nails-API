from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.models.manicure import Manicure
from app.schemas.manicure import (
    ManicureCreate,
    ManicureUpdate,
    ManicureResponse,
)


router = APIRouter(
    prefix="/api/manicures",
    tags=["Manicures"]
)


@router.post(
    "/",
    response_model=ManicureResponse,
    status_code=status.HTTP_201_CREATED
)
def create_manicure(
    manicure: ManicureCreate,
    db: Session = Depends(get_db)
):
    phone = manicure.phone.strip()

    # Verifica se já existe uma manicure ativa com esse telefone.
    existing_manicure = db.query(Manicure).filter(
        Manicure.phone == phone,
        Manicure.active.is_(True)
    ).first()

    if existing_manicure:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Este telefone já está cadastrado para uma manicure. "
                "Verifique o cadastro existente antes de continuar."
            )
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
        db.commit()
        db.refresh(new_manicure)

        return new_manicure

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Este telefone já está cadastrado para uma manicure."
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
    manicure = (
        db.query(Manicure)
        .filter(Manicure.id == manicure_id)
        .first()
    )

    if not manicure:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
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
    db: Session = Depends(get_db)
):
    manicure = (
        db.query(Manicure)
        .filter(Manicure.id == manicure_id)
        .first()
    )

    if not manicure:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Manicure não encontrada."
        )

    if manicure_data.name is not None:
        manicure.name = manicure_data.name

    if manicure_data.phone is not None:
        new_phone = manicure_data.phone.strip()

        # Verifica se outra manicure ativa já utiliza esse telefone.
        existing_manicure = db.query(Manicure).filter(
            Manicure.phone == new_phone,
            Manicure.active.is_(True),
            Manicure.id != manicure_id
        ).first()

        if existing_manicure:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Este telefone já pertence a outra manicure ativa."
                )
            )

        manicure.phone = new_phone

    # Atualiza o endereço.
    if manicure_data.address is not None:
        manicure.address = manicure_data.address

    # Atualiza a descrição dos serviços.
    if manicure_data.description is not None:
        manicure.description = manicure_data.description

    try:
        db.commit()
        db.refresh(manicure)

        return manicure

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Este telefone já está cadastrado para outra manicure."
        )


@router.delete(
    "/{manicure_id}",
    response_model=ManicureResponse
)
def delete_manicure(
    manicure_id: int,
    db: Session = Depends(get_db)
):
    manicure = (
        db.query(Manicure)
        .filter(Manicure.id == manicure_id)
        .first()
    )

    if not manicure:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Manicure não encontrada."
        )

    # Anonimização dos dados e inativação do registro.
    manicure.name = "Manicure anonimizada"
    manicure.phone = f"ANONIMIZADO-{manicure.id}"
    manicure.address = None
    manicure.description = None
    manicure.active = False

    db.commit()
    db.refresh(manicure)

    return manicure