"""Testes de SISTEMA / E2E com Playwright (navegador real) + Page Object Model.

Sobem o servidor Django de verdade (LiveServerTestCase), abrem o Chromium e agem como
um usuário: digitam, clicam e conferem o que aparece na tela.

Requisitos (opcionais; sem eles os testes são PULADOS, não falham):
    pip install playwright && playwright install chromium

Execução:
    python manage.py test clinica.test_e2e_playwright --settings=config.settings_ci
"""
import os
import unittest
from datetime import timedelta

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.utils import timezone

from clinica.models import Consulta
from clinica.support_integracao import SENHA_PADRAO, TabelasLegadasMixin, criar_usuario
from usuarios.models import Usuario

try:
    from playwright.sync_api import expect, sync_playwright
    from clinica.e2e_pages import (
        PaginaCadastro, PaginaConsultasPendentes, PaginaLogin,
        PaginaMinhasConsultas, PaginaSolicitarConsulta,
    )
    PLAYWRIGHT_OK = True
except ImportError:  # pragma: no cover
    PLAYWRIGHT_OK = False

# O Playwright (síncrono) roda um laço de eventos; o Django bloqueia ORM nesse contexto.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")


@unittest.skipUnless(PLAYWRIGHT_OK, "Playwright não instalado")
class FluxoCriticoE2ETests(TabelasLegadasMixin, StaticLiveServerTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pw = sync_playwright().start()
        try:
            cls.browser = cls.pw.chromium.launch()
        except Exception as erro:  # navegador não instalado
            cls.pw.stop()
            super().tearDownClass()
            raise unittest.SkipTest(f"Chromium indisponível: {erro}")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        super().tearDownClass()

    def setUp(self):
        # Tabelas legadas não são limpas pelo flush do Django (managed=False): limpamos aqui.
        Consulta.objects.all().delete()
        Usuario.objects.all().delete()
        self.medico = criar_usuario("medico", 1, nome_usuario="Helena Costa")
        self.recep = criar_usuario("recepcionista", 1)
        self.contexto = self.browser.new_context()
        # Teste hermético: não depende de CDN externo (Bootstrap) estar acessível.
        self.contexto.route("**/cdn.jsdelivr.net/**", lambda rota: rota.abort())
        self.page = self.contexto.new_page()
        self.page.set_default_timeout(10_000)  # espera explícita máxima por ação
        self.url = self.live_server_url
        self.amanha = (timezone.localdate() + timedelta(days=1)).isoformat()

    def tearDown(self):
        self.contexto.close()
        Consulta.objects.all().delete()
        Usuario.objects.all().delete()

    # ------------------------------------------------------------------ #
    def test_e2e_01_paciente_solicita_e_recepcao_confirma(self):
        """Fluxo crítico: cadastro -> login -> solicitação -> aprovação -> confirmação."""
        # 1. Paciente cria a conta pela interface
        PaginaCadastro(self.page, self.url).abrir().cadastrar(
            "Carlos Prado", "carlos@x.com", "321.654.987-00", "Senha!Forte#2026")
        self.page.wait_for_url("**/login/")
        self.assertTrue(Usuario.objects.filter(email_usuario="carlos@x.com").exists())

        # 2. Entra e solicita a consulta
        PaginaLogin(self.page, self.url).entrar("carlos@x.com", "Senha!Forte#2026")
        self.page.wait_for_url("**/paciente/")
        PaginaSolicitarConsulta(self.page, self.url).abrir().solicitar(
            "Dr(a). Helena Costa", self.amanha, "10:00", "Dor de cabeça")

        # 3. Vê a consulta como "Pendente"
        self.page.wait_for_url("**/paciente/consultas/")
        minhas = PaginaMinhasConsultas(self.page, self.url)
        minhas.esperar_status("Pendente")
        self.assertEqual(Consulta.objects.get().status_consulta, "pendente")
        minhas.sair()

        # 4. Recepção confirma
        PaginaLogin(self.page, self.url).entrar(self.recep.email_usuario, SENHA_PADRAO)
        self.page.wait_for_url("**/recepcionista/")
        PaginaConsultasPendentes(self.page, self.url).abrir().confirmar_primeira()
        expect(self.page.locator(".alert-success")).to_be_visible()
        self.assertEqual(Consulta.objects.get().status_consulta, "confirmada")
        PaginaConsultasPendentes(self.page, self.url).sair()

        # 5. Paciente enxerga a consulta confirmada
        PaginaLogin(self.page, self.url).entrar("carlos@x.com", "Senha!Forte#2026")
        PaginaMinhasConsultas(self.page, self.url).abrir().esperar_status("Confirmada")

    def test_e2e_02_horario_ocupado_mostra_erro_na_tela(self):
        """Fluxo alternativo (CA09): segundo paciente tenta o mesmo horário."""
        outro = criar_usuario("paciente", 2)
        from clinica.support_integracao import criar_consulta
        criar_consulta(self.medico, outro, dias=1, hora="10:00", status="confirmada")
        paciente = criar_usuario("paciente", 3)

        PaginaLogin(self.page, self.url).abrir().entrar(paciente.email_usuario, SENHA_PADRAO)
        self.page.wait_for_url("**/paciente/")
        tela = PaginaSolicitarConsulta(self.page, self.url).abrir()
        tela.solicitar("Dr(a). Helena Costa", self.amanha, "10:00")
        expect(tela.erros().first).to_contain_text("já tem uma consulta nesse dia e horário")
        self.assertEqual(Consulta.objects.count(), 1)

    def test_e2e_03_paciente_nao_acessa_area_da_recepcao(self):
        """Fluxo alternativo (CA06/CA11): acesso indevido volta ao painel do próprio perfil."""
        paciente = criar_usuario("paciente", 4)
        PaginaLogin(self.page, self.url).abrir().entrar(paciente.email_usuario, SENHA_PADRAO)
        self.page.wait_for_url("**/paciente/")
        self.page.goto(f"{self.url}/recepcionista/consultas/pendentes/")
        self.page.wait_for_url("**/paciente/")
        expect(self.page.locator(".alert-danger")).to_be_visible()
