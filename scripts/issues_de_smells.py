"""Transforma os relatórios do ruff e do pylint em issues do GitHub, uma por ocorrência de smell.

Uso no pipeline:  python scripts/issues_de_smells.py ruff.json pylint.json

Smells detectados (Valente, Engenharia de Software Moderna, cap. 9):
- Classe Grande ................. ruff PLR0904 (muitos métodos públicos)
- Método Longo .................. ruff PLR0915 (muitos comandos) e C901 (complexidade)
- Método com Muitos Parâmetros .. ruff PLR0913
- Código Duplicado .............. pylint R0801 (o ruff não tem esse detector)

Uma issue só é criada se não houver outra aberta com o mesmo título. Assim os commits seguintes
não repetem issues, mas se uma issue for fechada (ex.: "Closes #42") e o smell continuar no código,
o próximo commit abre uma issue nova para ele.
"""

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROTULO = "code-smell"
SMELLS = {
    "PLR0904": "Classe Grande",
    "PLR0915": "Método Longo",
    "C901": "Método Longo",
    "PLR0913": "Método com Muitos Parâmetros",
    "R0801": "Código Duplicado",
}
COMO_RESOLVER = {
    "Classe Grande": "Divida a classe por responsabilidade (Extrair Classe).",
    "Método Longo": "Quebre o método em métodos menores com nomes claros (Extrair Método).",
    "Método com Muitos Parâmetros": "Agrupe os parâmetros num objeto (Introduzir Objeto de Parâmetro).",
    "Código Duplicado": "Mova o trecho repetido para uma função ou fixture compartilhada.",
}
TRECHO_DUPLICADO = re.compile(r"==([\w.]+):\[(\d+):(\d+)\]")


@dataclass(frozen=True)
class Contexto:
    """De onde veio a análise: usado para os links da issue."""

    servidor: str
    repositorio: str
    commit: str
    execucao: str

    @classmethod
    def do_ambiente(cls) -> "Contexto":
        ambiente = os.environ
        return cls(
            ambiente.get("GITHUB_SERVER_URL", "https://github.com"),
            ambiente.get("GITHUB_REPOSITORY", "local/local"),
            ambiente.get("GITHUB_SHA", "local"),
            ambiente.get("GITHUB_RUN_ID", "0"),
        )

    @property
    def url(self) -> str:
        return f"{self.servidor}/{self.repositorio}"


@dataclass(frozen=True)
class Ocorrencia:
    regra: str
    arquivo: str
    linha: int
    alvo: str
    detalhe: str

    @property
    def smell(self) -> str:
        return SMELLS[self.regra]

    @property
    def titulo(self) -> str:
        return f"[{self.smell}] {self.alvo} ({self.regra})"

    def corpo(self, contexto: Contexto) -> str:
        codigo = f"{contexto.url}/blob/{contexto.commit}/{self.arquivo}#L{self.linha}"
        execucao = f"{contexto.url}/actions/runs/{contexto.execucao}"
        return (
            f"**Smell:** {self.smell}  \n"
            f"**Onde:** [{self.arquivo}:{self.linha}]({codigo})  \n"
            f"**Regra:** `{self.regra}`\n\n"
            f"```\n{self.detalhe}\n```\n\n"
            f"**Como resolver:** {COMO_RESOLVER[self.smell]}\n\n"
            "Ao refatorar, cite esta issue no commit (ex.: `Closes #<número>`). Se o smell "
            "continuar no código, o pipeline abre uma issue nova no próximo commit.\n\n"
            f"_Criada automaticamente pelo pipeline de CI/CD ([execução]({execucao}))._"
        )


def _nome_definido(caminho: Path, linha: int) -> str:
    texto = caminho.read_text(encoding="utf-8").splitlines()[linha - 1]
    definicao = re.search(r"(?:def|class)\s+(\w+)", texto)
    return definicao.group(1) if definicao else f"linha {linha}"


def ocorrencias_do_ruff(relatorio: list[dict], raiz: Path) -> list[Ocorrencia]:
    ocorrencias = []
    for item in relatorio:
        if item["code"] not in SMELLS:
            continue
        caminho = Path(item["filename"])
        arquivo = Path(os.path.relpath(caminho, raiz)).as_posix()
        linha = item["location"]["row"]
        alvo = f"{arquivo}::{_nome_definido(caminho, linha)}"
        ocorrencias.append(Ocorrencia(item["code"], arquivo, linha, alvo, item["message"]))
    return ocorrencias


