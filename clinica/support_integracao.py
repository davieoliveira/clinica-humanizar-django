"""Apoio aos testes de integração: cria as tabelas legadas e fábricas de dados.

Os models usam ``managed = False``; por isso o banco de teste nasce sem tabelas.
O mixin abaixo cria (e remove) as tabelas ``tbespecialidade``, ``tbusuario`` e
``tbconsulta`` com o próprio ``schema_editor`` do Django, a partir dos models reais.
"""
from datetime import date, time, timedelta

from django.contrib.auth.hashers import make_password
from django.db import connection
from django.utils import timezone

from clinica.models import Consulta, Especialidade
from usuarios.models import Usuario

SENHA_PADRAO = "SenhaForte!123"
PREFIXO_CPF = {"administrador": 1, "recepcionista": 2, "medico": 3, "paciente": 4}
MODELOS_LEGADOS = (Especialidade, Usuario, Consulta)  # ordem respeita as FKs


class TabelasLegadasMixin:
    """Cria as tabelas antes da classe de teste e as remove no final."""

    @classmethod
    def setUpClass(cls):
        with connection.schema_editor() as editor:
            for modelo in MODELOS_LEGADOS:
                editor.create_model(modelo)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        with connection.schema_editor() as editor:
            for modelo in reversed(MODELOS_LEGADOS):
                editor.delete_model(modelo)


def criar_usuario(tipo, n=1, **extras):
    """Cria um usuário real no banco. ``n`` garante e-mail/CPF/CRM únicos."""
    dados = {
        "nome_usuario": f"{tipo.capitalize()} {n}",
        "email_usuario": f"{tipo}{n}@clinica.test",
        "senha_usuario": make_password(SENHA_PADRAO),
        "cpf_usuario": f"{PREFIXO_CPF.get(tipo, 5)}{n:010d}",
        "tipo_usuario": tipo,
    }
    if tipo == "medico":
        dados["crm_usuario"] = f"CRM-{n}"
    dados.update(extras)
    return Usuario.objects.create(**dados)


def criar_consulta(medico, paciente, dias=3, hora=time(9, 0), status="pendente", **extras):
    return Consulta.objects.create(
        id_medico=medico,
        id_paciente=paciente,
        data_consulta=timezone.localdate() + timedelta(days=dias),
        horario_consulta=hora,
        status_consulta=status,
        **extras,
    )


def logar(client, usuario, senha=SENHA_PADRAO):
    """Faz login pelo formulário real (POST /login/), exercitando view + sessão + banco."""
    return client.post("/login/", {"email": usuario.email_usuario, "senha": senha})
