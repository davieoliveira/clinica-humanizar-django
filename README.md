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
Os testes iniciais de regras dos formulários estão em `clinica/tests.py`. Eles usam `SimpleTestCase` e mocks para não inserir nem alterar registros no MariaDB de desenvolvimento.
```powershell
python manage.py test
```

## Cobertura C0 e C1
```powershell
coverage run --branch manage.py test
coverage report
coverage html
```
Abra `htmlcov/index.html` no navegador. C0 representa cobertura de instruções/linhas; C1 representa cobertura dos desvios (branches). O parâmetro `--branch` habilita a medição C1.

## Observações
- Não remova `managed = False` sem planejar a migração completa das tabelas legadas (`tbusuario`, `tbespecialidade`, `tbconsulta`).
- O cadastro de paciente pela recepção agora exige uma sessão de recepcionista.
- O login continua usando a autenticação por sessão existente no projeto.
