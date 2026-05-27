"""Implementações SQLAlchemy dos repositórios do domínio."""

from __future__ import annotations

from sqlalchemy.orm import Session

from src.domain.entities.cliente import Cliente
from src.domain.repositories.interfaces import ClienteRepository, EventoRepository
from src.domain.value_objects.email import Email
from src.domain.value_objects.prioridade import Prioridade
from src.infrastructure.database.models import ClienteModel, EventoModel


class SQLAlchemyClienteRepository(ClienteRepository):
    def __init__(self, db: Session) -> None:
        self._db = db

    def salvar(self, cliente: Cliente) -> Cliente:
        model = ClienteModel(
            nome=cliente.nome,
            email=str(cliente.email),
            tipo_solicitacao=cliente.tipo_solicitacao,
            valor_patrimonio=cliente.valor_patrimonio,
            status=cliente.status,
            prioridade=cliente.prioridade.value,
            card_id=cliente.card_id,
        )
        self._db.add(model)
        self._db.commit()
        self._db.refresh(model)
        cliente.id = model.id
        return cliente

    def buscar_por_email(self, email: str) -> Cliente | None:
        model = (
            self._db.query(ClienteModel)
            .filter(ClienteModel.email == email.strip().lower())
            .first()
        )
        return self._to_entity(model) if model else None

    def atualizar(self, cliente: Cliente) -> Cliente:
        model = self._db.query(ClienteModel).filter_by(id=cliente.id).first()
        if not model:
            raise LookupError(f"Cliente id={cliente.id} não encontrado para atualização.")
        model.status = cliente.status
        model.prioridade = cliente.prioridade.value
        model.card_id = cliente.card_id
        self._db.commit()
        self._db.refresh(model)
        return cliente

    @staticmethod
    def _to_entity(model: ClienteModel) -> Cliente:
        cliente = Cliente.__new__(Cliente)
        cliente.id = model.id
        cliente.nome = model.nome
        cliente.email = Email(model.email)
        cliente.tipo_solicitacao = model.tipo_solicitacao
        cliente.valor_patrimonio = model.valor_patrimonio
        cliente.status = model.status
        cliente.prioridade = Prioridade(model.prioridade)
        cliente.card_id = model.card_id
        return cliente


class SQLAlchemyEventoRepository(EventoRepository):
    def __init__(self, db: Session) -> None:
        self._db = db

    def evento_ja_processado(self, event_id: str) -> bool:
        return (
            self._db.query(EventoModel)
            .filter(EventoModel.event_id == event_id)
            .count()
            > 0
        )

    def registrar(self, event_id: str, card_id: str) -> None:
        self._db.add(EventoModel(event_id=event_id, card_id=card_id))
        self._db.commit()
