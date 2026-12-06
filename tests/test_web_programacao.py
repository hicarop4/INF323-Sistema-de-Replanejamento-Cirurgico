"""Programação: cirurgias canceladas e o horário original das adiadas aparecem riscados."""

from dataclasses import replace

from ccreplan.dados_exemplo import centro_de_exemplo
from ccreplan.persistencia import BancoDeDados
from ccreplan.web.app import create_app
from ccreplan.web.apresentacao import linhas_da_programacao
from tests.apoio_web import (
    AGORA,
    APLICAR_PRIMEIRA_OPCAO,
    AUSENCIA_DO_ANESTESISTA,
    DIA,
    texto,
)
from tests.construtor import Cenario


def aplicar(cliente, descricao, ocorrencia=AUSENCIA_DO_ANESTESISTA):
    cliente.post("/ocorrencias", data=ocorrencia)
    opcoes = cliente.application.extensions["clinica"].pendente[1]
    indice = next(i for i, o in enumerate(opcoes) if o.descricao == descricao)
    dados = {**APLICAR_PRIMEIRA_OPCAO, "opcao": str(indice)}
    return texto(cliente.post("/decisao", data=dados, follow_redirects=True))


def secao(pagina, inicio, fim):
    return " ".join(pagina.split(inicio)[1].split(fim)[0].split())


def linha_de(secao_do_dia, rotulo):
    antes, depois = secao_do_dia.split(rotulo, 1)
    return antes.rsplit("<div", 1)[1] + rotulo + depois.split("</div>", 1)[0]


def test_acao_cancelar_realoca_o_possivel_e_cancela_o_restante(tmp_path):
    cenario = Cenario()
    procedimento = cenario.procedimentos["colecistectomia"]
    cenario.com_procedimento(
        replace(procedimento, id="flexivel", salas_permitidas=frozenset({"S1", "S2"}))
    )
    cenario.com_procedimento(
        replace(procedimento, id="somente-s1", salas_permitidas=frozenset({"S1"}))
    )
    cenario.com_cirurgia("c1", "13:00", procedimento="flexivel")
    cenario.com_cirurgia(
        "c2", "15:00", procedimento="somente-s1", equipe=("cir2", "anest2", "enf2")
    )
    centro = cenario.construir()
    app = create_app(
        centro,
        relogio=lambda: AGORA,
        banco=BancoDeDados(tmp_path / "cancelamento.sqlite3"),
    )
    app.config["TESTING"] = True
    cliente = app.test_client()
    cancelar = {
        "tipo": "SALA_INDISPONIVEL",
        "recurso": "S1",
        "inicio": "2026-10-11T11:30",
        "fim": "2026-12-10T19:00",
        "acao": "cancelar",
    }

    aplicar(cliente, "Replanejar e cancelar as sem solução", cancelar)

    atualizado = cliente.application.extensions["clinica"].centro
    assert atualizado.cirurgia("c1").sala_id == "S2"
    assert atualizado.cirurgia("c1").situacao.name == "AGENDADA"
    assert atualizado.cirurgia("c2").situacao.name == "CANCELADA"
    linhas = linhas_da_programacao(atualizado, "S1", DIA)
    cancelada = next(linha for linha in linhas if linha.cirurgia.id == "c2")
    assert cancelada.riscada


def test_adiada_para_outro_dia_fica_riscada_no_horario_original(cliente):
    pagina = aplicar(cliente, "Adiar para outro dia")
    hoje = secao(pagina, "Hoje · 11/10/2026", "Amanhã")
    original = linha_de(hoje, "Artroplastia L.M.")
    assert 'class="riscada"' in original
    assert "13:00–15:00" in original
    assert "(adiada para 14/10 13:00)" in original


def test_adiada_no_mesmo_dia_mostra_o_original_riscado_e_o_novo_horario():
    centro = centro_de_exemplo(DIA)
    c6 = centro.cirurgia("c6")
    adiado = centro.com_cirurgia(c6.remarcada(c6.horario.deslocado(180)))
    linhas = linhas_da_programacao(adiado.com_adiamento("c6", c6.horario), "S2", DIA)
    artroplastia = [linha for linha in linhas if linha.cirurgia.id == "c6"]
    assert [(linha.horario, linha.riscada) for linha in artroplastia] == [
        ("13:00–15:00", True),
        ("16:00–18:00", False),
    ]
    assert artroplastia[0].situacao == "adiada para 16:00"


def test_mudar_so_de_sala_nao_deixa_horario_riscado(cliente):
    atraso = {
        **AUSENCIA_DO_ANESTESISTA,
        "tipo": "ATRASO_CIRURGIA",
        "recurso": "c5",
        "inicio": "2026-10-11T12:50",
        "fim": "2026-10-11T13:30",
    }
    pagina = aplicar(cliente, "Realocar em outra sala", atraso)
    assert 'class="riscada"' not in secao(pagina, "Hoje · 11/10/2026", "Amanhã")


def test_cirurgia_em_andamento_mostra_barra_de_progresso_e_tempo_restante(cliente):
    # Relógio dos testes às 11:30: a Herniorrafia P.F.O. (11:00-12:00) está na metade.
    hoje = secao(texto(cliente.get("/")), "Hoje · 11/10/2026", "Amanhã")
    em_andamento = linha_de(hoje, "Herniorrafia P.F.O.")
    assert 'role="progressbar"' in em_andamento
    assert 'aria-valuenow="50"' in em_andamento
    assert "faltam 30 min" in em_andamento


def test_cirurgias_fora_de_andamento_nao_tem_barra_de_progresso(cliente):
    hoje = secao(texto(cliente.get("/")), "Hoje · 11/10/2026", "Amanhã")
    assert 'role="progressbar"' not in linha_de(hoje, "Colecistectomia M.A.A.")  # concluída
    amanha = secao(texto(cliente.get("/")), "Amanhã · 12/10/2026", "Depois de amanhã")
    assert 'role="progressbar"' not in amanha
