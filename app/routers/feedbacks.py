from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth_security import obter_usuario_atual
from app.models.user import User
from app.models.appointment import Appointment
from app.models.feedback import Feedback
from app.schemas.feedback import FeedbackCreate, FeedbackResponse


router = APIRouter(
    prefix="/api/feedbacks",
    tags=["Feedbacks"]
)


@router.post(
    "/",
    response_model=FeedbackResponse,
    status_code=status.HTTP_201_CREATED
)
def create_feedback(
    feedback: FeedbackCreate,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    if usuario.role.upper() != "CLIENTE" or usuario.client_id is None:
        raise HTTPException(
            status_code=403,
            detail="Somente clientes podem avaliar."
        )

    appointment = db.query(Appointment).filter(
        Appointment.id == feedback.appointment_id,
        Appointment.client_id == usuario.client_id
    ).first()

    if not appointment:
        raise HTTPException(
            status_code=404,
            detail="Agendamento não encontrado."
        )

    if appointment.status == "CANCELADO":
        raise HTTPException(
            status_code=400,
            detail="Não é possível avaliar um agendamento cancelado."
        )

    data_hora = datetime.combine(
        appointment.date,
        appointment.time
    )

    if data_hora > datetime.now():
        raise HTTPException(
            status_code=400,
            detail="A avaliação estará disponível após o atendimento."
        )

    existente = db.query(Feedback).filter(
        Feedback.appointment_id == appointment.id
    ).first()

    if existente:
        raise HTTPException(
            status_code=400,
            detail="Este agendamento já possui uma avaliação."
        )

    nova_avaliacao = Feedback(
        rating=feedback.rating,
        comment=feedback.comment,
        appointment_id=appointment.id
    )

    db.add(nova_avaliacao)
    db.commit()
    db.refresh(nova_avaliacao)

    return nova_avaliacao


# Manicure: consulta somente as avaliações dos próprios atendimentos
@router.get(
    "/",
    response_model=list[FeedbackResponse]
)
def list_feedbacks(
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    if usuario.role.upper() != "MANICURE" or usuario.manicure_id is None:
        raise HTTPException(
            status_code=403,
            detail="Somente manicures podem consultar esta lista."
        )

    return (
        db.query(Feedback)
        .join(Appointment, Feedback.appointment_id == Appointment.id)
        .filter(Appointment.manicure_id == usuario.manicure_id)
        .all()
    )


# Cliente: consulta somente as avaliações dos próprios agendamentos
@router.get(
    "/minhas",
    response_model=list[FeedbackResponse]
)
def list_my_feedbacks(
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    if usuario.role.upper() != "CLIENTE" or usuario.client_id is None:
        raise HTTPException(
            status_code=403,
            detail="Somente clientes podem consultar suas avaliações."
        )

    return (
        db.query(Feedback)
        .join(Appointment, Feedback.appointment_id == Appointment.id)
        .filter(Appointment.client_id == usuario.client_id)
        .all()
    )


# Consulta individual: somente o cliente ou a manicure envolvidos
@router.get(
    "/{feedback_id}",
    response_model=FeedbackResponse
)
def get_feedback(
    feedback_id: int,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    consulta = (
        db.query(Feedback)
        .join(Appointment, Feedback.appointment_id == Appointment.id)
        .filter(Feedback.id == feedback_id)
    )

    if usuario.role.upper() == "CLIENTE" and usuario.client_id is not None:
        consulta = consulta.filter(
            Appointment.client_id == usuario.client_id
        )

    elif usuario.role.upper() == "MANICURE" and usuario.manicure_id is not None:
        consulta = consulta.filter(
            Appointment.manicure_id == usuario.manicure_id
        )

    else:
        raise HTTPException(
            status_code=403,
            detail="Você não tem permissão para consultar esta avaliação."
        )

    avaliacao = consulta.first()

    if not avaliacao:
        raise HTTPException(
            status_code=404,
            detail="Avaliação não encontrada."
        )

    return avaliacao