def _arquivo_do_modulo(modulo: str) -> str:
    return modulo.replace(".", "/") + ".py"


def _trechos(mensagem: str) -> list[tuple[str, int, int]]:
    return sorted(
        (_arquivo_do_modulo(modulo), int(inicio) + 1, int(fim))
        for modulo, inicio, fim in TRECHO_DUPLICADO.findall(mensagem)
    )


def ocorrencias_do_pylint(relatorio: list[dict]) -> list[Ocorrencia]:
    """Junta as duplicações por par de arquivos: uma ocorrência para cada par."""
    por_par: dict[tuple[str, ...], list[str]] = {}
    inicio_do_par: dict[tuple[str, ...], int] = {}
    for item in relatorio:
        if item.get("message-id") != "R0801":
            continue
        trechos = _trechos(item["message"])
        par = tuple(arquivo for arquivo, _, _ in trechos)
        locais = ", ".join(f"{arquivo}:{inicio}-{fim}" for arquivo, inicio, fim in trechos)
        codigo = item["message"].split("\n", 3)[-1]
        por_par.setdefault(par, []).append(f"{locais}\n{codigo}")
        inicio_do_par.setdefault(par, trechos[0][1])
    return [
        Ocorrencia("R0801", par[0], inicio_do_par[par], " e ".join(par), "\n\n".join(textos))
        for par, textos in por_par.items()
    ]


def publicar(ocorrencias: list[Ocorrencia], github, contexto: Contexto) -> list[Ocorrencia]:
    """Cria as issues que ainda não estão abertas e devolve as ocorrências publicadas."""
    abertas = set(github.titulos_abertos())
    novas = list({o.titulo: o for o in ocorrencias if o.titulo not in abertas}.values())
    if novas:
        github.garantir_rotulo()
    for ocorrencia in novas:
        github.criar_issue(ocorrencia.titulo, ocorrencia.corpo(contexto))
    return novas


class GitHubCli:
    """Fala com o GitHub pelo `gh`, que já vem instalado nos runners do GitHub Actions."""

    def _gh(self, *argumentos: str) -> str:
        return subprocess.run(
            ["gh", *argumentos], check=True, capture_output=True, text=True
        ).stdout

    def titulos_abertos(self) -> set[str]:
        saida = self._gh(
            "issue", "list", "--label", ROTULO, "--state", "open", "--limit", "500",
            "--json", "title",
        )  # fmt: skip
        return {issue["title"] for issue in json.loads(saida)}

    def garantir_rotulo(self) -> None:
        self._gh("label", "create", ROTULO, "--color", "B60205", "--force",
                 "--description", "Criada pelo pipeline de CI/CD")  # fmt: skip

    def criar_issue(self, titulo: str, corpo: str) -> None:
        print(self._gh("issue", "create", "--title", titulo, "--body", corpo, "--label", ROTULO))


def _ler_json(caminho: str) -> list[dict]:
    texto = Path(caminho).read_text(encoding="utf-8").strip()
    return json.loads(texto) if texto else []


def _resumo(ocorrencias: list[Ocorrencia], novas: list[Ocorrencia]) -> str:
    linhas = ["## Code smells", "", f"{len(ocorrencias)} ocorrência(s), {len(novas)} issue(s) nova(s).", ""]
    linhas += ["| Smell | Onde | Regra |", "|---|---|---|"]
    linhas += [f"| {o.smell} | `{o.alvo}` | {o.regra} |" for o in ocorrencias]
    return "\n".join(linhas) + "\n"


def main(argumentos: list[str]) -> None:
    ruff, pylint = argumentos
    ocorrencias = ocorrencias_do_ruff(_ler_json(ruff), Path.cwd())
    ocorrencias += ocorrencias_do_pylint(_ler_json(pylint))
    novas = publicar(ocorrencias, GitHubCli(), Contexto.do_ambiente())
    resumo = _resumo(ocorrencias, novas)
    print(resumo)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as arquivo:
            arquivo.write(resumo)


if __name__ == "__main__":
    main(sys.argv[1:])
