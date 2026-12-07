"""Textos curtos sobre cirurgias da programação."""


def resumo_da_cirurgia(paciente, procedimento, sala, inicio, fim, cirurgiao):
    return f"{inicio}-{fim} {sala}: {procedimento} de {paciente} com {cirurgiao}"


def aviso_de_atraso(paciente, procedimento, sala, inicio, atraso, motivo, responsavel):
    return (
        f"{procedimento} de {paciente} ({sala}, {inicio}) atrasou {atraso} min: "
        f"{motivo}. Responsável: {responsavel}"
    )

