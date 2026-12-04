"""Testes unitários dos caminhos de autorização dos decorators."""
from unittest.mock import Mock, patch

from django.test import RequestFactory, SimpleTestCase

from usuarios.decorators import login_requerido, tipo_requerido


class DecoratorsAutorizacaoTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.view = Mock(return_value="VIEW_EXECUTADA")

    @patch("usuarios.decorators.messages.warning")
    def test_login_requerido_redireciona_quando_nao_ha_sessao(self, aviso):
        request = self.factory.get("/")
        request.session = {}
        response = login_requerido(self.view)(request)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/login/")
        aviso.assert_called_once()
        self.view.assert_not_called()

    def test_login_requerido_executa_view_quando_logado(self):
        request = self.factory.get("/")
        request.session = {"usuario_id": 10}
        response = login_requerido(self.view)(request)
        self.assertEqual(response, "VIEW_EXECUTADA")
        self.view.assert_called_once_with(request)

    @patch("usuarios.decorators.messages.error")
    def test_tipo_requerido_bloqueia_tipo_nao_autorizado(self, erro):
        request = self.factory.get("/")
        request.session = {"usuario_id": 10, "usuario_tipo": "paciente"}
        response = tipo_requerido("administrador")(self.view)(request)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/painel/")
        erro.assert_called_once()
        self.view.assert_not_called()

    def test_tipo_requerido_permite_tipo_autorizado(self):
        request = self.factory.get("/")
        request.session = {"usuario_id": 10, "usuario_tipo": "administrador"}
        response = tipo_requerido("administrador")(self.view)(request)
        self.assertEqual(response, "VIEW_EXECUTADA")
        self.view.assert_called_once_with(request)

    @patch("usuarios.decorators.messages.warning")
    def test_tipo_requerido_tambem_exige_login(self, aviso):
        request = self.factory.get("/")
        request.session = {"usuario_tipo": "administrador"}
        response = tipo_requerido("administrador")(self.view)(request)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/login/")
        aviso.assert_called_once()
        self.view.assert_not_called()
