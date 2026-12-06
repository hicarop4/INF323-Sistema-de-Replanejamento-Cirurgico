"""Rota usada pelo pipeline para confirmar que a versão nova está em produção."""


def test_saude_informa_que_o_sistema_esta_no_ar(cliente):
    resposta = cliente.get("/saude")
    assert resposta.status_code == 200
    assert resposta.get_json() == {"status": "ok", "versao": "local"}


def test_saude_informa_o_commit_que_o_render_colocou_no_ar(cliente, monkeypatch):
    monkeypatch.setenv("RENDER_GIT_COMMIT", "abc123")
    assert cliente.get("/saude").get_json()["versao"] == "abc123"
