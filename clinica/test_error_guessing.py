"""TESTE BASEADO EM DEFEITOS (DBT) - técnica Error Guessing.

Cada teste parte de uma "suposição de erro comum" (campo vazio, caracteres especiais,
data inválida, acesso não autorizado, entrada fora da faixa...). Os testes afirmam o
comportamento CORRETO; quando falham, revelam um defeito.

Os testes marcados com "REGRESSÃO DEF-xx" protegem defeitos já corrigidos.
"""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clinica.models import Consulta
from clinica.support_integracao import (
    SENHA_PADRAO, TabelasLegadasMixin, criar_consulta, criar_usuario, logar,
)
from usuarios.models import Usuario


class BaseEG(TabelasLegadasMixin, TestCase):
    databases = {"default"}

    def setUp(self):
        self.admin = criar_usuario("administrador", 1)
        self.recep = criar_usuario("recepcionista", 1)
        self.medico = criar_usuario("medico", 1)
        self.paciente = criar_usuario("paciente", 1)

    def entrar(self, usuario):
        self.client.post("/logout/")
        logar(self.client, usuario)

    def consulta(self, **extras):
        dados = {"id_medico": self.medico.pk,
                 "data_consulta": (timezone.localdate() + timedelta(days=5)).isoformat(),
                 "horario_consulta": "10:00", "detalhes_consulta": ""}
        dados.update(extras)
        return dados

    def paciente_form(self, **extras):
        dados = {"nome_usuario": "Maria Lima", "email_usuario": "maria@x.com",
                 "cpf_usuario": "111.222.333-44", "genero_usuario": "",
                 "senha": "Senha!Forte#2026", "confirmar_senha": "Senha!Forte#2026"}
        dados.update(extras)
        return dados


class CamposVaziosEEspeciaisTests(BaseEG):
    def test_cadastro_paciente_com_todos_os_campos_vazios(self):
        resposta = self.client.post("/cadastro/", {})
        self.assertEqual(resposta.status_code, 200)
        erros = resposta.context["form"].errors
        for campo in ("nome_usuario", "email_usuario", "cpf_usuario", "senha", "confirmar_senha"):
            self.assertIn(campo, erros)
        self.assertEqual(Usuario.objects.filter(tipo_usuario="paciente").count(), 1)

    def test_nome_so_com_espacos_e_rejeitado(self):
        resposta = self.client.post("/cadastro/", self.paciente_form(nome_usuario="     "))
        self.assertIn("nome_usuario", resposta.context["form"].errors)

    def test_nome_acima_do_limite_de_150_caracteres_e_rejeitado(self):
        resposta = self.client.post("/cadastro/", self.paciente_form(nome_usuario="A" * 151))
        self.assertIn("nome_usuario", resposta.context["form"].errors)

    def test_email_sem_arroba_e_rejeitado(self):
        resposta = self.client.post("/cadastro/", self.paciente_form(email_usuario="maria.x.com"))
        self.assertIn("email_usuario", resposta.context["form"].errors)

    def test_cpf_com_letras_ou_so_simbolos_e_rejeitado(self):
        for cpf in ("abc.def.ghi-jk", "...---...", "1234567890a"):
            with self.subTest(cpf=cpf):
                resposta = self.client.post("/cadastro/", self.paciente_form(cpf_usuario=cpf))
                self.assertIn("cpf_usuario", resposta.context["form"].errors)

    def test_cpf_com_mascara_diferente_conta_como_duplicado(self):
        self.client.post("/cadastro/", self.paciente_form())
        resposta = self.client.post("/cadastro/", self.paciente_form(
            email_usuario="outra@x.com", cpf_usuario="11122233344"))
        self.assertIn("cpf_usuario", resposta.context["form"].errors)

    def test_email_com_maiusculas_conta_como_duplicado(self):
        resposta = self.client.post("/cadastro/", self.paciente_form(
            email_usuario=self.paciente.email_usuario.upper()))
        self.assertIn("email_usuario", resposta.context["form"].errors)

    def test_script_no_nome_e_escapado_na_listagem_xss(self):
        criar_usuario("paciente", 5, nome_usuario="<script>alert(1)</script>")
        self.entrar(self.admin)
        pagina = self.client.get(reverse("administrador_usuarios")).content.decode()
        self.assertNotIn("<script>alert(1)</script>", pagina)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", pagina)

    def test_injecao_de_sql_no_login_nao_autentica(self):
        resposta = self.client.post("/login/", {"email": "' OR '1'='1", "senha": "' OR '1'='1"})
        self.assertEqual(resposta.status_code, 200)
        self.assertNotIn("usuario_id", self.client.session)

    def test_login_sem_campos_nao_quebra(self):
        resposta = self.client.post("/login/", {})
        self.assertEqual(resposta.status_code, 200)

    def test_senha_so_numerica_ou_curta_e_rejeitada(self):
        for senha in ("12345678", "abc", "password"):
            with self.subTest(senha=senha):
                resposta = self.client.post("/cadastro/", self.paciente_form(senha=senha, confirmar_senha=senha))
                self.assertIn("senha", resposta.context["form"].errors)

    def test_medico_com_crm_so_de_espacos_e_rejeitado(self):
        from clinica.models import Especialidade
        esp = Especialidade.objects.create(nome_especialidade="Clínica geral")
        self.entrar(self.admin)
        dados = self.paciente_form(crm_usuario="    ", id_especialidade=esp.pk)
        resposta = self.client.post(reverse("administrador_cadastrar_usuario", args=["medico"]), dados)
        self.assertIn("crm_usuario", resposta.context["form"].errors)


