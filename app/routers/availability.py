from datetime import date, datetime, timedelta
import re

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database import get_db
from app.auth_security import obter_usuario_atual

from app.models.user import User
from app.models.manicure import Manicure
from app.models.availability import Availability
from app.models.availability_block import AvailabilityBlock
from app.models.appointment import Appointment
from app.models.service import Service

from app.schemas.availability import (
    AvailabilityCreate,
    AvailabilityUpdate,
    AvailabilityResponse,
)


router = APIRouter(
    prefix="/api/availability",
    tags=["Availability"]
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


def obter_duracao(servico: Service) -> int:
    texto = str(servico.duration).strip().lower()

    horas = re.fullmatch(
        r"(\d+)\s*h(?:oras?)?\s*(\d+)?",
        texto
    )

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

    if numeros and int(numeros[0]) > 0:
        return int(numeros[0])

    raise HTTPException(
        status_code=422,
        detail="A duração do serviço está cadastrada incorretamente."
    )


def sobrepoe(inicio1, fim1, inicio2, fim2):
    return inicio1 < fim2 and fim1 > inicio2


# CONSULTA PÚBLICA DOS HORÁRIOS DISPONÍVEIS
@router.get("/slots")
def consultar_horarios_disponiveis(
    manicure_id: int,
    service_id: int,
    data: date,
    db: Session = Depends(get_db)
):
    if data < date.today():
        raise HTTPException(
            status_code=400,
            detail="Não é possível consultar uma data passada."
        )

    manicure = db.query(Manicure).filter(
        Manicure.id == manicure_id,
        Manicure.active.is_(True)
    ).first()

    if not manicure:
        raise HTTPException(
            status_code=404,
            detail="Manicure não encontrada ou inativa."
        )

    servico = db.query(Service).filter(
        Service.id == service_id
    ).first()

    if not servico:
        raise HTTPException(
            status_code=404,
            detail="Serviço não encontrado."
        )

    disponibilidade = db.query(Availability).filter(
        Availability.manicure_id == manicure_id,
        Availability.weekday == data.weekday(),
        Availability.active.is_(True)
    ).first()

    if not disponibilidade:
        return []

    duracao = obter_duracao(servico)

    inicio_expediente = datetime.combine(
        data,
        disponibilidade.start_time
    )

    fim_expediente = datetime.combine(
        data,
        disponibilidade.end_time
    )

    # Intervalo de almoço
    inicio_intervalo = None
    fim_intervalo = None

    if (
        disponibilidade.break_start is not None
        and disponibilidade.break_end is not None
    ):
        inicio_intervalo = datetime.combine(
            data,
            disponibilidade.break_start
        )

        fim_intervalo = datetime.combine(
            data,
            disponibilidade.break_end
        )

    # Bloqueios da agenda
    bloqueios = db.query(AvailabilityBlock).filter(
        AvailabilityBlock.manicure_id == manicure_id,
        AvailabilityBlock.date == data,
        AvailabilityBlock.active.is_(True)
    ).all()

    # Agendamentos existentes
    agendamentos = db.query(Appointment).filter(
        Appointment.manicure_id == manicure_id,
        Appointment.date == data,
        Appointment.status != "CANCELADO"
    ).all()

    horarios_ocupados = []

    for agendamento in agendamentos:
        servico_existente = db.query(Service).filter(
            Service.id == agendamento.service_id
        ).first()

        if not servico_existente:
            continue

        duracao_existente = obter_duracao(servico_existente)

        inicio_existente = datetime.combine(
            data,
            agendamento.time
        )

        fim_existente = inicio_existente + timedelta(
            minutes=duracao_existente
        )

        horarios_ocupados.append(
            (inicio_existente, fim_existente)
        )

    # Geração dos horários de 30 em 30 minutos
    horarios_disponiveis = []

    inicio_candidato = inicio_expediente

    while True:
        fim_candidato = inicio_candidato + timedelta(
            minutes=duracao
        )

        if fim_candidato > fim_expediente:
            break

        disponivel = True

        # Verifica o almoço
        if (
            inicio_intervalo is not None
            and sobrepoe(
                inicio_candidato,
                fim_candidato,
                inicio_intervalo,
                fim_intervalo
            )
        ):
            disponivel = False

        # Verifica os bloqueios
        for bloqueio in bloqueios:
            if (
                bloqueio.start_time is None
                and bloqueio.end_time is None
            ):
                disponivel = False
                break

            inicio_bloqueio = datetime.combine(
                data,
                bloqueio.start_time
            )

            fim_bloqueio = datetime.combine(
                data,
                bloqueio.end_time
            )

            if sobrepoe(
                inicio_candidato,
                fim_candidato,
                inicio_bloqueio,
                fim_bloqueio
            ):
                disponivel = False
                break

        # Verifica outros agendamentos
        if disponivel:
            for inicio_ocupado, fim_ocupado in horarios_ocupados:
                if sobrepoe(
                    inicio_candidato,
                    fim_candidato,
                    inicio_ocupado,
                    fim_ocupado
                ):
                    disponivel = False
                    break

        # Não oferece horários passados no dia atual
        if data == date.today():
            if inicio_candidato <= datetime.now():
                disponivel = False

        if disponivel:
            horarios_disponiveis.append(
                inicio_candidato.strftime("%H:%M")
            )

        inicio_candidato += timedelta(minutes=30)

    return horarios_disponiveis


@router.post(
    "/",
    response_model=AvailabilityResponse,
    status_code=status.HTTP_201_CREATED
)
def create_availability(
    dados: AvailabilityCreate,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    manicure = obter_manicure_logada(usuario, db)

    disponibilidade_existente = db.query(Availability).filter(
        Availability.manicure_id == manicure.id,
        Availability.weekday == dados.weekday
    ).first()

    if disponibilidade_existente:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma disponibilidade cadastrada para esse dia."
        )

    nova_disponibilidade = Availability(
        manicure_id=manicure.id,
        weekday=dados.weekday,
        start_time=dados.start_time,
        end_time=dados.end_time,
        break_start=dados.break_start,
        break_end=dados.break_end,
        active=dados.active
    )

    try:
        db.add(nova_disponibilidade)
        db.commit()
        db.refresh(nova_disponibilidade)

        return nova_disponibilidade

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma disponibilidade para esse dia."
        )


