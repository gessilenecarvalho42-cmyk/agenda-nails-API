from datetime import datetime, date, timedelta
import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.auth_security import obter_usuario_atual
from app.models.user import User
from app.models.appointment import Appointment
from app.models.client import Client
from app.models.manicure import Manicure
from app.models.service import Service
from app.models.availability import Availability
from app.models.availability_block import AvailabilityBlock
from app.models.notification import Notification
from app.schemas.appointment import AppointmentCreate, AppointmentResponse


router = APIRouter(
    prefix="/api/appointments",
    tags=["Appointments"]
)


def verificar_cliente(usuario: User) -> int:
    if usuario.role.upper() != "CLIENTE" or usuario.client_id is None:
        raise HTTPException(
            status_code=403,
            detail="Esta conta não está vinculada a um cliente."
        )
    return usuario.client_id


def obter_duracao(servico: Service) -> int:
    texto = str(servico.duration).strip().lower()

    horas = re.fullmatch(r"(\d+)\s*h(?:oras?)?\s*(\d+)?", texto)

    if horas:
        total = int(horas.group(1)) * 60
        if horas.group(2):
            total += int(horas.group(2))
        return total

    if "hora" in texto:
        numeros = re.findall(r"\d+", texto)
        if numeros:
            return int(numeros[0]) * 60

    numeros = re.findall(r"\d+", texto)

    if numeros:
        duracao = int(numeros[0])
        if duracao > 0:
            return duracao

    raise HTTPException(
        status_code=422,
        detail="A duração do serviço está cadastrada incorretamente."
    )


def intervalos_se_sobrepoem(inicio1, fim1, inicio2, fim2):
    return inicio1 < fim2 and fim1 > inicio2


def validar_disponibilidade(
    db: Session,
    manicure_id: int,
    data_agendamento: date,
    hora_agendamento,
    servico: Service
):
    if data_agendamento < date.today():
        raise HTTPException(
            status_code=400,
            detail="Não é possível agendar em uma data passada."
        )

    disponibilidade = db.query(Availability).filter(
        Availability.manicure_id == manicure_id,
        Availability.weekday == data_agendamento.weekday(),
        Availability.active.is_(True)
    ).first()

    if not disponibilidade:
        raise HTTPException(
            status_code=409,
            detail="A manicure não possui expediente disponível nesse dia."
        )

    duracao = obter_duracao(servico)

    inicio = datetime.combine(data_agendamento, hora_agendamento)
    fim = inicio + timedelta(minutes=duracao)

    inicio_expediente = datetime.combine(
        data_agendamento, disponibilidade.start_time
    )
    fim_expediente = datetime.combine(
        data_agendamento, disponibilidade.end_time
    )

    if inicio < inicio_expediente or fim > fim_expediente:
        raise HTTPException(
            status_code=409,
            detail="O serviço não cabe dentro do horário de expediente."
        )

    diferenca = inicio - inicio_expediente

    if diferenca.total_seconds() % 1800 != 0:
        raise HTTPException(
            status_code=409,
            detail="Os agendamentos devem começar em intervalos de 30 minutos."
        )

    if (
        disponibilidade.break_start is not None
        and disponibilidade.break_end is not None
    ):
        inicio_intervalo = datetime.combine(
            data_agendamento, disponibilidade.break_start
        )
        fim_intervalo = datetime.combine(
            data_agendamento, disponibilidade.break_end
        )

        if intervalos_se_sobrepoem(
            inicio, fim, inicio_intervalo, fim_intervalo
        ):
            raise HTTPException(
                status_code=409,
                detail="Esse horário coincide com o intervalo da manicure."
            )

    bloqueios = db.query(AvailabilityBlock).filter(
        AvailabilityBlock.manicure_id == manicure_id,
        AvailabilityBlock.date == data_agendamento,
        AvailabilityBlock.active.is_(True)
    ).all()

    for bloqueio in bloqueios:
        if bloqueio.start_time is None and bloqueio.end_time is None:
            raise HTTPException(
                status_code=409,
                detail="A agenda da manicure está bloqueada nessa data."
            )

        inicio_bloqueio = datetime.combine(
            data_agendamento, bloqueio.start_time
        )
        fim_bloqueio = datetime.combine(
            data_agendamento, bloqueio.end_time
        )

        if intervalos_se_sobrepoem(
            inicio, fim, inicio_bloqueio, fim_bloqueio
        ):
            raise HTTPException(
                status_code=409,
                detail="Esse horário está dentro de um período bloqueado."
            )

    agendamentos = db.query(Appointment).filter(
        Appointment.manicure_id == manicure_id,
        Appointment.date == data_agendamento,
        Appointment.status != "CANCELADO"
    ).all()

    for existente in agendamentos:
        servico_existente = db.query(Service).filter(
            Service.id == existente.service_id
        ).first()

        if not servico_existente:
            continue

        duracao_existente = obter_duracao(servico_existente)

        inicio_existente = datetime.combine(
            existente.date, existente.time
        )
        fim_existente = inicio_existente + timedelta(
            minutes=duracao_existente
        )

        if intervalos_se_sobrepoem(
            inicio, fim, inicio_existente, fim_existente
        ):
            raise HTTPException(
                status_code=409,
                detail="Horário indisponível. Já existe um agendamento nesse período."
            )


