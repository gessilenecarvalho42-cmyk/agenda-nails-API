from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import Base, engine

from app.routers import (
    appointments,
    auth,
    clients,
    feedbacks,
    manicures,
    notifications,
    services,
    availability,
    availability_block,
)

# Cria as tabelas no banco de dados se não existirem
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Agenda Nails API",
    description=(
        "API REST para gerenciamento de clientes, manicures, serviços, "
        "agendamentos, disponibilidades, bloqueios, feedbacks "
        "e notificações do Agenda Nails."
    ),
    version="1.0.0",
    redirect_slashes=False,
    swagger_ui_parameters={
        "deepLinking": False
    },
)

# Origens autorizadas
origens_permitidas = [
    "https://agenda-nails-7hzo.vercel.app",
    "http://localhost:5173",
    "http://localhost:5174",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origens_permitidas,
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
    ],
)

# Inclusão dos roteadores
app.include_router(auth.router)
app.include_router(clients.router)
app.include_router(manicures.router)
app.include_router(services.router)
app.include_router(appointments.router)
app.include_router(feedbacks.router)
app.include_router(notifications.router)
app.include_router(availability.router)
app.include_router(availability_block.router)


@app.get("/")
def root():
    return {"message": "Agenda Nails API funcionando!"}


@app.get("/health")
def health():
    return {"status": "ok"}