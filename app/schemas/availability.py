from datetime import time
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class AvailabilityCreate(BaseModel):
    weekday: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    break_start: Optional[time] = None
    break_end: Optional[time] = None
    active: bool = True

    @model_validator(mode="after")
    def validar_horarios(self):
        if self.start_time >= self.end_time:
            raise ValueError(
                "O horário de início deve ser anterior ao término."
            )

        if (self.break_start is None) != (self.break_end is None):
            raise ValueError(
                "Informe o início e o fim do intervalo."
            )

        if self.break_start is not None:
            if not (
                self.start_time < self.break_start
                < self.break_end < self.end_time
            ):
                raise ValueError(
                    "O intervalo deve estar dentro do expediente."
                )

        return self


class AvailabilityUpdate(BaseModel):
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    break_start: Optional[time] = None
    break_end: Optional[time] = None
    active: Optional[bool] = None


class AvailabilityResponse(BaseModel):
    id: int
    manicure_id: int
    weekday: int
    start_time: time
    end_time: time
    break_start: Optional[time]
    break_end: Optional[time]
    active: bool

    model_config = {"from_attributes": True}