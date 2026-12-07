"""Pipeline de CI/CD: relatórios do ruff e do pylint viram uma issue por ocorrência de smell."""

from scripts.issues_de_smells import (
    Contexto,
    ocorrencias_do_pylint,
    ocorrencias_do_ruff,
    publicar,
)

CONTEXTO = Contexto("https://github.com", "grupo4/ccreplan", "abc123", "99")

DUPLICADO = (
    "Similar lines in 2 files\n"
    "==tests.test_b:[10:16]\n"
    "==tests.test_a:[20:26]\n"
    "    cenario = Cenario()\n"
    "    cenario.com_cirurgia('c1')\n"
)


def relatorio_ruff(tmp_path, codigo, linha_do_def="def teste_enorme():"):
    arquivo = tmp_path / "tests" / "test_x.py"
    arquivo.parent.mkdir()
    arquivo.write_text(f"import os\n\n\n{linha_do_def}\n    pass\n", encoding="utf-8")
    return [
        {
            "code": codigo,
            "filename": str(arquivo),
            "location": {"row": 4, "column": 5},
            "message": "Too many statements (22 > 20)",
        }
    ]


def test_metodo_longo_do_ruff_vira_ocorrencia_com_nome_da_funcao(tmp_path):
    (ocorrencia,) = ocorrencias_do_ruff(relatorio_ruff(tmp_path, "PLR0915"), tmp_path)
    assert ocorrencia.smell == "Método Longo"
    assert ocorrencia.titulo == "[Método Longo] tests/test_x.py::teste_enorme (PLR0915)"
    assert (ocorrencia.arquivo, ocorrencia.linha) == ("tests/test_x.py", 4)


def test_cada_regra_do_ruff_corresponde_a_um_smell(tmp_path):
    assert ocorrencias_do_ruff(relatorio_ruff(tmp_path, "PLR0913"), tmp_path)[
        0
    ].smell == ("Método com Muitos Parâmetros")


def test_classe_grande_usa_o_nome_da_classe(tmp_path):
    relatorio = relatorio_ruff(tmp_path, "PLR0904", "class CentroCirurgico:")
    (ocorrencia,) = ocorrencias_do_ruff(relatorio, tmp_path)
    assert (
        ocorrencia.titulo
        == "[Classe Grande] tests/test_x.py::CentroCirurgico (PLR0904)"
    )


def test_regras_fora_dos_smells_escolhidos_sao_ignoradas(tmp_path):
    assert ocorrencias_do_ruff(relatorio_ruff(tmp_path, "E501"), tmp_path) == []


def test_codigo_duplicado_do_pylint_agrupa_por_par_de_arquivos():
    mensagem = {"message-id": "R0801", "message": DUPLICADO, "path": "tests/test_c.py"}
    outra = {"message-id": "R0801", "message": DUPLICADO.replace("[10:16]", "[40:46]")}
    (ocorrencia,) = ocorrencias_do_pylint([mensagem, outra, {"message-id": "C0301"}])
    assert (
        ocorrencia.titulo
        == "[Código Duplicado] tests/test_a.py e tests/test_b.py (R0801)"
    )
    assert ocorrencia.arquivo == "tests/test_a.py"
    assert ocorrencia.linha == 21
    assert "cenario.com_cirurgia('c1')" in ocorrencia.detalhe
    assert "tests/test_b.py:41-46" in ocorrencia.detalhe


def test_corpo_da_issue_explica_o_smell_e_aponta_o_codigo(tmp_path):
    (ocorrencia,) = ocorrencias_do_ruff(relatorio_ruff(tmp_path, "PLR0915"), tmp_path)
    corpo = ocorrencia.corpo(CONTEXTO)
    assert "https://github.com/grupo4/ccreplan/blob/abc123/tests/test_x.py#L4" in corpo
    assert "https://github.com/grupo4/ccreplan/actions/runs/99" in corpo
    assert "Too many statements (22 > 20)" in corpo
    assert "Closes #" in corpo


class GitHubFalso:
    def __init__(self, abertas=()):
        self.abertas = set(abertas)
        self.criadas = []
        self.rotulo_criado = False

    def titulos_abertos(self):
        return self.abertas

    def garantir_rotulo(self):
        self.rotulo_criado = True

    def criar_issue(self, titulo, corpo):
        self.criadas.append(titulo)


def test_cria_uma_issue_por_ocorrencia_nova(tmp_path):
    ocorrencias = ocorrencias_do_ruff(relatorio_ruff(tmp_path, "PLR0915"), tmp_path)
    ocorrencias += ocorrencias_do_pylint(
        [{"message-id": "R0801", "message": DUPLICADO}]
    )
    github = GitHubFalso()
    publicar(ocorrencias, github, CONTEXTO)
    assert github.rotulo_criado
    assert len(github.criadas) == 2


def test_nao_repete_issue_que_ja_esta_aberta(tmp_path):
    ocorrencias = ocorrencias_do_ruff(relatorio_ruff(tmp_path, "PLR0915"), tmp_path)
    github = GitHubFalso(abertas={ocorrencias[0].titulo})
    assert publicar(ocorrencias * 2, github, CONTEXTO) == []
    assert github.criadas == []


def test_smell_que_continua_depois_da_issue_fechada_ganha_issue_nova(tmp_path):
    """Fechar a issue com 'Closes #N' sem remover o smell faz o pipeline abrir outra."""
    ocorrencias = ocorrencias_do_ruff(relatorio_ruff(tmp_path, "PLR0915"), tmp_path)
    github = GitHubFalso(abertas=set())  # a issue anterior foi fechada
    publicar(ocorrencias, github, CONTEXTO)
    assert github.criadas == [ocorrencias[0].titulo]
