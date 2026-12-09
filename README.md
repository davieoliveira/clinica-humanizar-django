# Clínica Humanizar — Django

Sistema web de gestão de clínica com perfis de administrador, recepcionista, médico e paciente.

## Requisitos
- Python 3.12
- MariaDB/MySQL (por exemplo, pelo XAMPP)
- Dependências de `requirements.txt`

## Instalação no Windows (PowerShell)
```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Configure o MariaDB e crie/importe o banco `projeto_integrador` usando `projeto_integrador.sql`.
Os models de negócio usam `managed = False`: as tabelas legadas são administradas pelo SQL existente, não pelas migrações Django.

Por padrão, a conexão local usa `projeto_integrador`, usuário `root`, senha vazia e `127.0.0.1:3306`.
As configurações podem ser sobrescritas por variáveis de ambiente: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` e `DB_PORT`. Consulte `.env.example` como referência. O arquivo é apenas um modelo; o Django não carrega `.env` automaticamente.

Em produção, defina uma chave secreta forte, use `DJANGO_DEBUG=False`, configure hosts permitidos e uma senha segura para o banco.

## Executar
```powershell
python manage.py check
python manage.py runserver
```
Acesse `http://127.0.0.1:8000/`.

## Testes automatizados
Os testes de caixa-branca estão em `clinica/tests.py`, `clinica/test_views_caixa_branca.py`, `usuarios/test_decorators_caixa_branca.py`, `usuarios/test_forms_caixa_branca.py` e `usuarios/test_views_caixa_branca.py`. Eles usam `SimpleTestCase`, `RequestFactory` e mocks para isolar regras, permissões e views sem inserir nem alterar registros no MariaDB de desenvolvimento.
```powershell
python manage.py test
```

## Cobertura C0 e C1
```powershell
coverage run --branch manage.py test
coverage report -m
coverage json -o coverage.json
coverage html
```
Abra `htmlcov/index.html` no navegador. C0 representa cobertura de instruções/linhas; C1 representa cobertura dos desvios (branches). O parâmetro `--branch` habilita a medição C1.

## Observações
- Não remova `managed = False` sem planejar a migração completa das tabelas legadas (`tbusuario`, `tbespecialidade`, `tbconsulta`).
- O cadastro de paciente pela recepção agora exige uma sessão de recepcionista.
- O login continua usando a autenticação por sessão existente no projeto.

## Etapa 2 — Caixa-branca (unidade e cobertura)

A suíte foi ampliada para testar regras dos formulários, validações de autenticação, decorators de autorização e caminhos condicionais das views de administrador, paciente, médico e recepcionista. Os acessos ao ORM são substituídos por `unittest.mock.patch`/`Mock`, e a data atual é controlada com mock. Assim, os testes não gravam nem dependem de dados reais do MariaDB.

Os testes exercitam, entre outros caminhos:
- e-mail normalizado, e-mail duplicado;
- CPF com quantidade inválida, CPF válido e CPF duplicado;
- CRM obrigatório, CRM duplicado e CRM válido;
- confirmação de senha divergente, senha aceita e senha recusada pelo validador;
- campos específicos de médico;
- consulta passada, edição de consulta com data antiga, consulta na data atual, consulta futura sem conflito, horário ocupado e consulta cancelada;
- sessão ausente, perfil autorizado e perfil sem permissão;
- login válido, e-mail inexistente, senha incorreta e redirecionamento por tipo de usuário;
- filtros de paciente/médico válidos, inválidos e vazios nas views;
- cadastro administrativo válido, inválido e conflito de integridade;
- solicitação, aprovação e exclusão de consultas.

Para executar os testes e medir cobertura de instruções e ramificações, com o ambiente virtual ativado:

```powershell
python manage.py test
coverage erase
coverage run --branch manage.py test
coverage report -m
coverage json -o coverage.json
coverage html
```

O `coverage run --branch` habilita a medição de ramificações. No relatório, `Stmts`/`Cover` representam a execução de instruções/linhas (C0); `Branch` e `BrPart` mostram, respectivamente, o total de ramificações identificadas e as não executadas por completo (base da análise C1). `htmlcov/index.html` permite localizar visualmente as linhas e ramificações não cobertas.

O arquivo `coverage.json` é gerado a cada execução e não deve ser tratado como resultado atualizado se os testes ou o código forem alterados. Para obter os percentuais exatos no JSON desta versão do Coverage.py, execute:

```powershell
python -c "import json; t=json.load(open('coverage.json'))['totals']; print('C0:', round(t['percent_statements_covered'],2), '%'); print('C1:', round(t['percent_branches_covered'],2), '%'); print('Ramificações executadas:', t['covered_branches'], '/', t['num_branches'])"
```

Para analisar prioritariamente os módulos de regras de negócio, também é possível filtrar o relatório:

```powershell
coverage report --include="clinica/forms/*"
```

A cobertura global pode ser menor que a cobertura dos formulários, pois views, templates e outros módulos que não fazem parte desta suíte ainda não são exercitados. Não se deve interpretar cobertura de 100% como prova de ausência de defeitos: ela indica execução, não que todos os resultados possíveis estejam corretos.

## Etapa 3 — Integração e E2E
Os testes de integração (`clinica/test_integracao_api.py`) usam o cliente HTTP do Django, as rotas reais, a sessão, os templates e um **banco de dados real** (sem Mocks). Como os models são `managed = False`, `clinica/support_integracao.py` cria as tabelas legadas no banco de teste com o `schema_editor`.
O E2E (`clinica/test_e2e_playwright.py`) abre o Chromium com Playwright e usa Page Objects (`clinica/e2e_pages.py`). Sem Playwright instalado, esses testes são pulados.

```bash
pip install -r requirements-dev.txt && playwright install chromium   # só para o E2E
python manage.py test --settings=config.settings_ci                  # tudo, com SQLite em memória
python manage.py test clinica.test_integracao_api --settings=config.settings_ci
python manage.py test clinica.test_e2e_playwright --settings=config.settings_ci
```
`config/settings_ci.py` troca o MariaDB por SQLite em memória e usa um hasher de senha rápido apenas nos testes. Para rodar contra o MariaDB, omita `--settings` (o usuário do banco precisa de permissão para criar o banco `test_...`).

## Etapa 4 — Error Guessing, defeitos e regressão
`clinica/test_error_guessing.py` reúne as suposições de erro (campos vazios, caracteres especiais, datas inválidas, horários fora da faixa, acesso não autorizado). Os testes marcados `REGRESSÃO DEF-xx` protegem defeitos corrigidos:
- DEF-01: servidor aceitava horários fora de 07:00–18:00 / fora da hora cheia (`ConsultaForm.clean_horario_consulta`).
- DEF-02: senha com espaços nas pontas impedia o login do paciente (`strip=False` em `CadastroPacienteForm`).
- DEF-03: `cadastrar_paciente` sem `@tipo_requerido` e `IntegrityError` sem import.
- DEF-04: recepcionista era mandada para "faça login" após cadastrar paciente.
