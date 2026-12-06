"""Gerar opções de replanejamento."""

from dataclasses import replace
from datetime import timedelta

from ccreplan.dominio.modelos import (
    Funcao,
    RequisitoEspecialidade,
    Situacao,
    TipoRecurso,
)
from ccreplan.dominio.regras import Validador
from ccreplan.dominio.tempo import Intervalo
from ccreplan.replanejamento.ocorrencias import Ocorrencia, TipoOcorrencia, analisar
from ccreplan.replanejamento.opcoes import (
    PLANOS_CANCELAMENTO,
    Impacto,
    Movimento,
    Plano,
    SubstituirProfissional,
    gerar_opcoes,
)
from tests.construtor import Cenario, hora, intervalo

OUTRA_EQUIPE = ("cir2", "anest2", "enf2")
DIA_TODO = intervalo("07:00", "19:00")


def analise_de_atraso():
    """A cirurgia anterior atrasa e a seguinte precisa mudar."""
    cenario = (
        Cenario()
        .com_cirurgia("c1", "08:00")
        .com_cirurgia("c2", "09:30", equipe=OUTRA_EQUIPE)
    )
    atraso = Ocorrencia(
        TipoOcorrencia.ATRASO_CIRURGIA, "c1", intervalo("09:00", "09:20")
    )
    return analisar(atraso, cenario.construir())


def por_descricao(opcoes, descricao):
    return next(opcao for opcao in opcoes if opcao.descricao == descricao)


def test_opcoes_ordenadas_do_menor_para_o_maior_impacto():
    opcoes = gerar_opcoes(analise_de_atraso(), maximo=None)
    assert [o.descricao for o in opcoes] == [
        "Realocar em outra sala",
        "Mudar de sala e adiar no mesmo dia",
        "Adiar no mesmo dia",
        "Mudar de sala e adiar para outro dia",
        "Adiar para outro dia",
    ]
    assert [o.impacto.capacidade_perdida_agenda_original_min for o in opcoes] == [
        0,
        10,
        20,
        60,
        60,
    ]


def test_adiar_no_mesmo_dia_respeita_a_higienizacao_e_mostra_a_restricao_no_limite():
    adiar = por_descricao(gerar_opcoes(analise_de_atraso()), "Adiar no mesmo dia")
    (movimento,) = adiar.movimentos
    assert movimento.nova.horario == intervalo("09:50", "10:50")
    assert movimento.nova.sala_id == "S1"
    assert adiar.impacto.cirurgias_com_agenda_alterada == 1
    assert "limpeza da Sala 01" in adiar.impacto.restricoes_no_limite


def test_todas_as_opcoes_geradas_sao_validas():
    analise = analise_de_atraso()
    validador = Validador()
    for opcao in gerar_opcoes(analise):
        depois = opcao.aplicar_em(analise.centro)
        assert all(validador.e_valida(c, depois) for c in depois.agendadas()), (
            opcao.descricao
        )


def test_opcoes_repetidas_aparecem_uma_vez_so():
    opcoes = gerar_opcoes(analise_de_atraso())
    assert len({o.movimentos for o in opcoes}) == len(opcoes)


def test_ordenacao_usa_a_prioridade_de_cada_metrica_na_ordem_definida():
    impactos = [
        Impacto(1, 0, ()),
        Impacto(0, 10, ()),
        Impacto(0, 2, ("limite", "outro limite")),
        Impacto(0, 2, ("limite",)),
        Impacto(0, 2, ()),
    ]

    ordenados = sorted(impactos, key=lambda impacto: impacto.chave())

    assert ordenados == [
        impactos[4],
        impactos[3],
        impactos[2],
        impactos[1],
        impactos[0],
    ]


def test_adiamento_em_datas_distintas_perde_a_duracao_na_agenda_original():
    centro = Cenario().com_cirurgia("c1", "08:00").construir()
    original = centro.cirurgia("c1")
    dois_dias = Movimento(
        original,
        original.remarcada(horario=original.horario.deslocado(2 * 24 * 60)),
    )
    tres_dias = Movimento(
        original,
        original.remarcada(horario=original.horario.deslocado(3 * 24 * 60)),
    )

    assert dois_dias.capacidade_perdida_agenda_original_min == 60
    assert tres_dias.capacidade_perdida_agenda_original_min == 60


