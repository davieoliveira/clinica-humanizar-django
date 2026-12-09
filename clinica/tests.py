from datetime import date, time
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django import forms
from django.test import SimpleTestCase

from clinica.forms.consulta_form import ConsultaForm
from clinica.forms.usuario_form import UsuarioAdministrativoForm
from clinica.models import Consulta


class UsuarioAdministrativoFormTests(SimpleTestCase):
    def make_form(self, tipo_usuario="recepcionista"):
        return UsuarioAdministrativoForm(tipo_usuario=tipo_usuario)

    @patch("clinica.forms.usuario_form.Usuario.objects.filter")
    def test_email_e_normalizado_quando_nao_duplicado(self, filtro):
        filtro.return_value.exists.return_value = False
        form = self.make_form()
        form.cleaned_data = {"email_usuario": "  TESTE@EXEMPLO.COM "}
        self.assertEqual(form.clean_email_usuario(), "teste@exemplo.com")

    @patch("clinica.forms.usuario_form.Usuario.objects.filter")
    def test_email_duplicado_gera_erro(self, filtro):
        filtro.return_value.exists.return_value = True
        form = self.make_form()
        form.cleaned_data = {"email_usuario": "teste@exemplo.com"}
        with self.assertRaises(forms.ValidationError):
            form.clean_email_usuario()

    @patch("clinica.forms.usuario_form.Usuario.objects.filter")
    def test_cpf_remove_mascara_e_aceita_11_digitos(self, filtro):
        filtro.return_value.exists.return_value = False
        form = self.make_form()
        form.cleaned_data = {"cpf_usuario": "123.456.789-01"}
        self.assertEqual(form.clean_cpf_usuario(), "12345678901")

    def test_cpf_com_quantidade_incorreta_e_rejeitado(self):
        form = self.make_form()
        form.cleaned_data = {"cpf_usuario": "123.456"}
        with self.assertRaises(forms.ValidationError):
            form.clean_cpf_usuario()

    @patch("clinica.forms.usuario_form.validate_password")
    def test_senhas_diferentes_geram_erro(self, validar_senha):
        form = self.make_form()
        # clean() normalmente é chamado durante full_clean(); inicializamos
        # os erros para testar o método isoladamente sem reexecutar a validação.
        form._errors = {}
        form.cleaned_data = {"senha": "SenhaForte!123", "confirmar_senha": "OutraSenha!123"}
        dados = form.clean()
        self.assertIn("confirmar_senha", form.errors)
        self.assertEqual(dados["senha"], "SenhaForte!123")
        validar_senha.assert_called_once_with("SenhaForte!123")

    @patch("clinica.forms.usuario_form.Usuario.objects.filter")
    def test_crm_duplicado_e_rejeitado_para_medico(self, filtro):
        filtro.return_value.exists.return_value = True
        form = self.make_form(tipo_usuario="medico")
        form.cleaned_data = {"crm_usuario": "CRM-123"}
        with self.assertRaises(forms.ValidationError):
            form.clean_crm_usuario()


class ConsultaFormTests(SimpleTestCase):
    def make_form(self):
        return ConsultaForm()

    @patch("clinica.forms.consulta_form.Consulta.objects.filter")
    @patch("clinica.forms.consulta_form.timezone.localdate")
    def test_data_passada_e_rejeitada(self, hoje, filtro):
        hoje.return_value = date(2026, 1, 10)
        form = self.make_form()
        form.cleaned_data = {"id_medico": SimpleNamespace(pk=5), "data_consulta": date(2026, 1, 9),
                             "horario_consulta": time(9, 0), "status_consulta": "confirmada"}
        with self.assertRaises(forms.ValidationError):
            form.clean()
        filtro.assert_not_called()

    @patch("clinica.forms.consulta_form.Consulta.objects.filter")
    @patch("clinica.forms.consulta_form.timezone.localdate")
    def test_horario_ocupado_e_rejeitado(self, hoje, filtro):
        hoje.return_value = date(2026, 1, 10)
        conflito = Mock()
        conflito.exclude.return_value.exclude.return_value.exists.return_value = True
        filtro.return_value = conflito
        form = self.make_form()
        form.cleaned_data = {"id_medico": SimpleNamespace(pk=5), "data_consulta": date(2026, 1, 11),
                             "horario_consulta": time(9, 0), "status_consulta": "confirmada"}
        with self.assertRaises(forms.ValidationError):
            form.clean()

    @patch("clinica.forms.consulta_form.Consulta.objects.filter")
    @patch("clinica.forms.consulta_form.timezone.localdate")
    def test_consulta_cancelada_nao_verifica_conflito(self, hoje, filtro):
        hoje.return_value = date(2026, 1, 10)
        form = self.make_form()
        form.cleaned_data = {"id_medico": SimpleNamespace(pk=5), "data_consulta": date(2026, 1, 11),
                             "horario_consulta": time(9, 0), "status_consulta": "cancelada"}
        form.clean()
        filtro.assert_not_called()

