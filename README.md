# CC·Replan · Replanejamento da programação cirúrgica

Trabalho da disciplina INF 323 Engenharia de Software II (UFV), Grupo 4: Hícaro Vitor, Gabriel Moreira e
Yasmim Chassin.

Este repositório implementa **um módulo** do sistema de gestão e replanejamento de centro cirúrgico: o
caso de uso **Replanejar programação**. Quando acontece um imprevisto (falta de
profissional, sala ou instrumento indisponível, paciente indisponível ou atraso de cirurgia), o sistema:

1. identifica as cirurgias afetadas.
2. gera opções de realocação válidas, ordenadas pelo impacto: tempo de sala perdido, pacientes afetados e
   restrições no limite.
3. deixa o funcionário escolher uma opção ou rejeitar todas, com justificativa obrigatória.
4. registra a decisão de forma imutável para auditoria.

Os cadastros são de uma clínica simulada no plano Básico (3 salas). A programação do dia e o registro de
auditoria são salvos em SQLite.

## Como rodar

Requer Python 3.11 ou mais novo.

```bash
python -m venv .venv
source .venv/bin/activate          # no Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
flask --app ccreplan.web.app:create_app run
```

Depois abra http://localhost:5000. Exemplo: registre "Ausência de profissional" para o Dr. Paulo Mendes
hoje, das 11:30 às 13:30, e veja as opções para a Artroplastia das 13:00. Passe o mouse sobre uma
cirurgia da programação para ver o nome completo do paciente e a equipe.

O catálogo inclui oito procedimentos demonstrativos: sem especialidade específica, com especialidade
exata, com alternativas (uma especialidade ou outra), com mais de um especialista e com mais de um
profissional da mesma especialidade. Os perfis e requisitos adicionados são exemplos fictícios de
software, não orientações clínicas. O validador aplica os requisitos configurados ao gerar opções de
replanejamento.

A tela mostra a programação dos próximos 3 dias (hoje, amanhã e depois de amanhã), e o replanejamento
funciona para qualquer um deles. A situação de cada cirurgia segue o relógio do computador: já terminou,
concluída; está acontecendo, em andamento; ainda vai acontecer, agendada.

## Onde os dados ficam

Num arquivo SQLite em `instance/ccreplan.sqlite3` (ou no caminho da variável `CCREPLAN_BANCO`), criado na
primeira execução:

- `cirurgias`, `indisponibilidades` e `adiamentos`: a programação atual, gravada a cada decisão (os
  adiamentos guardam o horário original, que aparece riscado na tela, assim como as canceladas);
- `decisoes`: o registro de auditoria, com ocorrência, opções geradas, opção adotada, responsável,
  justificativa, data e hora. Gatilhos do banco impedem alterar ou excluir decisões.

Se o banco não tiver a programação que começa hoje, a de exemplo é montada e a auditoria é mantida. Para
começar do zero (ou recarregar os dados de exemplo depois de atualizar o código), apague o arquivo.

## Testes e verificações

```bash
pytest --cov=ccreplan        # testes unitários
ruff check ccreplan tests    # classes grandes, métodos longos e muitos parâmetros
pylint ccreplan tests        # código duplicado
```

## Pipeline de CI/CD (Fase 5)

O GitHub Actions (`.github/workflows/ci-cd.yml`) roda a cada commit, em qualquer branch:

1. **Testes unitários** com `pytest`.
2. **Detecção de code smells:** o ruff procura Classe Grande (`PLR0904`), Método Longo (`PLR0915`
   e `C901`) e Método com Muitos Parâmetros (`PLR0913`); o pylint procura Código Duplicado
   (`R0801`), que o ruff não detecta. Os limites estão no `pyproject.toml`.
3. **Uma issue por ocorrência**, com o rótulo `code-smell` (`scripts/issues_de_smells.py`). Uma
   issue que já está aberta não é repetida. Se uma issue for fechada (`Closes #42`) e o smell
   continuar no código, o próximo commit abre uma issue nova.
4. **Deploy no Render** quando os testes passam (no `main`, ou à mão pela aba Actions). O pipeline
   chama o deploy hook do Render e espera a rota `/saude` responder com o commit testado.

### Configurar o Render (uma vez)

1. Crie uma conta em render.com (pode entrar com o GitHub) e vá em **New > Web Service**,
   escolhendo este repositório e a branch `main`.
2. Runtime **Python 3**, plano **Free** e:
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn "ccreplan.web.app:create_app()" --workers 1 --threads 4 --bind 0.0.0.0:$PORT`
3. Em **Environment**, adicione `TZ` = `America/Sao_Paulo` e `CCREPLAN_SECRET` (use "Generate").
4. Em **Settings**: Auto-Deploy **Off** (quem faz o deploy é o pipeline, só depois dos testes) e
   Health Check Path `/saude`.
5. Copie o **Deploy Hook** (Settings) e a URL do serviço (`https://....onrender.com`).
6. No GitHub, em **Settings > Secrets and variables > Actions**: crie o secret
   `RENDER_DEPLOY_HOOK_URL` com o deploy hook e, na aba Variables, a variável `URL_PRODUCAO` com a
   URL do serviço.

Uma só instância (`--workers 1`) porque a ocorrência pendente fica na memória do processo. No plano
gratuito o disco é temporário: o banco SQLite volta aos dados de exemplo a cada deploy ou reinício.
## Processo usado (Fase 3)

Este módulo é o **Sprint 1** do processo customizado (Scrum + XP + RUP + MPS.BR nível G):

## Estrutura

```
ccreplan/
  dominio/          intervalo de tempo, entidades e regras de validação.
  replanejamento/   ocorrências, geração de opções, decisão e auditoria.
  web/              telas em Flask
  dados_exemplo.py  programação simulada da Clínica São Lucas
tests/              testes unitários e construtor de cenários
scripts/            script do pipeline que cria as issues de code smells
.github/workflows/  pipeline de CI/CD
docs/               artefatos do Sprint 1 e medidas contra code smells
```
## Declaração de Uso de IA

A ferramenta Claude Code auxiliou na geração de código e documentação.

