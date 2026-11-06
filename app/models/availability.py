from sqlalchemy import (
    Column,
    Integer,
    Time,
    Boolean,
    ForeignKey,
    UniqueConstraint
)
from sqlalchemy.orm import relationship

from app.database import Base


class Availability(Base):
    __tablename__ = "tb_disponibilidade"

    __table_args__ = (
        UniqueConstraint(
            "manicure_id",
            "weekday",
            name="uq_disponibilidade_manicure_dia"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    manicure_id = Column(
        Integer,
        ForeignKey("tb_manicure.id"),
        nullable=False
    )

    # 0 = segunda-feira; 6 = domingo
    weekday = Column(Integer, nullable=False)

    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)

    break_start = Column(Time, nullable=True)
    break_end = Column(Time, nullable=True)

    active = Column(Boolean, default=True, nullable=False)

    manicure = relationship(
        "Manicure",
        back_populates="availabilities"
    )