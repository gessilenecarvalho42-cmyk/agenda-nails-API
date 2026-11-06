from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth_security import obter_usuario_atual

from app.models.user import User
from app.models.manicure import Manicure
from app.models.availability_block import AvailabilityBlock

from app.schemas.availability_block import (
    AvailabilityBlockCreate,
    AvailabilityBlockResponse,
)


router = APIRouter(
    prefix="/api/availability-blocks",
    tags=["Availability Blocks"]
)


def obter_manicure_logada(
    usuario: User,
    db: Session
) -> Manicure:

    if (
        usuario.role.upper() != "MANICURE"
        or usuario.manicure_id is None
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Acesso permitido somente para manicures."
        )

    manicure = db.query(Manicure).filter(
        Manicure.id == usuario.manicure_id,
        Manicure.active.is_(True)
    ).first()

    if not manicure:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Manicure não encontrada ou inativa."
        )

    return manicure


@router.post(
    "/",
    response_model=AvailabilityBlockResponse,
    status_code=status.HTTP_201_CREATED
)
def create_availability_block(
    dados: AvailabilityBlockCreate,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):

    manicure = obter_manicure_logada(usuario, db)

    novo_bloqueio = AvailabilityBlock(
        manicure_id=manicure.id,
        date=dados.date,
        start_time=dados.start_time,
        end_time=dados.end_time,
        reason=dados.reason,
        active=dados.active
    )

    db.add(novo_bloqueio)
    db.commit()
    db.refresh(novo_bloqueio)

    return novo_bloqueio


@router.get(
    "/",
    response_model=list[AvailabilityBlockResponse]
)
def list_availability_blocks(
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):

    manicure = obter_manicure_logada(usuario, db)

    return (
        db.query(AvailabilityBlock)
        .filter(
            AvailabilityBlock.manicure_id == manicure.id,
            AvailabilityBlock.active.is_(True)
        )
        .order_by(AvailabilityBlock.date)
        .all()
    )


@router.delete(
    "/{block_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_availability_block(
    block_id: int,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):

    manicure = obter_manicure_logada(usuario, db)

    bloqueio = db.query(AvailabilityBlock).filter(
        AvailabilityBlock.id == block_id,
        AvailabilityBlock.manicure_id == manicure.id
    ).first()

    if not bloqueio:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Bloqueio não encontrado."
        )

    db.delete(bloqueio)
    db.commit()

    return None