from sqlalchemy import (
    Column,
    Integer,
    String,
    Date,
    Time,
    Boolean,
    ForeignKey
)
from sqlalchemy.orm import relationship

from app.database import Base


class AvailabilityBlock(Base):
    __tablename__ = "tb_bloqueio_agenda"

    id = Column(Integer, primary_key=True, index=True)

    manicure_id = Column(
        Integer,
        ForeignKey("tb_manicure.id"),
        nullable=False
    )

    date = Column(Date, nullable=False)

    # Se os horários forem nulos, o dia inteiro ficará bloqueado.
    start_time = Column(Time, nullable=True)
    end_time = Column(Time, nullable=True)

    reason = Column(
        String(200),
        nullable=True
    )

    active = Column(
        Boolean,
        default=True,
        nullable=False
    )

    manicure = relationship(
        "Manicure",
        back_populates="availability_blocks"
    )