def test_substituir_profissional_e_a_opcao_de_menor_impacto_na_ausencia():
    cenario = Cenario().com_cirurgia("c1", "08:00")
    ausencia = Ocorrencia(
        TipoOcorrencia.AUSENCIA_PROFISSIONAL, "anest1", intervalo("07:00", "12:00")
    )
    melhor = gerar_opcoes(analisar(ausencia, cenario.construir()))[0]
    assert melhor.descricao == "Substituir profissional"
    assert melhor.impacto.capacidade_perdida_agenda_original_min == 0
    assert melhor.impacto.cirurgias_com_agenda_alterada == 0
    assert melhor.movimentos[0].nova.equipe == {"cir1", "anest2", "enf1"}


def test_substituicao_considera_especialista_exigido_pelo_procedimento():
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
    cenario.com_especialidade("cir1", "cirurgia geral")
    cenario.com_especialidade("cir2", "neurocirurgia")
    cenario.com_cirurgia("c1")
    centro = cenario.construir()

    substituida = SubstituirProfissional().propor(
        centro.cirurgia("c1"), centro, Validador()
    )

    assert substituida is not None
    assert substituida.equipe == {"cir2", "anest1", "enf1"}


def test_agenda_alterada_conta_cada_cirurgia_remarcada():
    cenario = Cenario().com_cirurgia("c1", "08:00").com_cirurgia("c2", "10:00")
    sala = Ocorrencia(TipoOcorrencia.SALA_INDISPONIVEL, "S1", DIA_TODO)
    realocar = por_descricao(
        gerar_opcoes(analisar(sala, cenario.construir())), "Realocar em outra sala"
    )
    assert realocar.impacto.cirurgias_com_agenda_alterada == 2
    assert {m.nova.sala_id for m in realocar.movimentos} == {"S2"}


def test_mudar_de_sala_e_adiar_juntos_quando_separados_nao_resolvem():
    cenario = Cenario()
    procedimento = cenario.procedimentos["colecistectomia"]
    cenario.com_procedimento(
        replace(procedimento, salas_permitidas=frozenset({"S1", "S2"}))
    )
    cenario.com_cirurgia("c1", "08:00")
    cenario.com_cirurgia("c2", "08:00", sala="S2", equipe=OUTRA_EQUIPE)
    sala = Ocorrencia(TipoOcorrencia.SALA_INDISPONIVEL, "S1", DIA_TODO)

    opcoes = gerar_opcoes(analisar(sala, cenario.construir()))
    descricoes = {opcao.descricao for opcao in opcoes}
    assert "Realocar em outra sala" not in descricoes
    assert "Adiar no mesmo dia" not in descricoes
    combinada = por_descricao(opcoes, "Mudar de sala e adiar no mesmo dia")
    movimento = combinada.movimentos[0]

    assert movimento.nova.sala_id == "S2"
    assert movimento.nova.horario == intervalo("09:30", "10:30")


def analise_s1_fechada_e_s2_livre_so_amanha():
    """S1 fecha por 60 dias e S2 está ocupada hoje: a cirurgia só cabe na S2, amanhã."""
    cenario = Cenario()
    procedimento = cenario.procedimentos["colecistectomia"]
    cenario.com_procedimento(
        replace(procedimento, salas_permitidas=frozenset({"S1", "S2"}))
    )
    cenario.com_cirurgia("c1", "08:00")
    cenario.indisponivel(TipoRecurso.SALA, "S2", DIA_TODO)
    sala_s1_indisponivel = Intervalo(hora("07:00"), hora("19:00") + timedelta(days=60))
    ocorrencia = Ocorrencia(
        TipoOcorrencia.SALA_INDISPONIVEL, "S1", sala_s1_indisponivel
    )
    return analisar(ocorrencia, cenario.construir())


AMANHA_AS_8 = intervalo("08:00", "09:00").deslocado(24 * 60)


def test_mudar_de_sala_e_adiar_para_outro_dia_juntos():
    opcoes = gerar_opcoes(analise_s1_fechada_e_s2_livre_so_amanha())
    descricoes = {opcao.descricao for opcao in opcoes}
    assert "Realocar em outra sala" not in descricoes
    assert "Adiar para outro dia" not in descricoes

    (movimento,) = por_descricao(opcoes, "Mudar de sala e adiar para outro dia").movimentos
    assert (movimento.nova.sala_id, movimento.nova.horario) == ("S2", AMANHA_AS_8)


