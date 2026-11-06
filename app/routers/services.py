from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth_security import obter_usuario_atual
from app.models.service import Service
from app.models.user import User
from app.schemas.service import (
    ServiceCreate,
    ServiceUpdate,
    ServiceResponse,
)


router = APIRouter(
    prefix="/api/services",
    tags=["Services"]
)


def verificar_manicure(usuario: User):
    if usuario.role != "MANICURE" or not usuario.manicure_id:
        raise HTTPException(
            status_code=403,
            detail="Acesso permitido somente para manicures."
        )


@router.post(
    "/",
    response_model=ServiceResponse,
    status_code=status.HTTP_201_CREATED
)
def create_service(
    service_data: ServiceCreate,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    verificar_manicure(usuario)

    service = Service(
        name=service_data.name,
        description=service_data.description,
        price=service_data.price,
        duration=service_data.duration,
        active=True,
        manicure_id=usuario.manicure_id
    )

    db.add(service)
    db.commit()
    db.refresh(service)

    return service


# Serviços da manicure logada
@router.get(
    "/minhas",
    response_model=list[ServiceResponse]
)
def list_my_services(
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    verificar_manicure(usuario)

    return db.query(Service).filter(
        Service.manicure_id == usuario.manicure_id,
        Service.active.is_(True)
    ).order_by(Service.id).all()


# Lista geral para os clientes escolherem serviços
@router.get(
    "/",
    response_model=list[ServiceResponse]
)
def list_services(db: Session = Depends(get_db)):
    return db.query(Service).filter(
        Service.active.is_(True)
    ).order_by(Service.id).all()


@router.get(
    "/{service_id}",
    response_model=ServiceResponse
)
def get_service(
    service_id: int,
    db: Session = Depends(get_db)
):
    service = db.query(Service).filter(
        Service.id == service_id
    ).first()

    if not service:
        raise HTTPException(
            status_code=404,
            detail="Serviço não encontrado."
        )

    return service


@router.put(
    "/{service_id}",
    response_model=ServiceResponse
)
def update_service(
    service_id: int,
    service_data: ServiceUpdate,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    verificar_manicure(usuario)

    service = db.query(Service).filter(
        Service.id == service_id,
        Service.manicure_id == usuario.manicure_id
    ).first()

    if not service:
        raise HTTPException(
            status_code=404,
            detail="Serviço não encontrado ou não pertence à sua conta."
        )

    dados = service_data.model_dump(exclude_unset=True)

    for campo, valor in dados.items():
        setattr(service, campo, valor)

    db.commit()
    db.refresh(service)

    return service


@router.delete(
    "/{service_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_service(
    service_id: int,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    verificar_manicure(usuario)

    service = db.query(Service).filter(
        Service.id == service_id,
        Service.manicure_id == usuario.manicure_id
    ).first()

    if not service:
        raise HTTPException(
            status_code=404,
            detail="Serviço não encontrado ou não pertence à sua conta."
        )

    if service.appointments:
        raise HTTPException(
            status_code=409,
            detail="Não é possível excluir um serviço que possui agendamentos."
        )

    db.delete(service)
    db.commit()

    return None