"""Interfaces (portas) de repositório — o domínio depende só destas abstrações."""

from __future__ import annotations

from abc import ABC, abstractmethod

from src.domain.entities.cliente import Cliente


class ClienteRepository(ABC):
    @abstractmethod
    def salvar(self, cliente: Cliente) -> Cliente:
        ...

    @abstractmethod
    def buscar_por_email(self, email: str) -> Cliente | None:
        ...

    @abstractmethod
    def atualizar(self, cliente: Cliente) -> Cliente:
        ...


class EventoRepository(ABC):
    @abstractmethod
    def evento_ja_processado(self, event_id: str) -> bool:
        ...

    @abstractmethod
    def registrar(self, event_id: str, card_id: str) -> None:
        ...


class PipefyService(ABC):
    @abstractmethod
    def criar_card(self, cliente: Cliente) -> str:
        """Cria card no Pipefy e retorna o card_id."""
        ...

    @abstractmethod
    def atualizar_card(self, card_id: str, status: str, prioridade: str) -> None:
        ...
