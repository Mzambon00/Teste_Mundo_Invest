"""Testes de integração dos endpoints FastAPI."""

import pytest
from fastapi.testclient import TestClient


CLIENTE_BASE = {
    "cliente_nome": "João Silva",
    "cliente_email": "joao@empresa.com",
    "tipo_solicitacao": "Renda Fixa",
    "valor_patrimonio": 250000.0,
}


# ── POST /clientes ────────────────────────────────────────────────────────────

class TestCriarCliente:
    def test_cria_com_sucesso(self, client: TestClient) -> None:
        resp = client.post("/clientes", json=CLIENTE_BASE)
        assert resp.status_code == 201
        data = resp.json()
        assert data["email"] == "joao@empresa.com"
        assert data["prioridade"] == "prioridade_alta"
        assert data["status"] == "Aguardando Análise"
        assert data["id"] is not None

    def test_email_duplicado_retorna_422(self, client: TestClient) -> None:
        client.post("/clientes", json=CLIENTE_BASE)
        resp = client.post("/clientes", json=CLIENTE_BASE)
        assert resp.status_code == 422
        assert "já cadastrado" in resp.json()["detail"]

    def test_email_invalido_retorna_422(self, client: TestClient) -> None:
        body = {**CLIENTE_BASE, "cliente_email": "nao-e-email"}
        resp = client.post("/clientes", json=body)
        assert resp.status_code == 422

    def test_patrimonio_negativo_retorna_422(self, client: TestClient) -> None:
        body = {**CLIENTE_BASE, "valor_patrimonio": -1}
        resp = client.post("/clientes", json=body)
        assert resp.status_code == 422

    def test_nome_vazio_retorna_422(self, client: TestClient) -> None:
        body = {**CLIENTE_BASE, "cliente_nome": "   "}
        resp = client.post("/clientes", json=body)
        assert resp.status_code == 422

    def test_prioridade_normal_para_patrimonio_baixo(self, client: TestClient) -> None:
        body = {**CLIENTE_BASE, "cliente_email": "outro@x.com", "valor_patrimonio": 50_000}
        resp = client.post("/clientes", json=body)
        assert resp.status_code == 201
        assert resp.json()["prioridade"] == "prioridade_normal"


# ── POST /webhooks/pipefy/card-updated ────────────────────────────────────────

class TestWebhookPipefy:
    def _criar_cliente(self, client: TestClient, email: str = "joao@empresa.com") -> dict:  # type: ignore[type-arg]
        body = {**CLIENTE_BASE, "cliente_email": email}
        return client.post("/clientes", json=body).json()

    def test_processa_com_sucesso(self, client: TestClient) -> None:
        criado = self._criar_cliente(client)
        payload = {
            "event_id": "evt_001",
            "card_id": criado["card_id"],
            "cliente_email": "joao@empresa.com",
        }
        resp = client.post("/webhooks/pipefy/card-updated", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "processed"
        assert data["prioridade"] == "prioridade_alta"

    def test_idempotencia_retorna_already_processed(self, client: TestClient) -> None:
        criado = self._criar_cliente(client)
        payload = {
            "event_id": "evt_002",
            "card_id": criado["card_id"],
            "cliente_email": "joao@empresa.com",
        }
        client.post("/webhooks/pipefy/card-updated", json=payload)
        resp = client.post("/webhooks/pipefy/card-updated", json=payload)
        assert resp.status_code == 200
        assert resp.json()["status"] == "already_processed"

    def test_cliente_inexistente_retorna_404(self, client: TestClient) -> None:
        payload = {
            "event_id": "evt_003",
            "card_id": "card_x",
            "cliente_email": "naoexiste@x.com",
        }
        resp = client.post("/webhooks/pipefy/card-updated", json=payload)
        assert resp.status_code == 404


# ── GET /health ────────────────────────────────────────────────────────────────

def test_health(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