class DatasEHorariosInvalidosTests(BaseEG):
    def solicitar(self, **extras):
        self.entrar(self.paciente)
        return self.client.post(reverse("solicitar_consulta"), self.consulta(**extras))

    def test_datas_inexistentes_ou_mal_formatadas_sao_rejeitadas(self):
        for data in ("2026-02-30", "31/12/2030x", "abc", "", "0000-00-00", "2026-13-01"):
            with self.subTest(data=data):
                resposta = self.solicitar(data_consulta=data)
                self.assertEqual(resposta.status_code, 200)
                self.assertIn("data_consulta", resposta.context["form"].errors)
        self.assertEqual(Consulta.objects.count(), 0)

    def test_campos_obrigatorios_vazios_nao_gravam(self):
        resposta = self.solicitar(id_medico="", data_consulta="", horario_consulta="")
        erros = resposta.context["form"].errors
        for campo in ("id_medico", "data_consulta", "horario_consulta"):
            self.assertIn(campo, erros)
        self.assertEqual(Consulta.objects.count(), 0)

    def test_id_de_medico_nao_numerico_e_rejeitado(self):
        resposta = self.solicitar(id_medico="1 OR 1=1")
        self.assertIn("id_medico", resposta.context["form"].errors)

    # --- DEF-01: o formulário só OFERECE 07:00-18:00, mas o servidor aceitava qualquer hora
    def test_horario_fora_do_expediente_e_rejeitado(self):  # REGRESSÃO DEF-01
        for horario in ("00:00", "03:00", "06:00", "19:00", "23:59"):
            with self.subTest(horario=horario):
                resposta = self.solicitar(horario_consulta=horario)
                self.assertEqual(resposta.status_code, 200, f"{horario} foi aceito")
                self.assertIn("horario_consulta", resposta.context["form"].errors)
        self.assertEqual(Consulta.objects.count(), 0)

    def test_horario_quebrado_fora_da_hora_cheia_e_rejeitado(self):  # REGRESSÃO DEF-01
        for horario in ("10:30", "09:01", "18:59"):
            with self.subTest(horario=horario):
                resposta = self.solicitar(horario_consulta=horario)
                self.assertIn("horario_consulta", resposta.context["form"].errors)

    def test_limites_do_expediente_sao_aceitos(self):  # valor limite: 07:00 e 18:00
        for dia, horario in enumerate(("07:00", "18:00"), start=1):
            with self.subTest(horario=horario):
                data = (timezone.localdate() + timedelta(days=dia)).isoformat()
                self.assertEqual(self.solicitar(horario_consulta=horario, data_consulta=data).status_code, 302)

    def test_data_de_hoje_e_aceita_valor_limite(self):
        hoje = timezone.localdate().isoformat()
        self.assertEqual(self.solicitar(data_consulta=hoje, horario_consulta="18:00").status_code, 302)

    def test_data_de_ontem_e_rejeitada_valor_limite(self):
        ontem = (timezone.localdate() - timedelta(days=1)).isoformat()
        self.assertIn("__all__", self.solicitar(data_consulta=ontem).context["form"].errors)


