from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.client import Client
from app.models.user import User
from app.schemas.client import ClientCreate, ClientUpdate, ClientResponse
from app.auth_security import obter_usuario_atual

router = APIRouter(
    prefix="/api/clients",
    tags=["Clients"]
)


def verificar_cliente_proprio(usuario: User, client_id: int):
    if usuario.role != "CLIENTE" or usuario.client_id != client_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para acessar este cliente."
        )


def verificar_manicure(usuario: User):
    if usuario.role != "MANICURE" or usuario.manicure_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Apenas manicures podem realizar esta operação."
        )


@router.post(
    "/",
    response_model=ClientResponse,
    status_code=status.HTTP_201_CREATED
)
def create_client(
    client: ClientCreate,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    verificar_manicure(usuario)

    existing_client = db.query(Client).filter(
        Client.phone == client.phone
    ).first()

    if existing_client:
        raise HTTPException(
            status_code=400,
            detail="Cliente já cadastrado."
        )

    new_client = Client(
        name=client.name,
        phone=client.phone,
        consent_whatsapp=client.consent_whatsapp,
        active=True
    )

    db.add(new_client)
    db.commit()
    db.refresh(new_client)

    return new_client


@router.get(
    "/",
    response_model=list[ClientResponse]
)
def list_clients(
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    verificar_manicure(usuario)

    return db.query(Client).filter(
        Client.active == True
    ).all()


@router.get(
    "/{client_id}",
    response_model=ClientResponse
)
def get_client(
    client_id: int,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    verificar_cliente_proprio(usuario, client_id)

    client = db.query(Client).filter(
        Client.id == client_id
    ).first()

    if not client:
        raise HTTPException(
            status_code=404,
            detail="Cliente não encontrado."
        )

    return client


@router.put(
    "/{client_id}",
    response_model=ClientResponse
)
def update_client(
    client_id: int,
    client_data: ClientUpdate,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    verificar_cliente_proprio(usuario, client_id)

    client = db.query(Client).filter(
        Client.id == client_id
    ).first()

    if not client:
        raise HTTPException(
            status_code=404,
            detail="Cliente não encontrado."
        )

    usuario_conta = db.query(User).filter(
        User.client_id == client_id
    ).first()

    if client_data.phone is not None:
        existing_client = db.query(Client).filter(
            Client.phone == client_data.phone,
            Client.id != client_id
        ).first()

        if existing_client:
            raise HTTPException(
                status_code=400,
                detail="Telefone já cadastrado para outro cliente."
            )

        existing_user = db.query(User).filter(
            User.phone == client_data.phone,
            User.id != usuario.id
        ).first()

        if existing_user:
            raise HTTPException(
                status_code=400,
                detail="Telefone já utilizado por outra conta."
            )

    try:
        if client_data.name is not None:
            client.name = client_data.name

        if client_data.phone is not None:
            client.phone = client_data.phone
            usuario_conta.phone = client_data.phone

        if client_data.consent_whatsapp is not None:
            client.consent_whatsapp = client_data.consent_whatsapp

        db.commit()
        db.refresh(client)

    except Exception:
        db.rollback()
        raise

    return client


@router.delete(
    "/{client_id}",
    response_model=ClientResponse
)
def delete_client(
    client_id: int,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    verificar_cliente_proprio(usuario, client_id)

    client = db.query(Client).filter(
        Client.id == client_id
    ).first()

    if not client:
        raise HTTPException(
            status_code=404,
            detail="Cliente não encontrado."
        )

    client.name = "Cliente anonimizado"
    client.phone = f"ANONIMIZADO-{client.id}"
    client.consent_whatsapp = False
    client.active = False

    db.commit()
    db.refresh(client)

    return client