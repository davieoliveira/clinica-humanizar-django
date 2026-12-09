"""Page Objects (padrão POM) usados nos testes E2E com Playwright.

Ideia do POM: cada TELA do sistema vira uma classe que sabe (1) onde estão seus
elementos e (2) o que se pode FAZER nela. Os testes só chamam ações de alto nível
("entrar", "solicitar consulta") e nunca repetem seletores. Se o HTML mudar, ajusta-se
um único lugar, e não todos os testes.

Esperas: usamos apenas esperas EXPLÍCITAS/automáticas do Playwright
(``expect(...)``, ``wait_for_url``, ``locator.wait_for``). Nenhum ``sleep`` fixo,
principal causa de testes instáveis (flaky).
"""
from playwright.sync_api import Page, expect


class PaginaBase:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url

    def ir(self, caminho: str):
        self.page.goto(f"{self.base_url}{caminho}")
        return self

    def mensagem(self):
        return self.page.locator(".alert")

    def sair(self):
        self.page.get_by_role("button", name="Sair").click()
        self.page.wait_for_url("**/login/")


class PaginaLogin(PaginaBase):
    def abrir(self):
        return self.ir("/login/")

    def entrar(self, email: str, senha: str):
        self.page.fill("input[name=email]", email)
        self.page.fill("input[name=senha]", senha)
        self.page.get_by_role("button", name="Entrar").click()
        return self


class PaginaCadastro(PaginaBase):
    def abrir(self):
        return self.ir("/cadastro/")

    def cadastrar(self, nome: str, email: str, cpf: str, senha: str):
        self.page.fill("#id_nome_usuario", nome)
        self.page.fill("#id_email_usuario", email)
        self.page.fill("#id_cpf_usuario", cpf)
        self.page.fill("#id_senha", senha)
        self.page.fill("#id_confirmar_senha", senha)
        self.page.get_by_role("button", name="Criar conta").click()
        return self


class PaginaSolicitarConsulta(PaginaBase):
    def abrir(self):
        return self.ir("/paciente/consultas/solicitar/")

    def solicitar(self, medico: str, data_iso: str, horario: str, detalhes: str = ""):
        self.page.select_option("#id_id_medico", label=medico)
        self.page.fill("#id_data_consulta", data_iso)
        self.page.select_option("#id_horario_consulta", value=horario)
        if detalhes:
            self.page.fill("#id_detalhes_consulta", detalhes)
        self.page.get_by_role("button", name="Solicitar agendamento").click()
        return self

    def erros(self):
        return self.page.locator(".text-danger, .alert-danger")


class PaginaMinhasConsultas(PaginaBase):
    def abrir(self):
        return self.ir("/paciente/consultas/")

    def linha_da_consulta(self, medico: str):
        return self.page.locator("h3", has_text=medico)

    def esperar_status(self, status: str):
        expect(self.page.locator(".badge", has_text=status).first).to_be_visible()


class PaginaConsultasPendentes(PaginaBase):
    def abrir(self):
        return self.ir("/recepcionista/consultas/pendentes/")

    def confirmar_primeira(self):
        self.page.get_by_role("button", name="Confirmar").first.click()
        return self
