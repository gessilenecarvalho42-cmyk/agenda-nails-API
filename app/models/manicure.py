from sqlalchemy import Column, Integer, String, Boolean
from sqlalchemy.orm import relationship

from app.database import Base


class Manicure(Base):
    __tablename__ = "tb_manicure"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(
        String(100),
        nullable=False
    )

    phone = Column(
        String(20),
        nullable=False
    )

    address = Column(
        String(150),
        nullable=True
    )

    description = Column(
        String(500),
        nullable=True
    )

    active = Column(
        Boolean,
        default=True,
        nullable=False
    )

    appointments = relationship(
        "Appointment",
        back_populates="manicure"
    )

    availabilities = relationship(
        "Availability",
        back_populates="manicure",
        cascade="all, delete-orphan"
    )

    availability_blocks = relationship(
        "AvailabilityBlock",
        back_populates="manicure",
        cascade="all, delete-orphan"
    )

    user = relationship(
        "User",
        back_populates="manicure",
        uselist=False
    )