def test_cancelamento_replaneja_o_que_tem_solucao_mudando_de_sala_e_dia():
    analise = analise_s1_fechada_e_s2_livre_so_amanha()
    cancelamento = gerar_opcoes(analise, planos=PLANOS_CANCELAMENTO)

    mista = por_descricao(cancelamento, "Replanejar e cancelar as sem solução")
    (movimento,) = mista.movimentos
    assert (movimento.nova.sala_id, movimento.nova.horario) == ("S2", AMANHA_AS_8)
    assert movimento.nova.situacao is Situacao.AGENDADA


def test_troca_de_sala_para_cirurgia_em_horario_ocupado_exige_adiamento():
    cenario = Cenario()
    procedimento = cenario.procedimentos["colecistectomia"]
    cenario.com_procedimento(
        replace(procedimento, salas_permitidas=frozenset({"S1", "S2"}))
    )
    cenario.com_cirurgia("c1", "08:00").com_cirurgia(
        "c2", "08:00", sala="S2", equipe=OUTRA_EQUIPE
    )
    sala = Ocorrencia(TipoOcorrencia.SALA_INDISPONIVEL, "S1", DIA_TODO)
    opcoes = gerar_opcoes(analisar(sala, cenario.construir()))
    assert [o.descricao for o in opcoes] == [
        "Mudar de sala e adiar para outro dia",
        "Substituir, realocar ou adiar (até outro dia)",
        "Mudar de sala e adiar no mesmo dia",
    ]


# Sala indisponível o dia todo e não há outra permitida. Testar o último caso do Plano modificado.
def test_plano_combinado_adia_para_outro_dia_como_ultimo_recurso():
    cenario = Cenario().com_cirurgia("c1", "08:00")
    procedimento = cenario.procedimentos["colecistectomia"]
    cenario.com_procedimento(replace(procedimento, salas_permitidas=frozenset({"S1"})))
    sala = Ocorrencia(TipoOcorrencia.SALA_INDISPONIVEL, "S1", DIA_TODO)

    opcoes = gerar_opcoes(analisar(sala, cenario.construir()))
    combinada = por_descricao(opcoes, "Substituir, realocar ou adiar (até outro dia)")
    movimento = combinada.movimentos[0]

    assert movimento.nova.sala_id == "S1"
    assert movimento.nova.horario.inicio == hora("08:00") + timedelta(days=1)


def test_adiar_para_outro_dia_sugere_o_dia_seguinte_no_mesmo_horario_e_sala():
    adiar = por_descricao(
        gerar_opcoes(analise_de_atraso(), maximo=None), "Adiar para outro dia"
    )
    nova = adiar.movimentos[0].nova
    assert nova.horario == intervalo("09:30", "10:30").deslocado(24 * 60)
    assert nova.sala_id == "S1"
    assert nova.situacao is Situacao.AGENDADA
    assert adiar.impacto.capacidade_perdida_agenda_original_min == 60


def test_adiar_para_outro_dia_pula_os_dias_em_que_o_recurso_continua_indisponivel():
    cenario = Cenario().com_cirurgia("c1", "08:00")
    tres_dias = Intervalo(hora("07:00"), hora("19:00") + timedelta(days=2))
    sala = Ocorrencia(TipoOcorrencia.SALA_INDISPONIVEL, "S1", tres_dias)
    adiar = por_descricao(
        gerar_opcoes(analisar(sala, cenario.construir()), maximo=None),
        "Adiar para outro dia",
    )
    assert adiar.movimentos[0].nova.horario.inicio == hora("08:00") + timedelta(days=3)


def test_acao_cancelar_usa_o_plano_misto():
    opcoes = gerar_opcoes(analise_de_atraso(), planos=PLANOS_CANCELAMENTO)
    assert [opcao.descricao for opcao in opcoes] == [
        "Replanejar e cancelar as sem solução"
    ]