@router.get(
    "/",
    response_model=list[AvailabilityResponse]
)
def list_availabilities(
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    manicure = obter_manicure_logada(usuario, db)

    return db.query(Availability).filter(
        Availability.manicure_id == manicure.id
    ).order_by(Availability.weekday).all()


@router.put(
    "/{availability_id}",
    response_model=AvailabilityResponse
)
def update_availability(
    availability_id: int,
    dados: AvailabilityUpdate,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    manicure = obter_manicure_logada(usuario, db)

    disponibilidade = db.query(Availability).filter(
        Availability.id == availability_id,
        Availability.manicure_id == manicure.id
    ).first()

    if not disponibilidade:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Disponibilidade não encontrada."
        )

    atualizacoes = dados.model_dump(exclude_unset=True)

    inicio = atualizacoes.get(
        "start_time", disponibilidade.start_time
    )

    fim = atualizacoes.get(
        "end_time", disponibilidade.end_time
    )

    intervalo_inicio = atualizacoes.get(
        "break_start", disponibilidade.break_start
    )

    intervalo_fim = atualizacoes.get(
        "break_end", disponibilidade.break_end
    )

    if inicio >= fim:
        raise HTTPException(
            status_code=422,
            detail="O início deve ser anterior ao término."
        )

    if (intervalo_inicio is None) != (intervalo_fim is None):
        raise HTTPException(
            status_code=422,
            detail="Informe o início e o fim do intervalo."
        )

    if intervalo_inicio is not None:
        if not (
            inicio < intervalo_inicio
            < intervalo_fim < fim
        ):
            raise HTTPException(
                status_code=422,
                detail="O intervalo deve estar dentro do expediente."
            )

    for campo, valor in atualizacoes.items():
        setattr(disponibilidade, campo, valor)

    db.commit()
    db.refresh(disponibilidade)

    return disponibilidade


@router.delete(
    "/{availability_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_availability(
    availability_id: int,
    db: Session = Depends(get_db),
    usuario: User = Depends(obter_usuario_atual)
):
    manicure = obter_manicure_logada(usuario, db)

    disponibilidade = db.query(Availability).filter(
        Availability.id == availability_id,
        Availability.manicure_id == manicure.id
    ).first()

    if not disponibilidade:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Disponibilidade não encontrada."
        )

    db.delete(disponibilidade)
    db.commit()

    return None