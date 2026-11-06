from datetime import date, time
from typing import Optional

from pydantic import BaseModel, model_validator


class AvailabilityBlockCreate(BaseModel):
    date: date
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    reason: Optional[str] = None
    active: bool = True

    @model_validator(mode="after")
    def validar_horarios(self):
        if (self.start_time is None) != (self.end_time is None):
            raise ValueError(
                "Informe o horário inicial e final do bloqueio."
            )

        if (
            self.start_time is not None
            and self.start_time >= self.end_time
        ):
            raise ValueError(
                "O início do bloqueio deve ser anterior ao término."
            )

        return self


class AvailabilityBlockResponse(BaseModel):
    id: int
    manicure_id: int
    date: date
    start_time: Optional[time]
    end_time: Optional[time]
    reason: Optional[str]
    active: bool

    model_config = {"from_attributes": True}