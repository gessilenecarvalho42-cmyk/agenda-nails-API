from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth_security import obter_usuario_atual
from app.models.notification import Notification
from app.models.appointment import Appointment
from app.models.user import User
from app.schemas.notification import NotificationResponse


router = APIRouter(
    prefix="/api/notifications",
    tags=["Notifications"]
)


def consultar_notificacoes(db: Session, usuario: User):
    consulta = db.query(Notification).join(
        Notification.appointment
    )

    if usuario.role.upper() == "CLIENTE" and usuario.client_id:
        return consulta.filter(
            Appointment.client_id == usuario.client_id
        )

    if usuario.role.upper() == "MANICURE" and usuario.manicure_id:
        return consulta.filter(
            Appointment.manicure_id == usuario.manicure_id
        )

    raise HTTPException(
        status_code=403,
        detail="Conta sem vínculo válido com cliente ou manicure."
    )


@router.get(
    "/minhas",
    response_model=list[NotificationResponse]
)
def minhas_notificacoes(
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    return consultar_notificacoes(
        db, usuario
    ).order_by(Notification.sent_date.desc()).all()


@router.put(
    "/{notification_id}/ler",
    response_model=NotificationResponse
)
def marcar_como_lida(
    notification_id: int,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    notificacao = consultar_notificacoes(
        db, usuario
    ).filter(
        Notification.id == notification_id
    ).first()

    if not notificacao:
        raise HTTPException(
            status_code=404,
            detail="Notificação não encontrada."
        )

    notificacao.read = True

    db.commit()
    db.refresh(notificacao)

    return notificacao