# Casos adicionais de caixa-branca: exercitam os ramos positivos e negativos
# das validações dos formulários, sem acessar o banco MariaDB real.
class CoberturaAdicionalUsuarioTests(SimpleTestCase):
    def make_form(self, tipo_usuario="recepcionista"):
        return UsuarioAdministrativoForm(tipo_usuario=tipo_usuario)

    @patch("clinica.forms.usuario_form.Usuario.objects.filter")
    def test_cpf_duplicado_e_rejeitado(self, filtro):
        filtro.return_value.exists.return_value = True
        form = self.make_form()
        form.cleaned_data = {"cpf_usuario": "12345678901"}
        with self.assertRaises(forms.ValidationError):
            form.clean_cpf_usuario()

    @patch("clinica.forms.usuario_form.Usuario.objects.filter")
    def test_crm_vazio_e_rejeitado_para_medico(self, filtro):
        form = self.make_form(tipo_usuario="medico")
        form.cleaned_data = {"crm_usuario": ""}
        with self.assertRaises(forms.ValidationError):
            form.clean_crm_usuario()
        filtro.assert_not_called()

    @patch("clinica.forms.usuario_form.Usuario.objects.filter")
    def test_crm_valido_e_normalizado(self, filtro):
        filtro.return_value.exists.return_value = False
        form = self.make_form(tipo_usuario="medico")
        form.cleaned_data = {"crm_usuario": "  CRM-123  "}
        self.assertEqual(form.clean_crm_usuario(), "CRM-123")

    @patch("clinica.forms.usuario_form.validate_password")
    def test_senha_forte_e_confirmacao_igual_nao_adicionam_erros(self, validar):
        form = self.make_form()
        form._errors = {}
        form.cleaned_data = {
            "senha": "SenhaForte!123",
            "confirmar_senha": "SenhaForte!123",
        }
        form.clean()
        self.assertNotIn("confirmar_senha", form.errors)
        self.assertNotIn("senha", form.errors)
        validar.assert_called_once_with("SenhaForte!123")

    @patch("clinica.forms.usuario_form.validate_password")
    def test_senha_reprovada_pelo_validador_e_adicionada_ao_formulario(self, validar):
        validar.side_effect = forms.ValidationError("Senha muito fraca.")
        form = self.make_form()
        form._errors = {}
        form.cleaned_data = {
            "senha": "123",
            "confirmar_senha": "123",
        }
        form.clean()
        self.assertIn("senha", form.errors)

    def test_campos_de_crm_e_especialidade_so_existem_para_medico(self):
        form_recepcionista = self.make_form("recepcionista")
        form_medico = self.make_form("medico")
        self.assertNotIn("crm_usuario", form_recepcionista.fields)
        self.assertNotIn("id_especialidade", form_recepcionista.fields)
        self.assertIn("crm_usuario", form_medico.fields)
        self.assertIn("id_especialidade", form_medico.fields)


