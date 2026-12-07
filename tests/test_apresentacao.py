"""Textos mostrados nas telas."""

import pytest

from ccreplan.web.apresentacao import duracao, progresso
from tests.apoio_web import AUSENCIA_DO_ANESTESISTA, texto
from tests.construtor import Cenario, hora


@pytest.mark.parametrize(
    ("minutos", "esperado"),
    [
        (0, "0 min"),
        (45, "45 min"),
        (60, "1 h"),
        (90, "1 h 30 min"),
        (930, "15 h 30 min"),
        (1440, "1 dia"),
        (1470, "1 dia 30 min"),
        (1500, "1 dia 1 h"),
        (3000, "2 dias 2 h"),
        (3031, "2 dias 2 h 31 min"),
    ],
)
def test_duracao_em_dias_horas_e_minutos_sem_unidades_zeradas(minutos, esperado):
    assert duracao(minutos) == esperado


def test_tempo_de_sala_afetado_aparece_formatado(cliente):
    resposta = cliente.post(
        "/ocorrencias", data=AUSENCIA_DO_ANESTESISTA, follow_redirects=True
    )
    pagina = texto(resposta)
    substituir, adiar_120_min = "<strong>0 min</strong>", "<strong>2 h</strong>"
    assert f"Tempo de sala afetado: {substituir}" in pagina
    assert f"Tempo de sala afetado: {adiar_120_min}" in pagina


@pytest.mark.parametrize(
    ("agora", "percentual", "restante"),
    [("08:00", 0, "1 h"), ("08:30", 50, "30 min"), ("08:45", 75, "15 min")],
)
def test_progresso_da_cirurgia_em_andamento(agora, percentual, restante):
    cirurgia = (
        Cenario().com_cirurgia("c1", "08:00").construir().cirurgia("c1")
    )  # 08:00-09:00
    andamento = progresso(cirurgia, hora(agora))
    assert (andamento.percentual, andamento.restante) == (percentual, restante)


@pytest.mark.parametrize("agora", ["07:59", "09:00", "10:00"])
def test_sem_progresso_fora_do_horario_da_cirurgia(agora):
    cirurgia = Cenario().com_cirurgia("c1", "08:00").construir().cirurgia("c1")
    assert progresso(cirurgia, hora(agora)) is None
