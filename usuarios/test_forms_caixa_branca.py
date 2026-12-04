"""Cobertura das validações e do salvamento do formulário de paciente."""
from unittest.mock import Mock, patch

from django import forms
from django.test import SimpleTestCase

from usuarios.forms import CadastroPacienteForm


class CadastroPacienteFormCaixaBrancaTests(SimpleTestCase):
    def make_form(self):
        return CadastroPacienteForm()

    def test_nome_e_normalizado(self):
        form = self.make_form()
        form.cleaned_data = {"nome_usuario": "  Maria da Silva  "}
        self.assertEqual(form.clean_nome_usuario(), "Maria da Silva")

    @patch("usuarios.forms.Usuario.objects.filter")
    def test_email_normalizado_quando_disponivel(self, filtro):
        filtro.return_value.exists.return_value = False
        form = self.make_form()
        form.cleaned_data = {"email_usuario": "  MARIA@EXEMPLO.COM "}
        self.assertEqual(form.clean_email_usuario(), "maria@exemplo.com")

    @patch("usuarios.forms.Usuario.objects.filter")
    def test_email_duplicado_e_rejeitado(self, filtro):
        filtro.return_value.exists.return_value = True
        form = self.make_form()
        form.cleaned_data = {"email_usuario": "maria@exemplo.com"}
        with self.assertRaises(forms.ValidationError):
            form.clean_email_usuario()

    @patch("usuarios.forms.Usuario.objects.filter")
    def test_cpf_com_11_digitos_e_disponivel(self, filtro):
        filtro.return_value.exists.return_value = False
        form = self.make_form()
        form.cleaned_data = {"cpf_usuario": "123.456.789-01"}
        self.assertEqual(form.clean_cpf_usuario(), "12345678901")

    def test_cpf_com_quantidade_incorreta_e_rejeitado(self):
        form = self.make_form()
        form.cleaned_data = {"cpf_usuario": "123.456"}
        with self.assertRaises(forms.ValidationError):
            form.clean_cpf_usuario()

    @patch("usuarios.forms.Usuario.objects.filter")
    def test_cpf_duplicado_e_rejeitado(self, filtro):
        filtro.return_value.exists.return_value = True
        form = self.make_form()
        form.cleaned_data = {"cpf_usuario": "12345678901"}
        with self.assertRaises(forms.ValidationError):
            form.clean_cpf_usuario()

    @patch("usuarios.forms.validate_password")
    def test_senhas_iguais_e_validas(self, validar):
        form = self.make_form()
        form._errors = {}
        form.cleaned_data = {"senha": "SenhaForte!123", "confirmar_senha": "SenhaForte!123"}
        form.clean()
        self.assertNotIn("senha", form.errors)
        self.assertNotIn("confirmar_senha", form.errors)
        validar.assert_called_once_with("SenhaForte!123")

    @patch("usuarios.forms.validate_password")
    def test_senha_fraca_adiciona_erro(self, validar):
        validar.side_effect = forms.ValidationError("Senha fraca")
        form = self.make_form()
        form._errors = {}
        form.cleaned_data = {"senha": "123", "confirmar_senha": "123"}
        form.clean()
        self.assertIn("senha", form.errors)

    @patch("usuarios.forms.validate_password")
    def test_senhas_diferentes_adicionam_erro_de_confirmacao(self, validar):
        form = self.make_form()
        form._errors = {}
        form.cleaned_data = {"senha": "SenhaForte!123", "confirmar_senha": "Outra!123"}
        form.clean()
        self.assertIn("confirmar_senha", form.errors)

    @patch("usuarios.forms.validate_password")
    def test_senha_ausente_nao_chama_validador(self, validar):
        form = self.make_form()
        form._errors = {}
        form.cleaned_data = {"senha": "", "confirmar_senha": ""}
        form.clean()
        validar.assert_not_called()

    @patch("django.forms.models.BaseModelForm.save")
    @patch("usuarios.forms.make_password", return_value="HASH_DA_SENHA")
    def test_save_sem_commit_configura_usuario_sem_persistir(self, hash_senha, base_save):
        usuario = Mock()
        base_save.return_value = usuario
        form = self.make_form()
        form.cleaned_data = {"senha": "SenhaForte!123", "genero_usuario": ""}
        resultado = form.save(commit=False)
        self.assertIs(resultado, usuario)
        self.assertEqual(usuario.senha_usuario, "HASH_DA_SENHA")
        self.assertEqual(usuario.tipo_usuario, "paciente")
        self.assertIsNone(usuario.genero_usuario)
        self.assertIsNone(usuario.crm_usuario)
        self.assertIsNone(usuario.id_especialidade)
        usuario.save.assert_not_called()

    @patch("django.forms.models.BaseModelForm.save")
    @patch("usuarios.forms.make_password", return_value="HASH_DA_SENHA")
    def test_save_com_commit_persiste_usuario(self, hash_senha, base_save):
        usuario = Mock()
        base_save.return_value = usuario
        form = self.make_form()
        form.cleaned_data = {"senha": "SenhaForte!123", "genero_usuario": "Feminino"}
        form.save(commit=True)
        self.assertEqual(usuario.genero_usuario, "Feminino")
        usuario.save.assert_called_once()
