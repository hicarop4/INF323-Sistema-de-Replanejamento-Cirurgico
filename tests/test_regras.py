"""Regras de validação do agendamento, reaproveitadas pelo replanejamento ."""

from dataclasses import replace
from datetime import time, timedelta

import pytest

from ccreplan.dados_exemplo import cadastros_de_exemplo
from ccreplan.dominio.modelos import (
    Funcao,
    RequisitoEspecialidade,
    Situacao,
    TipoRecurso,
    Turno,
)
from ccreplan.dominio.regras import (
    RegraConflitoDeHorario,
    RegraEquipe,
    RegraEspecialidadeProcedimento,
    RegraHigienizacao,
    RegraInstrumentos,
    RegraPaciente,
    RegraSala,
    Validador,
)
from ccreplan.dominio.tempo import Intervalo
from tests.construtor import Cenario, hora, intervalo


def verificar(regra, cenario, cid="c1"):
    centro = cenario.construir()
    return regra.verificar(centro.cirurgia(cid), centro)


def test_cirurgia_completa_e_valida_em_todas_as_regras():
    centro = Cenario().com_cirurgia("c1").construir()
    resultado = Validador().verificar(centro.cirurgia("c1"), centro)
    assert resultado.valida
    assert resultado.violacoes == ()


def test_falta_de_profissional_exigido_pelo_procedimento():
    resultado = verificar(
        RegraEquipe(), Cenario().com_cirurgia("c1", equipe=("cir1", "enf1"))
    )
    assert not resultado.valida
    assert "Falta anestesista na equipe" in resultado.violacoes


@pytest.mark.parametrize(
    ("alternativas", "quantidade", "mensagem"),
    [
        (((Funcao.CIRURGIAO, "ortopedia"),), 0, "quantidade de especialistas"),
        (((Funcao.CIRURGIAO, "ortopedia"),), -1, "quantidade de especialistas"),
        (((Funcao.CIRURGIAO, ""),), 1, "especialidade exigida não pode ser vazia"),
        (((Funcao.CIRURGIAO, "   "),), 1, "especialidade exigida não pode ser vazia"),
        ((), 1, "ao menos uma alternativa"),
        (
            (
                (Funcao.CIRURGIAO, "ortopedia"),
                (Funcao.CIRURGIAO, " ORTOPEDIA "),
            ),
            1,
            "não pode repetir uma alternativa",
        ),
    ],
)
def test_procedimento_rejeita_requisito_de_especialidade_invalido(
    alternativas, quantidade, mensagem
):
    with pytest.raises(ValueError, match=mensagem):
        RequisitoEspecialidade(
            alternativas=alternativas,
            quantidade=quantidade,
        )


def test_catalogo_exemplo_inclui_caso_sem_especialidade_alternativas_e_equipes_mistas():
    procedimentos = {
        procedimento.id: procedimento
        for procedimento in cadastros_de_exemplo().procedimentos
    }

    assert procedimentos["exemplo_sem_especialidade"].especialidades_exigidas == ()
    alternativa = procedimentos["exemplo_ortopedia_ou_neurocirurgia"]
    assert alternativa.especialidades_exigidas[0].alternativas == (
        (Funcao.CIRURGIAO, "ortopedia"),
        (Funcao.CIRURGIAO, "neurocirurgia"),
    )
    assert len(procedimentos["exemplo_dois_urologistas"].especialidades_exigidas) == 1
    assert len(procedimentos["exemplo_geral_e_vascular"].especialidades_exigidas) == 2


def test_procedimento_rejeita_perfil_repetido_em_requisitos_separados():
    procedimento = Cenario().procedimentos["colecistectomia"]
    requisito = RequisitoEspecialidade(((Funcao.CIRURGIAO, "ortopedia"),))

    with pytest.raises(ValueError, match="não pode aparecer em mais de uma exigência"):
        replace(procedimento, especialidades_exigidas=(requisito, requisito))


def test_especialista_exigido_pelo_procedimento_atende_a_regra():
    cenario = Cenario()
    procedimento = cenario.procedimentos["colecistectomia"]
    cenario.com_procedimento(
        replace(
            procedimento,
            especialidades_exigidas=(
                RequisitoEspecialidade(((Funcao.CIRURGIAO, "ortopedia"),)),
            ),
        )
    )
    cenario.com_especialidade("cir1", "Ortopedia")
    cenario.com_cirurgia("c1")

    assert verificar(RegraEspecialidadeProcedimento(), cenario).valida


def test_profissional_da_funcao_correta_mas_especialidade_errada_e_rejeitado():
    cenario = Cenario()
    procedimento = cenario.procedimentos["colecistectomia"]
    cenario.com_procedimento(
        replace(
            procedimento,
            especialidades_exigidas=(
                RequisitoEspecialidade(((Funcao.CIRURGIAO, "ortopedia"),)),
            ),
        )
    )
    cenario.com_especialidade("cir1", "cirurgia geral")
    cenario.com_cirurgia("c1")

    resultado = verificar(RegraEspecialidadeProcedimento(), cenario)
    assert not resultado.valida
    assert resultado.violacoes == (
        (
            "É exigido 1 profissional com um destes perfis: cirurgião com "
            "especialidade em ortopedia; a equipe tem 0"
        ),
    )
    centro = cenario.construir()
    assert not Validador().e_valida(centro.cirurgia("c1"), centro)


