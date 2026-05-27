"""Entidade Cliente — núcleo do domínio, sem dependências externas."""

from __future__ import annotations

from dataclasses import dataclass, field

from src.domain.value_objects.email import Email
from src.domain.value_objects.prioridade import Prioridade


class ClienteJaProcessadoError(Exception):
    """Levantado ao tentar processar um cliente que já foi processado."""


@dataclass
class Cliente:
    """Representa um cliente no sistema Mundo Invest."""

    nome: str
    email: Email
    tipo_solicitacao: str
    valor_patrimonio: float
    prioridade: Prioridade = field(init=False)
    status: str = field(default="Aguardando Análise")
    id: int | None = field(default=None)
    card_id: str | None = field(default=None)

    def __post_init__(self) -> None:
        self._validar()
        self.prioridade = Prioridade.calcular(self.valor_patrimonio)

    # ── validações internas ───────────────────────────────────────────────────

    def _validar(self) -> None:
        if not self.nome.strip():
            raise ValueError("Nome não pode ser vazio.")
        if not self.tipo_solicitacao.strip():
            raise ValueError("Tipo de solicitação não pode ser vazio.")
        if self.valor_patrimonio < 0:
            raise ValueError("Patrimônio não pode ser negativo.")

    # ── comportamentos de domínio ─────────────────────────────────────────────

    def processar(self) -> None:
        """Marca o cliente como processado. Levanta erro se já processado."""
        if self.status == "Processado":
            raise ClienteJaProcessadoError(
                f"Cliente '{self.email}' já foi processado."
            )
        self.status = "Processado"
        self.prioridade = Prioridade.calcular(self.valor_patrimonio)

    @property
    def esta_processado(self) -> bool:
        return self.status == "Processado"
