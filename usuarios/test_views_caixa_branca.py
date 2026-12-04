"""Testes unitários das decisões das views de autenticação e cadastro."""
from unittest.mock import Mock, patch

from django.contrib.auth.hashers import make_password
from django.db import IntegrityError
from django.test import RequestFactory, SimpleTestCase

from usuarios import views
from usuarios.models import Usuario


class FakeSession(dict):
    def cycle_key(self):
        self.cycled = True

    def flush(self):
        self.clear()
        self.flushed = True


class ViewsAutenticacaoTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    @patch("usuarios.views.render")
    def test_home_renderiza_quando_visitante(self, render):
        request = self.factory.get("/")
        request.session = FakeSession()
        render.return_value = "HOME"
        self.assertEqual(views.home(request), "HOME")
        render.assert_called_once()

    @patch("usuarios.views.redirect")
    def test_home_redireciona_quando_usuario_logado(self, redirect):
        request = self.factory.get("/")
        request.session = FakeSession(usuario_id=1)
        redirect.return_value = "PAINEL"
        self.assertEqual(views.home(request), "PAINEL")
        redirect.assert_called_once_with("redirecionar_dashboard")

    def test_senha_valida_rejeita_hash_vazio(self):
        self.assertFalse(views.senha_valida("", "qualquer"))
        self.assertFalse(views.senha_valida(None, "qualquer"))

    def test_senha_valida_confere_hash_django(self):
        self.assertTrue(views.senha_valida(make_password("Senha@123"), "Senha@123"))
        self.assertFalse(views.senha_valida(make_password("Senha@123"), "errada"))

    @patch("usuarios.views.render")
    @patch("usuarios.views.Usuario.objects.get")
    @patch("usuarios.views.senha_valida", return_value=True)
    def test_login_valido_grava_sessao_e_redireciona(self, valida, obter, render):
        request = self.factory.post("/login/", {"email": " TESTE@EXEMPLO.COM ", "senha": "Senha@123"})
        request.session = FakeSession(session_key="antiga")
        usuario = Mock(id_usuario=7, nome_usuario="Ana", tipo_usuario="paciente", senha_usuario="hash")
        obter.return_value = usuario
        response = views.login_view(request)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/painel/")
        self.assertEqual(request.session["usuario_id"], 7)
        self.assertEqual(request.session["usuario_nome"], "Ana")
        self.assertEqual(request.session["usuario_tipo"], "paciente")
        self.assertTrue(request.session.cycled)
        obter.assert_called_once_with(email_usuario="teste@exemplo.com")
        valida.assert_called_once_with("hash", "Senha@123")

    @patch("usuarios.views.messages.error")
    @patch("usuarios.views.render", return_value="LOGIN")
    @patch("usuarios.views.Usuario.objects.get")
    def test_login_email_inexistente_exibe_erro(self, obter, render, erro):
        obter.side_effect = Usuario.DoesNotExist
        request = self.factory.post("/login/", {"email": "nao@existe.com", "senha": "x"})
        request.session = FakeSession()
        self.assertEqual(views.login_view(request), "LOGIN")
        erro.assert_called_once()

    @patch("usuarios.views.messages.error")
    @patch("usuarios.views.render", return_value="LOGIN")
    @patch("usuarios.views.Usuario.objects.get")
    @patch("usuarios.views.senha_valida", return_value=False)
    def test_login_senha_incorreta_exibe_erro(self, valida, obter, render, erro):
        obter.return_value = Mock(senha_usuario="hash")
        request = self.factory.post("/login/", {"email": "a@b.com", "senha": "errada"})
        request.session = FakeSession()
        self.assertEqual(views.login_view(request), "LOGIN")
        erro.assert_called_once()

    @patch("usuarios.views.redirect", return_value="PAINEL")
    def test_login_redireciona_se_ja_autenticado(self, redirect):
        request = self.factory.get("/login/")
        request.session = FakeSession(usuario_id=2)
        self.assertEqual(views.login_view(request), "PAINEL")
        redirect.assert_called_once_with("redirecionar_dashboard")

    @patch("usuarios.views.render", return_value="CADASTRO")
    def test_cadastro_get_exibe_formulario(self, render):
        request = self.factory.get("/cadastro/")
        request.session = FakeSession()
        self.assertEqual(views.cadastro_view(request), "CADASTRO")
        render.assert_called_once()

    @patch("usuarios.views.redirect", return_value="PAINEL")
    def test_cadastro_impede_usuario_ja_logado(self, redirect):
        request = self.factory.get("/cadastro/")
        request.session = FakeSession(usuario_id=3)
        self.assertEqual(views.cadastro_view(request), "PAINEL")

    @patch("usuarios.views.messages.success")
    @patch("usuarios.views.redirect", return_value="LOGIN")
    @patch("usuarios.views.render")
    @patch("usuarios.views.CadastroPacienteForm")
    def test_cadastro_valido_salva_e_redireciona(self, form_cls, render, redirect, sucesso):
        form = Mock()
        form.is_valid.return_value = True
        form_cls.return_value = form
        request = self.factory.post("/cadastro/", {"nome_usuario": "Ana"})
        request.session = FakeSession()
        self.assertEqual(views.cadastro_view(request), "LOGIN")
        form.save.assert_called_once()
        sucesso.assert_called_once()
        redirect.assert_called_once_with("login")

    @patch("usuarios.views.render", return_value="CADASTRO")
    @patch("usuarios.views.CadastroPacienteForm")
    def test_cadastro_invalido_reexibe_formulario(self, form_cls, render):
        form = Mock()
        form.is_valid.return_value = False
        form_cls.return_value = form
        request = self.factory.post("/cadastro/", {})
        request.session = FakeSession()
        self.assertEqual(views.cadastro_view(request), "CADASTRO")

    @patch("usuarios.views.messages.error")
    @patch("usuarios.views.render", return_value="CADASTRO")
    @patch("usuarios.views.CadastroPacienteForm")
    def test_cadastro_trata_integrity_error(self, form_cls, render, erro):
        form = Mock()
        form.is_valid.return_value = True
        form.save.side_effect = IntegrityError
        form_cls.return_value = form
        request = self.factory.post("/cadastro/", {})
        request.session = FakeSession()
        self.assertEqual(views.cadastro_view(request), "CADASTRO")
        form.add_error.assert_called_once()

    @patch("usuarios.views.redirect", side_effect=lambda nome: nome)
    def test_dashboard_mapeia_todos_os_tipos(self, redirect):
        destinos = {
            "paciente": "home_paciente", "medico": "home_medico",
            "recepcionista": "home_recepcionista", "administrador": "home_administrador",
        }
        for tipo, esperado in destinos.items():
            request = self.factory.get("/painel/")
            request.session = FakeSession(usuario_tipo=tipo)
            self.assertEqual(views.redirecionar_dashboard(request), esperado)

    @patch("usuarios.views.messages.error")
    @patch("usuarios.views.messages.success")
    @patch("usuarios.views.redirect", return_value="LOGIN")
    def test_dashboard_invalido_limpa_sessao(self, redirect, sucesso, erro):
        request = self.factory.get("/painel/")
        request.session = FakeSession(usuario_id=9, usuario_tipo="desconhecido")
        self.assertEqual(views.redirecionar_dashboard(request), "LOGIN")
        self.assertTrue(request.session.flushed)
        erro.assert_called_once()

    @patch("usuarios.views.messages.success")
    @patch("usuarios.views.redirect", return_value="LOGIN")
    def test_logout_limpa_sessao(self, redirect, sucesso):
        request = self.factory.post("/logout/")
        request.session = FakeSession(usuario_id=1)
        self.assertEqual(views.logout_view(request), "LOGIN")
        self.assertTrue(request.session.flushed)
        sucesso.assert_called_once()