def test_plano_misto_cancela_apenas_as_cirurgias_sem_solucao():
    cenario = Cenario()
    procedimento = cenario.procedimentos["colecistectomia"]
    cenario.com_procedimento(
        replace(procedimento, id="flexivel", salas_permitidas=frozenset({"S1", "S2"}))
    )
    cenario.com_procedimento(
        replace(procedimento, id="somente-s1", salas_permitidas=frozenset({"S1"}))
    )
    cenario.com_cirurgia("c1", "08:00", procedimento="flexivel")
    cenario.com_cirurgia("c2", "10:00", procedimento="somente-s1", equipe=OUTRA_EQUIPE)
    cenario.com_cirurgia("c3", "12:00", sala="S2", procedimento="flexivel")
    indisponibilidade = Intervalo(hora("07:00"), hora("19:00") + timedelta(days=60))
    ocorrencia = Ocorrencia(TipoOcorrencia.SALA_INDISPONIVEL, "S1", indisponibilidade)
    analise = analisar(ocorrencia, cenario.construir())

    opcoes = gerar_opcoes(analise, planos=PLANOS_CANCELAMENTO)
    mista = por_descricao(opcoes, "Replanejar e cancelar as sem solução")
    depois = mista.aplicar_em(analise.centro)

    assert depois.cirurgia("c1").sala_id == "S2"
    assert depois.cirurgia("c1").situacao is Situacao.AGENDADA
    assert depois.cirurgia("c2").situacao is Situacao.CANCELADA
    assert depois.cirurgia("c3") == analise.centro.cirurgia("c3")
    assert mista.impacto.cirurgias_com_agenda_alterada == 2


def test_sem_cirurgias_afetadas_nao_ha_opcoes():
    cenario = Cenario().com_cirurgia("c1", "08:00")
    ausencia = Ocorrencia(TipoOcorrencia.AUSENCIA_PROFISSIONAL, "anest2", DIA_TODO)
    assert gerar_opcoes(analisar(ausencia, cenario.construir())) == []


class MoverParaSalaOcupada:
    """Estratégia falsa que ignora as regras, para provar que o plano não confia nela."""

    def propor(self, cirurgia, centro, validador):
        return cirurgia.remarcada(sala_id="S2")


def test_plano_descarta_proposta_que_quebra_outra_cirurgia():
    cenario = Cenario().com_cirurgia("c1", "08:00")
    cenario.com_cirurgia("c2", "08:00", sala="S2", equipe=OUTRA_EQUIPE)
    sala = Ocorrencia(TipoOcorrencia.SALA_INDISPONIVEL, "S1", DIA_TODO)
    plano = Plano("Teste", (MoverParaSalaOcupada(),))
    assert plano.gerar(analisar(sala, cenario.construir()), Validador()) is None


def test_substituto_precisa_ter_a_mesma_especialidade():
    cenario = (
        Cenario()
        .com_especialidade("cir1", "ortopedia")
        .com_especialidade("cir2", "obstetrícia")
    )
    cenario.com_cirurgia("c1", "08:00")
    ausencia = Ocorrencia(
        TipoOcorrencia.AUSENCIA_PROFISSIONAL, "cir1", intervalo("07:00", "12:00")
    )
    opcoes = gerar_opcoes(analisar(ausencia, cenario.construir()))
    assert "Substituir profissional" not in [o.descricao for o in opcoes]


def test_adiar_guarda_o_horario_original_e_mudar_de_sala_nao():
    analise = analise_de_atraso()
    opcoes = gerar_opcoes(analise, maximo=None)

    def original_depois_de(descricao):
        return (
            por_descricao(opcoes, descricao)
            .aplicar_em(analise.centro)
            .horario_original("c2")
        )

    assert original_depois_de("Adiar no mesmo dia") == intervalo("09:30", "10:30")
    assert original_depois_de("Adiar para outro dia") == intervalo("09:30", "10:30")
    assert original_depois_de("Realocar em outra sala") is None


def test_gera_no_maximo_as_3_melhores_opcoes():
    cenario = Cenario().com_cirurgia("c1", "08:00").com_cirurgia("c2", "10:00")
    sala = Ocorrencia(TipoOcorrencia.SALA_INDISPONIVEL, "S1", DIA_TODO)
    analise = analisar(sala, cenario.construir())
    todas = gerar_opcoes(analise, maximo=None)
    melhores = gerar_opcoes(analise)
    assert len(todas) > 3
    assert melhores == todas[:3]
