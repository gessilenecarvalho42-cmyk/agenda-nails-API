from datetime import date, time
from pydantic import BaseModel


class AppointmentCreate(BaseModel):
    date: date
    time: time
    status: str = "CONFIRMADO"
    client_id: int
    manicure_id: int
    service_id: int


class ServiceSummary(BaseModel):
    name: str

    model_config = {"from_attributes": True}


class ClientSummary(BaseModel):
    name: str

    model_config = {"from_attributes": True}


class AppointmentResponse(BaseModel):
    id: int
    date: date
    time: time
    status: str
    client_id: int
    manicure_id: int
    service_id: int
    service: ServiceSummary
    client: ClientSummary

    model_config = {"from_attributes": True}