class CoberturaAdicionalConsultaTests(SimpleTestCase):
    def make_form(self):
        return ConsultaForm()

    @patch("clinica.forms.consulta_form.Consulta.objects.filter")
    @patch("clinica.forms.consulta_form.timezone.localdate")
    def test_consulta_futura_sem_conflito_e_aceita(self, hoje, filtro):
        hoje.return_value = date(2026, 1, 10)
        conflito = Mock()
        conflito.exclude.return_value.exclude.return_value.exists.return_value = False
        filtro.return_value = conflito
        form = self.make_form()
        form.cleaned_data = {
            "id_medico": SimpleNamespace(pk=5),
            "data_consulta": date(2026, 1, 11),
            "horario_consulta": time(9, 0),
            "status_consulta": "pendente",
        }
        dados = form.clean()
        self.assertEqual(dados["data_consulta"], date(2026, 1, 11))
        conflito.exclude.return_value.exclude.return_value.exists.assert_called_once()

    @patch("clinica.forms.consulta_form.Consulta.objects.filter")
    @patch("clinica.forms.consulta_form.timezone.localdate")
    def test_consulta_na_data_atual_nao_e_considerada_passada(self, hoje, filtro):
        hoje.return_value = date(2026, 1, 10)
        conflito = Mock()
        conflito.exclude.return_value.exclude.return_value.exists.return_value = False
        filtro.return_value = conflito
        form = self.make_form()
        form.cleaned_data = {
            "id_medico": SimpleNamespace(pk=5),
            "data_consulta": date(2026, 1, 10),
            "horario_consulta": time(9, 0),
            "status_consulta": "confirmada",
        }
        form.clean()
        filtro.assert_called_once()

class CoberturaAdicionalEdicaoConsultaTests(SimpleTestCase):
    @patch("clinica.forms.consulta_form.Consulta.objects.filter")
    @patch("clinica.forms.consulta_form.timezone.localdate")
    def test_edicao_de_consulta_com_data_antiga_nao_e_bloqueada(self, hoje, filtro):
        hoje.return_value = date(2026, 1, 10)
        conflito = Mock()
        conflito.exclude.return_value.exclude.return_value.exists.return_value = False
        filtro.return_value = conflito
        form = ConsultaForm(instance=Consulta(id_consulta=15))
        form.cleaned_data = {
            "id_medico": SimpleNamespace(pk=5),
            "data_consulta": date(2026, 1, 9),
            "horario_consulta": time(9, 0),
            "status_consulta": "confirmada",
        }
        dados = form.clean()
        self.assertEqual(dados["data_consulta"], date(2026, 1, 9))
        filtro.assert_called_once()


class CoberturaSaveUsuarioAdministrativoTests(SimpleTestCase):
    @patch("django.forms.models.BaseModelForm.save")
    @patch("clinica.forms.usuario_form.make_password", return_value="HASH")
    def test_save_medico_com_commit_false_preserva_crm_e_especialidade(self, hash_senha, base_save):
        usuario = Mock()
        base_save.return_value = usuario
        form = UsuarioAdministrativoForm(tipo_usuario="medico")
        especialidade = SimpleNamespace(pk=3)
        form.cleaned_data = {
            "senha": "SenhaForte!123",
            "genero_usuario": "Feminino",
            "crm_usuario": "CRM-123",
            "id_especialidade": especialidade,
        }
        resultado = form.save(commit=False)
        self.assertIs(resultado, usuario)
        self.assertEqual(usuario.tipo_usuario, "medico")
        self.assertEqual(usuario.senha_usuario, "HASH")
        # Quem grava CRM/especialidade do médico é o ModelForm original (mockado aqui);
        # o que este save() garante é NÃO apagar esses campos para médicos.
        self.assertIsNotNone(usuario.crm_usuario)
        self.assertIsNotNone(usuario.id_especialidade)
        usuario.save.assert_not_called()

    @patch("django.forms.models.BaseModelForm.save")
    @patch("clinica.forms.usuario_form.make_password", return_value="HASH")
    def test_save_usuario_nao_medico_limpa_crm_e_especialidade(self, hash_senha, base_save):
        usuario = Mock()
        base_save.return_value = usuario
        form = UsuarioAdministrativoForm(tipo_usuario="recepcionista")
        form.cleaned_data = {"senha": "SenhaForte!123", "genero_usuario": ""}
        form.save(commit=True)
        self.assertIsNone(usuario.crm_usuario)
        self.assertIsNone(usuario.id_especialidade)
        self.assertIsNone(usuario.genero_usuario)
        usuario.save.assert_called_once()
