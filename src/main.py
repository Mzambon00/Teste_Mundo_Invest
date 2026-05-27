"""Entrypoint FastAPI — rotas, injeção de dependências e handlers de erro."""

from __future__ import annotations

import logging
import logging.config

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, field_validator
from sqlalchemy.orm import Session

from src.application.use_cases.criar_cliente_use_case import (
    CriarClienteInput,
    CriarClienteUseCase,
    EmailDuplicadoError,
)
from src.application.use_cases.processar_webhook_use_case import (
    ClienteNaoEncontradoError,
    ProcessarWebhookInput,
    ProcessarWebhookUseCase,
)
from src.config import get_settings
from src.domain.entities.cliente import ClienteJaProcessadoError
from src.infrastructure.database.connection import create_tables, get_db
from src.infrastructure.database.repositories_impl import (
    SQLAlchemyClienteRepository,
    SQLAlchemyEventoRepository,
)
from src.infrastructure.graphql.pipefy_adapter import PipefyAdapter

# ── Logging ──────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

# ── App ───────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Mundo Invest API",
    version=get_settings().app_version,
    description="API de gestão de clientes com integração ao Pipefy.",
)


@app.on_event("startup")
def startup() -> None:
    create_tables()
    logger.info("Mundo Invest API iniciada — versão %s", get_settings().app_version)


# ── Schemas de entrada ────────────────────────────────────────────────────────

class CriarClienteRequest(BaseModel):
    cliente_nome: str
    cliente_email: EmailStr
    tipo_solicitacao: str
    valor_patrimonio: float

    @field_validator("valor_patrimonio")
    @classmethod
    def patrimonio_nao_negativo(cls, v: float) -> float:
        if v < 0:
            raise ValueError("Patrimônio não pode ser negativo.")
        return v

    @field_validator("cliente_nome", "tipo_solicitacao")
    @classmethod
    def nao_vazio(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Campo não pode ser vazio.")
        return v


class WebhookPipefyRequest(BaseModel):
    event_id: str
    card_id: str
    cliente_email: EmailStr


# ── Factories de use case (injeção via FastAPI Depends) ───────────────────────

def _pipefy() -> PipefyAdapter:
    return PipefyAdapter()


def _criar_use_case(
    db: Session = Depends(get_db),
    pipefy: PipefyAdapter = Depends(_pipefy),
) -> CriarClienteUseCase:
    return CriarClienteUseCase(
        cliente_repo=SQLAlchemyClienteRepository(db),
        pipefy_service=pipefy,
    )


def _webhook_use_case(
    db: Session = Depends(get_db),
    pipefy: PipefyAdapter = Depends(_pipefy),
) -> ProcessarWebhookUseCase:
    return ProcessarWebhookUseCase(
        cliente_repo=SQLAlchemyClienteRepository(db),
        evento_repo=SQLAlchemyEventoRepository(db),
        pipefy_service=pipefy,
    )


# ── Rotas ─────────────────────────────────────────────────────────────────────

@app.post("/clientes", status_code=status.HTTP_201_CREATED)
def criar_cliente(
    body: CriarClienteRequest,
    use_case: CriarClienteUseCase = Depends(_criar_use_case),
) -> dict:  # type: ignore[type-arg]
    try:
        output = use_case.executar(
            CriarClienteInput(
                cliente_nome=body.cliente_nome,
                cliente_email=body.cliente_email,
                tipo_solicitacao=body.tipo_solicitacao,
                valor_patrimonio=body.valor_patrimonio,
            )
        )
    except EmailDuplicadoError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "id": output.id,
        "nome": output.nome,
        "email": output.email,
        "status": output.status,
        "prioridade": output.prioridade,
        "card_id": output.card_id,
    }


@app.post("/webhooks/pipefy/card-updated")
def webhook_pipefy(
    body: WebhookPipefyRequest,
    use_case: ProcessarWebhookUseCase = Depends(_webhook_use_case),
) -> dict:  # type: ignore[type-arg]
    try:
        output = use_case.executar(
            ProcessarWebhookInput(
                event_id=body.event_id,
                card_id=body.card_id,
                cliente_email=body.cliente_email,
            )
        )
    except ClienteNaoEncontradoError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ClienteJaProcessadoError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return {
        "status": output.status,
        "event_id": output.event_id,
        "card_id": output.card_id,
        **({"prioridade": output.prioridade, "cliente_nome": output.cliente_nome}
           if output.status == "processed" else {}),
    }


@app.get("/health")
def health() -> dict:  # type: ignore[type-arg]
    return {"status": "ok", "version": get_settings().app_version}


# ── Handler global de erros inesperados ───────────────────────────────────────

@app.exception_handler(Exception)
async def generic_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Erro inesperado em %s", request.url)
    return JSONResponse(
        status_code=500,
        content={"detail": "Erro interno do servidor."},
    )