@router.post(
    "/",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED
)
def create_appointment(
    appointment: AppointmentCreate,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    client_id = verificar_cliente(usuario)

    client = db.query(Client).filter(
        Client.id == client_id
    ).first()

    if not client:
        raise HTTPException(status_code=404, detail="Cliente não encontrado.")

    manicure = db.query(Manicure).filter(
        Manicure.id == appointment.manicure_id,
        Manicure.active.is_(True)
    ).first()

    if not manicure:
        raise HTTPException(
            status_code=404,
            detail="Manicure não encontrada ou inativa."
        )

    service = db.query(Service).filter(
        Service.id == appointment.service_id,
        Service.manicure_id == manicure.id,
        Service.active.is_(True)
    ).first()

    if not service:
        raise HTTPException(
            status_code=404,
            detail="Serviço não encontrado para esta manicure."
        )

    validar_disponibilidade(
        db=db,
        manicure_id=manicure.id,
        data_agendamento=appointment.date,
        hora_agendamento=appointment.time,
        servico=service
    )

    new_appointment = Appointment(
        date=appointment.date,
        time=appointment.time,
        status="CONFIRMADO",
        client_id=client_id,
        manicure_id=manicure.id,
        service_id=service.id
    )

    try:
        db.add(new_appointment)
        db.flush()

        nova_notificacao = Notification(
            type="AGENDAMENTO_CONFIRMADO",
            message=(
                f"Agendamento confirmado para "
                f"{new_appointment.date.strftime('%d/%m/%Y')} "
                f"às {new_appointment.time.strftime('%H:%M')}."
            ),
            appointment=new_appointment,
            read=False
        )

        db.add(nova_notificacao)
        db.commit()
        db.refresh(new_appointment)

    except Exception:
        db.rollback()
        raise

    return new_appointment


@router.get("/", response_model=list[AppointmentResponse])
def list_appointments(
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    client_id = verificar_cliente(usuario)

    return db.query(Appointment).filter(
        Appointment.client_id == client_id
    ).all()


@router.get("/minha-agenda", response_model=list[AppointmentResponse])
def listar_agendamentos_manicure(
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    if usuario.role.upper() != "MANICURE" or usuario.manicure_id is None:
        raise HTTPException(
            status_code=403,
            detail="Esta conta não está vinculada a uma manicure."
        )

    return db.query(Appointment).options(
        joinedload(Appointment.client),
        joinedload(Appointment.service)
    ).filter(
        Appointment.manicure_id == usuario.manicure_id
    ).order_by(
        Appointment.date,
        Appointment.time
    ).all()


@router.get("/{appointment_id}", response_model=AppointmentResponse)
def get_appointment(
    appointment_id: int,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    client_id = verificar_cliente(usuario)

    appointment = db.query(Appointment).filter(
        Appointment.id == appointment_id,
        Appointment.client_id == client_id
    ).first()

    if not appointment:
        raise HTTPException(
            status_code=404,
            detail="Agendamento não encontrado."
        )

    return appointment


@router.put(
    "/{appointment_id}/cancelar",
    response_model=AppointmentResponse
)
def cancel_appointment(
    appointment_id: int,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    client_id = verificar_cliente(usuario)

    appointment = db.query(Appointment).filter(
        Appointment.id == appointment_id,
        Appointment.client_id == client_id
    ).first()

    if not appointment:
        raise HTTPException(
            status_code=404,
            detail="Agendamento não encontrado."
        )

    if appointment.status == "CANCELADO":
        raise HTTPException(
            status_code=400,
            detail="O agendamento já está cancelado."
        )

    try:
        appointment.status = "CANCELADO"

        notificacao = Notification(
            type="AGENDAMENTO_CANCELADO",
            message=(
                f"Agendamento cancelado para "
                f"{appointment.date.strftime('%d/%m/%Y')} "
                f"às {appointment.time.strftime('%H:%M')}."
            ),
            appointment_id=appointment.id,
            read=False
        )

        db.add(notificacao)
        db.commit()
        db.refresh(appointment)

    except Exception:
        db.rollback()
        raise

    return appointment