def test_requisito_com_alternativas_aceita_qualquer_uma_delas():
    cenario = Cenario()
    procedimento = cenario.procedimentos["colecistectomia"]
    cenario.com_procedimento(
        replace(
            procedimento,
            especialidades_exigidas=(
                RequisitoEspecialidade(
                    (
                        (Funcao.CIRURGIAO, "ortopedia"),
                        (Funcao.CIRURGIAO, "neurocirurgia"),
                    )
                ),
            ),
        )
    )
    cenario.com_especialidade("cir1", "neurocirurgia")
    cenario.com_cirurgia("c1")

    assert verificar(RegraEspecialidadeProcedimento(), cenario).valida


def test_requisitos_de_especialidades_distintas_sao_cumulativos():
    cenario = Cenario()
    procedimento = cenario.procedimentos["colecistectomia"]
    cenario.com_procedimento(
        replace(
            procedimento,
            equipe_minima=((Funcao.CIRURGIAO, 2), *procedimento.equipe_minima[1:]),
            especialidades_exigidas=(
                RequisitoEspecialidade(((Funcao.CIRURGIAO, "cirurgia geral"),)),
                RequisitoEspecialidade(((Funcao.CIRURGIAO, "ortopedia"),)),
            ),
        )
    )
    cenario.com_especialidade("cir1", "cirurgia geral")
    cenario.com_especialidade("cir2", "ortopedia")
    cenario.com_cirurgia("c1", equipe=("cir1", "cir2", "anest1", "enf1"))

    assert verificar(RegraEspecialidadeProcedimento(), cenario).valida


def test_requisito_de_quantidade_exige_dois_profissionais_da_especialidade():
    cenario = Cenario()
    procedimento = cenario.procedimentos["colecistectomia"]
    cenario.com_procedimento(
        replace(
            procedimento,
            especialidades_exigidas=(
                RequisitoEspecialidade(((Funcao.CIRURGIAO, "urologia"),), quantidade=2),
            ),
        )
    )
    cenario.com_especialidade("cir1", "urologia")
    cenario.com_especialidade("cir2", "urologia")
    cenario.com_cirurgia("c1", equipe=("cir1", "cir2", "anest1", "enf1"))

    assert verificar(RegraEspecialidadeProcedimento(), cenario).valida


def test_requisito_de_quantidade_rejeita_equipe_com_apenas_um_especialista():
    cenario = Cenario()
    procedimento = cenario.procedimentos["colecistectomia"]
    cenario.com_procedimento(
        replace(
            procedimento,
            especialidades_exigidas=(
                RequisitoEspecialidade(((Funcao.CIRURGIAO, "urologia"),), quantidade=2),
            ),
        )
    )
    cenario.com_especialidade("cir1", "urologia")
    cenario.com_cirurgia("c1")

    resultado = verificar(RegraEspecialidadeProcedimento(), cenario)
    assert not resultado.valida
    assert "a equipe tem 1" in resultado.violacoes[0]


def test_profissional_fora_do_turno():
    cenario = (
        Cenario().com_turno("anest1", "07:00", "08:30").com_cirurgia("c1", "08:00")
    )
    assert (
        "Dr. Paulo Mendes fora do turno" in verificar(RegraEquipe(), cenario).violacoes
    )


def test_profissional_com_ausencia_registrada():
    cenario = Cenario().com_cirurgia("c1", "08:00")
    cenario.indisponivel(
        TipoRecurso.PROFISSIONAL, "anest1", intervalo("08:30", "10:00")
    )
    assert (
        "Dr. Paulo Mendes indisponível" in verificar(RegraEquipe(), cenario).violacoes
    )


def test_turno_terminando_junto_com_a_cirurgia_e_restricao_no_limite():
    cenario = (
        Cenario().com_turno("anest1", "07:00", "09:00").com_cirurgia("c1", "08:00")
    )
    resultado = verificar(RegraEquipe(), cenario)
    assert resultado.valida
    assert "turno de Dr. Paulo Mendes" in resultado.limites


def test_sala_ocupada_no_mesmo_intervalo():
    cenario = Cenario().com_cirurgia("c0", "07:30", equipe=("cir2", "anest2", "enf2"))
    cenario.com_cirurgia("c1", "08:00")
    assert "Sala 01 ocupada" in verificar(RegraConflitoDeHorario(), cenario).violacoes


