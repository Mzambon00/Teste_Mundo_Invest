"""Use case: criar cliente, calcular prioridade, persistir e abrir card."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from src.domain.entities.cliente import Cliente
from src.domain.repositories.interfaces import (
    ClienteRepository,
    PipefyService,
)
from src.domain.value_objects.email import Email, EmailInvalidoError

logger = logging.getLogger(__name__)


class EmailDuplicadoError(ValueError):
    """Levantado quando o e-mail já existe no banco de dados."""


@dataclass(frozen=True)
class CriarClienteInput:
    cliente_nome: str
    cliente_email: str
    tipo_solicitacao: str
    valor_patrimonio: float


@dataclass(frozen=True)
class CriarClienteOutput:
    id: int
    nome: str
    email: str
    status: str
    prioridade: str
    card_id: str


class CriarClienteUseCase:
    def __init__(
        self,
        cliente_repo: ClienteRepository,
        pipefy_service: PipefyService,
    ) -> None:
        self._repo = cliente_repo
        self._pipefy = pipefy_service

    def executar(self, dados: CriarClienteInput) -> CriarClienteOutput:
        logger.info("Criando cliente: %s", dados.cliente_email)

        # 1. Validar e construir value object de email
        try:
            email = Email(dados.cliente_email)
        except EmailInvalidoError as exc:
            raise ValueError(str(exc)) from exc

        # 2. Verificar duplicidade
        if self._repo.buscar_por_email(str(email)):
            raise EmailDuplicadoError(
                f"E-mail '{email}' já cadastrado."
            )

        # 3. Construir entidade — prioridade calculada no __post_init__
        cliente = Cliente(
            nome=dados.cliente_nome,
            email=email,
            tipo_solicitacao=dados.tipo_solicitacao,
            valor_patrimonio=dados.valor_patrimonio,
        )

        # 4. Persistir
        cliente = self._repo.salvar(cliente)

        # 5. Criar card no Pipefy (falha isolada: não desfaz o cadastro)
        try:
            card_id = self._pipefy.criar_card(cliente)
            cliente.card_id = card_id
            self._repo.atualizar(cliente)
        except Exception:
            logger.exception(
                "Falha ao criar card no Pipefy para %s — cliente salvo sem card_id.",
                email,
            )
            card_id = ""

        assert cliente.id is not None  # garantia de tipagem
        logger.info("Cliente %s criado com id=%d", email, cliente.id)

        return CriarClienteOutput(
            id=cliente.id,
            nome=cliente.nome,
            email=str(cliente.email),
            status=cliente.status,
            prioridade=cliente.prioridade.value,
            card_id=card_id,
        )
