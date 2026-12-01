from datetime import date, time
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django import forms
from django.test import SimpleTestCase

from clinica.forms.consulta_form import ConsultaForm
from clinica.forms.usuario_form import UsuarioAdministrativoForm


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