def test_profissional_em_duas_cirurgias_ao_mesmo_tempo():
    cenario = (
        Cenario().com_cirurgia("c0", "08:30", sala="S2").com_cirurgia("c1", "08:00")
    )
    resultado = verificar(RegraConflitoDeHorario(), cenario)
    assert "Dra. Helena Rocha já está em outra cirurgia" in resultado.violacoes


def test_paciente_em_duas_cirurgias_ao_mesmo_tempo():
    cenario = Cenario().com_cirurgia(
        "c0", "08:30", sala="S2", paciente="p1", equipe=("cir2", "anest2", "enf2")
    )
    cenario.com_cirurgia("c1", "08:00", paciente="p1")
    assert (
        "Paciente P1 já está em outra cirurgia"
        in verificar(RegraConflitoDeHorario(), cenario).violacoes
    )


def test_cirurgia_cancelada_nao_ocupa_recursos():
    cenario = (
        Cenario()
        .com_cirurgia("c0", "08:00", situacao=Situacao.CANCELADA)
        .com_cirurgia("c1", "08:00")
    )
    assert verificar(RegraConflitoDeHorario(), cenario).valida


# Sala permitida pelo procedimento e não bloqueada; paciente disponível.
def test_sala_nao_permitida_para_o_procedimento():
    cenario = Cenario().com_cirurgia("c1", sala="S9")
    assert (
        "Procedimento não pode ser feito na sala S9"
        in verificar(RegraSala(), cenario).violacoes
    )


def test_sala_bloqueada():
    cenario = Cenario().com_cirurgia("c1", "08:00")
    cenario.indisponivel(TipoRecurso.SALA, "S1", intervalo("08:30", "10:30"))
    assert "Sala 01 indisponível" in verificar(RegraSala(), cenario).violacoes


def test_paciente_indisponivel():
    cenario = Cenario().com_cirurgia("c1", "08:00", paciente="p1")
    cenario.indisponivel(TipoRecurso.PACIENTE, "p1", intervalo("07:00", "08:30"))
    assert "Paciente P1 indisponível" in verificar(RegraPaciente(), cenario).violacoes


# NF10.3 Instrumentos
def test_instrumentos_insuficientes_somando_cirurgias_simultaneas():
    cenario = Cenario().com_estoque("pinca", 3)
    cenario.com_cirurgia("c0", "08:00", sala="S2", equipe=("cir2", "anest2", "enf2"))
    cenario.com_cirurgia("c1", "08:30")
    assert (
        "Pinça Kelly insuficiente" in verificar(RegraInstrumentos(), cenario).violacoes
    )


def test_instrumento_indisponivel_reduz_o_estoque():
    cenario = Cenario().com_cirurgia("c1", "08:00")
    cenario.indisponivel(
        TipoRecurso.INSTRUMENTO, "pinca", intervalo("07:00", "12:00"), quantidade=3
    )
    assert (
        "Pinça Kelly insuficiente" in verificar(RegraInstrumentos(), cenario).violacoes
    )


def test_estoque_exato_e_restricao_no_limite():
    resultado = verificar(
        RegraInstrumentos(), Cenario().com_estoque("pinca", 2).com_cirurgia("c1")
    )
    assert resultado.valida
    assert "Pinça Kelly no limite" in resultado.limites


def test_cirurgia_comeca_antes_do_fim_da_higienizacao_anterior():
    cenario = Cenario().com_cirurgia("c0", "07:00", equipe=("cir2", "anest2", "enf2"))
    cenario.com_cirurgia("c1", "08:15")
    assert (
        "Higienização da Sala 01 não cumprida"
        in verificar(RegraHigienizacao(), cenario).violacoes
    )


def test_cirurgia_atrapalha_a_higienizacao_antes_da_proxima():
    cenario = Cenario().com_cirurgia("c2", "09:15", equipe=("cir2", "anest2", "enf2"))
    cenario.com_cirurgia("c1", "08:00")
    assert (
        "Higienização da Sala 01 não cumprida"
        in verificar(RegraHigienizacao(), cenario).violacoes
    )


def test_higienizacao_com_tempo_exato_e_restricao_no_limite():
    cenario = Cenario().com_cirurgia("c0", "07:00", equipe=("cir2", "anest2", "enf2"))
    cenario.com_cirurgia("c1", "08:30")
    resultado = verificar(RegraHigienizacao(), cenario)
    assert resultado.valida
    assert "limpeza da Sala 01" in resultado.limites


# Turno diário: vale para qualquer dia, o que permite adiar cirurgias para outra data
def test_turno_vale_para_qualquer_dia():
    turno = Turno(time(7), time(19))
    amanha = intervalo("08:00", "09:00").deslocado(24 * 60)
    assert turno.cobre(amanha)
    assert not turno.cobre(intervalo("18:00", "19:30"))


def test_turno_nao_cobre_cirurgia_que_atravessa_a_meia_noite():
    noite = Intervalo(hora("23:00"), hora("23:00") + timedelta(hours=2))
    assert not Turno(time(0), time(23, 59)).cobre(noite)
