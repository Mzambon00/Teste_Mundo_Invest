"""Use case: processar webhook do Pipefy com garantia de idempotência."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from src.domain.entities.cliente import ClienteJaProcessadoError
from src.domain.repositories.interfaces import (
    ClienteRepository,
    EventoRepository,
    PipefyService,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProcessarWebhookInput:
    event_id: str
    card_id: str
    cliente_email: str


@dataclass(frozen=True)
class ProcessarWebhookOutput:
    status: str
    event_id: str
    card_id: str
    prioridade: str | None = None
    cliente_nome: str | None = None


class ClienteNaoEncontradoError(LookupError):
    """Levantado quando o cliente referenciado no webhook não existe."""


class ProcessarWebhookUseCase:
    def __init__(
        self,
        cliente_repo: ClienteRepository,
        evento_repo: EventoRepository,
        pipefy_service: PipefyService,
    ) -> None:
        self._clientes = cliente_repo
        self._eventos = evento_repo
        self._pipefy = pipefy_service

    def executar(self, dados: ProcessarWebhookInput) -> ProcessarWebhookOutput:
        logger.info("Webhook recebido: event_id=%s", dados.event_id)

        # 1. Idempotência
        if self._eventos.evento_ja_processado(dados.event_id):
            logger.info("Evento %s já processado — ignorando.", dados.event_id)
            return ProcessarWebhookOutput(
                status="already_processed",
                event_id=dados.event_id,
                card_id=dados.card_id,
            )

        # 2. Buscar cliente
        cliente = self._clientes.buscar_por_email(dados.cliente_email)
        if not cliente:
            raise ClienteNaoEncontradoError(
                f"Cliente com e-mail '{dados.cliente_email}' não encontrado."
            )

        # 3. Processar entidade (regra de negócio no domínio)
        try:
            cliente.processar()
        except ClienteJaProcessadoError:
            logger.warning(
                "Tentativa de reprocessar cliente %s.",
                dados.cliente_email,
            )
            raise

        # 4. Persistir estado atualizado
        self._clientes.atualizar(cliente)

        # 5. Atualizar card no Pipefy
        try:
            self._pipefy.atualizar_card(
                card_id=dados.card_id,
                status=cliente.status,
                prioridade=cliente.prioridade.value,
            )
        except Exception:
            logger.exception(
                "Falha ao atualizar card %s no Pipefy.", dados.card_id
            )

        # 6. Registrar evento para idempotência futura
        self._eventos.registrar(dados.event_id, dados.card_id)

        return ProcessarWebhookOutput(
            status="processed",
            event_id=dados.event_id,
            card_id=dados.card_id,
            prioridade=cliente.prioridade.value,
            cliente_nome=cliente.nome,
        )