class SenhaESessaoTests(BaseEG):
    # --- DEF-02: espaços nas pontas da senha eram removidos no cadastro, mas não no login
    def test_senha_com_espaco_nas_pontas_permite_login_apos_cadastro(self):  # REGRESSÃO DEF-02
        senha = "  Senha!Forte#2026  "
        resposta = self.client.post("/cadastro/", self.paciente_form(senha=senha, confirmar_senha=senha))
        self.assertEqual(resposta.status_code, 302, resposta.context["form"].errors if resposta.context else "")
        login = self.client.post("/login/", {"email": "maria@x.com", "senha": senha})
        self.assertEqual(login.status_code, 302, "usuário não consegue entrar com a senha que cadastrou")

    def test_senha_sem_espacos_continua_funcionando(self):
        self.client.post("/cadastro/", self.paciente_form())
        login = self.client.post("/login/", {"email": "maria@x.com", "senha": "Senha!Forte#2026"})
        self.assertEqual(login.status_code, 302)

    def test_sessao_e_renovada_apos_login_contra_fixacao_de_sessao(self):
        self.client.get("/login/")
        antes = self.client.session.session_key
        logar(self.client, self.paciente)
        self.assertNotEqual(antes, self.client.session.session_key)


class FluxoDaRecepcaoTests(BaseEG):
    # --- DEF-03 (já corrigido na etapa anterior): sem @tipo_requerido
    def test_cadastrar_paciente_exige_login_de_recepcionista(self):  # REGRESSÃO DEF-03
        url = reverse("cadastrar_paciente")
        self.assertRedirects(self.client.get(url), reverse("login"), fetch_redirect_response=False)
        self.client.post(url, self.paciente_form())
        self.assertFalse(Usuario.objects.filter(email_usuario="maria@x.com").exists())
        self.entrar(self.paciente)
        self.client.post(url, self.paciente_form())
        self.assertFalse(Usuario.objects.filter(email_usuario="maria@x.com").exists())

    def test_url_de_cadastrar_paciente_usa_barra_final(self):  # REGRESSÃO DEF-03
        self.assertEqual(reverse("cadastrar_paciente"), "/recepcionista/consultas/cadastrar-paciente/")

    # --- DEF-04: recepcionista cadastrava paciente e era mandada para "faça login"
    def test_recepcionista_cadastra_paciente_e_continua_no_seu_painel(self):  # REGRESSÃO DEF-04
        self.entrar(self.recep)
        resposta = self.client.post(reverse("cadastrar_paciente"), self.paciente_form(), follow=True)
        self.assertTrue(Usuario.objects.filter(email_usuario="maria@x.com", tipo_usuario="paciente").exists())
        self.assertEqual(resposta.redirect_chain[-1][0], reverse("home_recepcionista"))
        self.assertNotContains(resposta, "Faça login para continuar")
        self.assertIn("usuario_id", self.client.session)

    def test_status_invalido_na_edicao_da_recepcao_e_rejeitado(self):
        consulta = criar_consulta(self.medico, self.paciente)
        self.entrar(self.recep)
        dados = self.consulta(id_paciente=self.paciente.pk, status_consulta="hackeado",
                              data_consulta=consulta.data_consulta.isoformat())
        resposta = self.client.post(reverse("editar_consulta", args=[consulta.pk]), dados)
        self.assertIn("status_consulta", resposta.context["form"].errors)

    def test_aprovar_duas_vezes_a_mesma_consulta_nao_duplica_efeito(self):
        consulta = criar_consulta(self.medico, self.paciente)
        self.entrar(self.recep)
        url = reverse("aprovar_consulta", args=[consulta.pk])
        self.assertEqual(self.client.post(url).status_code, 302)
        self.assertEqual(self.client.post(url).status_code, 404)  # já não é mais pendente

    def test_ids_de_url_negativos_ou_texto_nao_casam_com_nenhuma_rota(self):
        self.entrar(self.recep)
        for caminho in ("/recepcionista/consultas/-1/editar/", "/recepcionista/consultas/abc/excluir/"):
            with self.subTest(caminho=caminho):
                self.assertEqual(self.client.get(caminho).status_code, 404)
