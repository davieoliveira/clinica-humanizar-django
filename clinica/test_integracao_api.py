"""Testes de INTEGRAÇÃO / API (rotas -> decorators -> views -> forms -> ORM -> banco).

Diferença para os testes de unidade (caixa-branca): aqui NÃO há Mocks. Cada teste
passa pelo cliente HTTP do Django, pelas rotas reais, pela sessão, pelos templates
e grava/lê de um banco de dados real (SQLite no CI; MariaDB se configurado).

Estratégia de integração: sanduíche (híbrida). Os testes de unidade (Mocks) validam
as camadas de baixo isoladamente; estes testes descem a partir das rotas (top-down)
e se encontram com elas no meio, usando o banco de verdade.

Execução:  python manage.py test clinica.test_integracao_api --settings=config.settings_ci
"""
from datetime import timedelta

from django.contrib.auth.hashers import check_password
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clinica.models import Consulta, Especialidade
from clinica.support_integracao import (
    SENHA_PADRAO, TabelasLegadasMixin, criar_consulta, criar_usuario, logar,
)
from usuarios.models import Usuario


class BaseIntegracao(TabelasLegadasMixin, TestCase):
    databases = {"default"}

    def setUp(self):
        self.admin = criar_usuario("administrador", 1)
        self.recep = criar_usuario("recepcionista", 1)
        self.medico = criar_usuario("medico", 1)
        self.paciente = criar_usuario("paciente", 1)

    def entrar_como(self, usuario):
        resposta = logar(self.client, usuario)
        self.assertEqual(resposta.status_code, 302, "login deveria redirecionar")
        return resposta

    def dados_consulta(self, **extras):
        dados = {
            "id_medico": self.medico.pk,
            "data_consulta": (timezone.localdate() + timedelta(days=5)).isoformat(),
            "horario_consulta": "10:00",
            "detalhes_consulta": "Dor de cabeça",
        }
        dados.update(extras)
        return dados


# --------------------------------------------------------------------------- #
# Autenticação e sessão: view -> sessão -> banco -> redirecionamento por perfil
# --------------------------------------------------------------------------- #
class AutenticacaoIntegracaoTests(BaseIntegracao):
    def test_login_valido_redireciona_cada_perfil_para_seu_painel(self):
        destinos = {
            self.admin: "home_administrador",
            self.recep: "home_recepcionista",
            self.medico: "home_medico",
            self.paciente: "home_paciente",
        }
        for usuario, nome_rota in destinos.items():
            with self.subTest(perfil=usuario.tipo_usuario):
                self.client.logout()
                self.client.post("/logout/")
                resposta = logar(self.client, usuario)
                # login -> /painel/ -> painel do perfil
                self.assertRedirects(resposta, reverse("redirecionar_dashboard"),
                                     fetch_redirect_response=False)
                painel = self.client.get(reverse("redirecionar_dashboard"))
                self.assertRedirects(painel, reverse(nome_rota), fetch_redirect_response=False)
                self.assertEqual(self.client.get(reverse(nome_rota)).status_code, 200)

    def test_login_com_senha_errada_nao_cria_sessao(self):
        resposta = logar(self.client, self.paciente, senha="errada")
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "E-mail ou senha inválidos.")
        self.assertNotIn("usuario_id", self.client.session)

    def test_login_com_email_inexistente_tem_mesma_mensagem_da_senha_errada(self):
        resposta = self.client.post("/login/", {"email": "naoexiste@x.com", "senha": SENHA_PADRAO})
        self.assertContains(resposta, "E-mail ou senha inválidos.")

    def test_login_ignora_caixa_e_espacos_do_email(self):
        resposta = self.client.post(
            "/login/", {"email": f"  {self.paciente.email_usuario.upper()} ", "senha": SENHA_PADRAO})
        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(self.client.session["usuario_id"], self.paciente.pk)

    def test_logout_so_aceita_post_e_encerra_sessao(self):
        self.entrar_como(self.paciente)
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertIn("usuario_id", self.client.session)
        resposta = self.client.post("/logout/")
        self.assertRedirects(resposta, reverse("login"), fetch_redirect_response=False)
        self.assertNotIn("usuario_id", self.client.session)

    def test_tipo_de_usuario_invalido_na_sessao_e_expulso(self):
        usuario = criar_usuario("paciente", 7, tipo_usuario="alienigena")
        self.entrar_como(usuario)
        resposta = self.client.get(reverse("redirecionar_dashboard"))
        self.assertRedirects(resposta, reverse("login"), fetch_redirect_response=False)
        self.assertNotIn("usuario_id", self.client.session)


# --------------------------------------------------------------------------- #
# Controle de acesso: matriz perfil x rota (contrato de segurança)
# --------------------------------------------------------------------------- #
class ControleDeAcessoIntegracaoTests(BaseIntegracao):
    ROTAS = {  # rota -> perfil dono
        "home_administrador": "administrador",
        "administrador_usuarios": "administrador",
        "home_paciente": "paciente",
        "listar_consultas_paciente": "paciente",
        "solicitar_consulta": "paciente",
        "home_medico": "medico",
        "listar_consultas_medico": "medico",
        "home_recepcionista": "recepcionista",
        "listar_consultas": "recepcionista",
        "cadastrar_consulta": "recepcionista",
        "consultas_pendentes": "recepcionista",
        "cadastrar_paciente": "recepcionista",
    }

    def usuario_do_perfil(self, perfil):
        return {"administrador": self.admin, "recepcionista": self.recep,
                "medico": self.medico, "paciente": self.paciente}[perfil]

    def test_anonimo_e_redirecionado_ao_login_em_todas_as_rotas_restritas(self):
        for rota in self.ROTAS:
            with self.subTest(rota=rota):
                resposta = self.client.get(reverse(rota))
                self.assertRedirects(resposta, reverse("login"), fetch_redirect_response=False)

    def test_perfil_correto_acessa_sua_rota_com_status_200(self):
        for rota, perfil in self.ROTAS.items():
            with self.subTest(rota=rota):
                self.client.post("/logout/")
                self.entrar_como(self.usuario_do_perfil(perfil))
                resposta = self.client.get(reverse(rota))
                self.assertEqual(resposta.status_code, 200)
                self.assertIn("text/html", resposta["Content-Type"])

    def test_perfil_errado_e_redirecionado_ao_painel_dele(self):
        for rota, dono in self.ROTAS.items():
            for perfil in ("administrador", "recepcionista", "medico", "paciente"):
                if perfil == dono:
                    continue
                with self.subTest(rota=rota, perfil=perfil):
                    self.client.post("/logout/")
                    self.entrar_como(self.usuario_do_perfil(perfil))
                    resposta = self.client.get(reverse(rota))
                    self.assertRedirects(resposta, reverse("redirecionar_dashboard"),
                                         fetch_redirect_response=False)

    def test_acoes_de_escrita_da_recepcao_exigem_perfil_e_post(self):
        consulta = criar_consulta(self.medico, self.paciente)
        for rota in ("aprovar_consulta", "excluir_consulta"):
            url = reverse(rota, args=[consulta.pk])
            with self.subTest(rota=rota, caso="anonimo"):
                self.assertEqual(self.client.post(url).status_code, 302)
            with self.subTest(rota=rota, caso="paciente"):
                self.entrar_como(self.paciente)
                self.client.post(url)
                self.assertTrue(Consulta.objects.filter(pk=consulta.pk).exists())
                self.client.post("/logout/")
            with self.subTest(rota=rota, caso="GET proibido"):
                self.entrar_como(self.recep)
                self.assertEqual(self.client.get(url).status_code, 405)
                self.client.post("/logout/")
        consulta.refresh_from_db()
        self.assertEqual(consulta.status_consulta, "pendente")


# --------------------------------------------------------------------------- #
# CRUD de usuários (administrador): persistência, hash, integridade
# --------------------------------------------------------------------------- #
class UsuariosCrudIntegracaoTests(BaseIntegracao):
    def dados_usuario(self, **extras):
        dados = {
            "nome_usuario": "  Ana Souza ", "email_usuario": " ANA@Clinica.test ",
            "cpf_usuario": "123.456.789-01", "genero_usuario": "Feminino",
            "senha": "Outra!Senha#2026", "confirmar_senha": "Outra!Senha#2026",
        }
        dados.update(extras)
        return dados

    def url_cadastro(self, tipo):
        return reverse("administrador_cadastrar_usuario", args=[tipo])

    def test_create_recepcionista_persiste_normaliza_e_criptografa_senha(self):
        self.entrar_como(self.admin)
        resposta = self.client.post(self.url_cadastro("recepcionista"), self.dados_usuario())
        self.assertRedirects(resposta, reverse("administrador_usuarios"), fetch_redirect_response=False)
        novo = Usuario.objects.get(email_usuario="ana@clinica.test")
        self.assertEqual(novo.nome_usuario, "Ana Souza")
        self.assertEqual(novo.cpf_usuario, "12345678901")
        self.assertEqual(novo.tipo_usuario, "recepcionista")
        self.assertIsNone(novo.crm_usuario)
        self.assertNotEqual(novo.senha_usuario, "Outra!Senha#2026")
        self.assertTrue(check_password("Outra!Senha#2026", novo.senha_usuario))

    def test_create_medico_com_especialidade_grava_chave_estrangeira(self):
        esp = Especialidade.objects.create(nome_especialidade="Cardiologia")
        self.entrar_como(self.admin)
        dados = self.dados_usuario(crm_usuario="CRM-RN-555", id_especialidade=esp.pk)
        self.client.post(self.url_cadastro("medico"), dados)
        medico = Usuario.objects.get(crm_usuario="CRM-RN-555")
        self.assertEqual(medico.id_especialidade_id, esp.pk)

    def test_read_listagem_filtra_por_tipo(self):
        self.entrar_como(self.admin)
        todos = self.client.get(reverse("administrador_usuarios"))
        self.assertEqual(len(todos.context["usuarios"]), 4)
        so_medicos = self.client.get(reverse("administrador_usuarios"), {"tipo": "medico"})
        self.assertEqual([u.tipo_usuario for u in so_medicos.context["usuarios"]], ["medico"])
        invalido = self.client.get(reverse("administrador_usuarios"), {"tipo": "x'; DROP TABLE tbusuario;--"})
        self.assertEqual(len(invalido.context["usuarios"]), 4)
        self.assertEqual(Usuario.objects.count(), 4)

    def test_email_duplicado_nao_cria_segundo_registro(self):
        self.entrar_como(self.admin)
        resposta = self.client.post(self.url_cadastro("recepcionista"),
                                    self.dados_usuario(email_usuario=self.paciente.email_usuario))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "Já existe um usuário com esse e-mail.")
        self.assertEqual(Usuario.objects.filter(email_usuario=self.paciente.email_usuario).count(), 1)

    def test_cpf_duplicado_nao_cria_registro(self):
        self.entrar_como(self.admin)
        resposta = self.client.post(self.url_cadastro("recepcionista"),
                                    self.dados_usuario(cpf_usuario=self.paciente.cpf_usuario))
        self.assertContains(resposta, "Já existe um usuário com esse CPF.")
        self.assertEqual(Usuario.objects.count(), 4)

    def test_medico_sem_crm_ou_sem_especialidade_nao_e_criado(self):
        self.entrar_como(self.admin)
        resposta = self.client.post(self.url_cadastro("medico"), self.dados_usuario())
        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta.context["form"].errors.get("crm_usuario"))
        self.assertTrue(resposta.context["form"].errors.get("id_especialidade"))
        self.assertEqual(Usuario.objects.filter(tipo_usuario="medico").count(), 1)

    def test_tipo_de_usuario_inexistente_na_url_e_recusado(self):
        self.entrar_como(self.admin)
        resposta = self.client.get(self.url_cadastro("superusuario"))
        self.assertRedirects(resposta, reverse("administrador_usuarios"), fetch_redirect_response=False)

    def test_integridade_unique_no_banco_mesmo_sem_passar_pelo_formulario(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            criar_usuario("paciente", 99, email_usuario=self.paciente.email_usuario)
        with self.assertRaises(IntegrityError), transaction.atomic():
            criar_usuario("medico", 98, crm_usuario=self.medico.crm_usuario)

    def test_cadastro_publico_cria_apenas_paciente(self):
        dados = self.dados_usuario(email_usuario="novo@x.com")
        dados["tipo_usuario"] = "administrador"  # tentativa de escalar privilégio
        resposta = self.client.post("/cadastro/", dados)
        self.assertRedirects(resposta, reverse("login"), fetch_redirect_response=False)
        self.assertEqual(Usuario.objects.get(email_usuario="novo@x.com").tipo_usuario, "paciente")


# --------------------------------------------------------------------------- #
# CRUD de consultas: fluxo paciente -> recepção, status, conflitos, FK
# --------------------------------------------------------------------------- #
class ConsultasCrudIntegracaoTests(BaseIntegracao):
    def test_paciente_solicita_consulta_fica_pendente_e_vinculada_a_ele(self):
        self.entrar_como(self.paciente)
        resposta = self.client.post(reverse("solicitar_consulta"), self.dados_consulta())
        self.assertRedirects(resposta, reverse("listar_consultas_paciente"), fetch_redirect_response=False)
        consulta = Consulta.objects.get()
        self.assertEqual(consulta.status_consulta, "pendente")
        self.assertEqual(consulta.id_paciente_id, self.paciente.pk)
        self.assertEqual(consulta.id_medico_id, self.medico.pk)

    def test_paciente_nao_consegue_forcar_outro_paciente_nem_status(self):
        outro = criar_usuario("paciente", 2)
        self.entrar_como(self.paciente)
        dados = self.dados_consulta(id_paciente=outro.pk, status_consulta="confirmada")
        self.client.post(reverse("solicitar_consulta"), dados)
        consulta = Consulta.objects.get()
        self.assertEqual(consulta.id_paciente_id, self.paciente.pk)
        self.assertEqual(consulta.status_consulta, "pendente")

    def test_paciente_ve_somente_as_proprias_consultas(self):
        outro = criar_usuario("paciente", 2)
        criar_consulta(self.medico, self.paciente, dias=2)
        criar_consulta(self.medico, outro, dias=3)
        self.entrar_como(self.paciente)
        resposta = self.client.get(reverse("listar_consultas_paciente"))
        self.assertEqual([c.id_paciente_id for c in resposta.context["consultas"]], [self.paciente.pk])

    def test_solicitar_com_medico_inexistente_ou_que_nao_e_medico_nao_grava(self):
        self.entrar_como(self.paciente)
        for id_medico in (99999, self.recep.pk, self.paciente.pk):
            with self.subTest(id_medico=id_medico):
                resposta = self.client.post(reverse("solicitar_consulta"),
                                            self.dados_consulta(id_medico=id_medico))
                self.assertEqual(resposta.status_code, 200)
                self.assertTrue(resposta.context["form"].errors.get("id_medico"))
        self.assertEqual(Consulta.objects.count(), 0)

    def test_data_passada_nao_grava(self):
        self.entrar_como(self.paciente)
        ontem = (timezone.localdate() - timedelta(days=1)).isoformat()
        resposta = self.client.post(reverse("solicitar_consulta"), self.dados_consulta(data_consulta=ontem))
        self.assertContains(resposta, "A data da consulta não pode ser no passado.")
        self.assertEqual(Consulta.objects.count(), 0)

    def test_conflito_de_horario_com_consulta_real_no_banco(self):
        outro = criar_usuario("paciente", 2)
        existente = criar_consulta(self.medico, outro, dias=5, hora="10:00", status="confirmada")
        self.entrar_como(self.paciente)
        resposta = self.client.post(reverse("solicitar_consulta"), self.dados_consulta())
        self.assertContains(resposta, "Esse médico já tem uma consulta nesse dia e horário.")
        self.assertEqual(Consulta.objects.count(), 1)
        # após cancelar a consulta existente, o horário volta a ficar livre
        existente.status_consulta = "cancelada"
        existente.save()
        resposta = self.client.post(reverse("solicitar_consulta"), self.dados_consulta())
        self.assertEqual(resposta.status_code, 302)
        self.assertEqual(Consulta.objects.count(), 2)

    def test_recepcao_aprova_consulta_pendente_update(self):
        consulta = criar_consulta(self.medico, self.paciente)
        self.entrar_como(self.recep)
        resposta = self.client.post(reverse("aprovar_consulta", args=[consulta.pk]))
        self.assertRedirects(resposta, reverse("consultas_pendentes"), fetch_redirect_response=False)
        consulta.refresh_from_db()
        self.assertEqual(consulta.status_consulta, "confirmada")

    def test_aprovar_com_conflito_e_bloqueado_e_a_consulta_continua_pendente(self):
        outro = criar_usuario("paciente", 2)
        criar_consulta(self.medico, outro, dias=3, hora="09:00", status="confirmada")
        pendente = criar_consulta(self.medico, self.paciente, dias=3, hora="09:00")
        self.entrar_como(self.recep)
        resposta = self.client.post(reverse("aprovar_consulta", args=[pendente.pk]), follow=True)
        self.assertContains(resposta, "Não foi possível aprovar")
        pendente.refresh_from_db()
        self.assertEqual(pendente.status_consulta, "pendente")

    def test_lista_de_pendentes_marca_conflito_via_subconsulta_no_banco(self):
        outro = criar_usuario("paciente", 2)
        criar_consulta(self.medico, outro, dias=3, hora="09:00", status="confirmada")
        em_conflito = criar_consulta(self.medico, self.paciente, dias=3, hora="09:00")
        livre = criar_consulta(self.medico, self.paciente, dias=4, hora="09:00")
        self.entrar_como(self.recep)
        resposta = self.client.get(reverse("consultas_pendentes"))
        marcas = {c.pk: c.tem_conflito for c in resposta.context["consultas"]}
        self.assertEqual(marcas, {em_conflito.pk: True, livre.pk: False})

    def test_aprovar_consulta_que_nao_esta_pendente_retorna_404(self):
        consulta = criar_consulta(self.medico, self.paciente, status="confirmada")
        self.entrar_como(self.recep)
        self.assertEqual(self.client.post(reverse("aprovar_consulta", args=[consulta.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("aprovar_consulta", args=[99999])).status_code, 404)

    def test_recepcao_cadastra_edita_e_exclui_consulta(self):
        self.entrar_como(self.recep)
        dados = self.dados_consulta(id_paciente=self.paciente.pk, status_consulta="confirmada")
        self.assertEqual(self.client.post(reverse("cadastrar_consulta"), dados).status_code, 302)  # CREATE
        consulta = Consulta.objects.get()
        self.assertEqual(consulta.status_consulta, "confirmada")

        dados["horario_consulta"] = "11:00"
        dados["status_consulta"] = "realizada"
        self.assertEqual(self.client.post(reverse("editar_consulta", args=[consulta.pk]), dados).status_code, 302)
        consulta.refresh_from_db()  # UPDATE persistido
        self.assertEqual((consulta.horario_consulta.hour, consulta.status_consulta), (11, "realizada"))

        self.assertEqual(self.client.post(reverse("excluir_consulta", args=[consulta.pk])).status_code, 302)
        self.assertFalse(Consulta.objects.filter(pk=consulta.pk).exists())  # DELETE

    def test_editar_ou_excluir_consulta_inexistente_retorna_404(self):
        self.entrar_como(self.recep)
        self.assertEqual(self.client.get(reverse("editar_consulta", args=[99999])).status_code, 404)
        self.assertEqual(self.client.post(reverse("excluir_consulta", args=[99999])).status_code, 404)

    def test_recepcao_edita_sem_conflitar_consigo_mesma(self):
        consulta = criar_consulta(self.medico, self.paciente, hora="09:00", status="confirmada")
        self.entrar_como(self.recep)
        dados = self.dados_consulta(id_paciente=self.paciente.pk, status_consulta="confirmada",
                                    data_consulta=consulta.data_consulta.isoformat(), horario_consulta="09:00",
                                    detalhes_consulta="Retorno")
        self.assertEqual(self.client.post(reverse("editar_consulta", args=[consulta.pk]), dados).status_code, 302)

    def test_medico_ve_somente_as_proprias_consultas_e_so_as_de_hoje_no_painel(self):
        outro_medico = criar_usuario("medico", 2)
        criar_consulta(self.medico, self.paciente, dias=0, hora="08:00", status="confirmada")
        criar_consulta(self.medico, self.paciente, dias=2, hora="08:00", status="confirmada")
        criar_consulta(outro_medico, self.paciente, dias=0, hora="09:00", status="confirmada")
        self.entrar_como(self.medico)
        painel = self.client.get(reverse("home_medico"))
        self.assertEqual(len(painel.context["consultas"]), 1)
        lista = self.client.get(reverse("listar_consultas_medico"))
        self.assertEqual({c.id_medico_id for c in lista.context["consultas"]}, {self.medico.pk})
        self.assertEqual(len(lista.context["consultas"]), 2)

    def test_recepcao_filtra_painel_por_medico_e_ignora_filtro_invalido(self):
        outro_medico = criar_usuario("medico", 2)
        criar_consulta(self.medico, self.paciente, dias=0, hora="08:00", status="confirmada")
        criar_consulta(outro_medico, self.paciente, dias=0, hora="09:00", status="confirmada")
        self.entrar_como(self.recep)
        filtrado = self.client.get(reverse("home_recepcionista"), {"medico": self.medico.pk})
        self.assertEqual(len(filtrado.context["consultas"]), 1)
        for valor in ("abc", "99999", "1 OR 1=1"):
            with self.subTest(valor=valor):
                resposta = self.client.get(reverse("home_recepcionista"), {"medico": valor})
                self.assertEqual(resposta.status_code, 200)
                self.assertEqual(len(resposta.context["consultas"]), 2)


# --------------------------------------------------------------------------- #
# Integridade referencial (FK) direto no banco
# --------------------------------------------------------------------------- #
class IntegridadeReferencialTests(BaseIntegracao):
    def test_consulta_referencia_medico_e_paciente_via_related_name(self):
        consulta = criar_consulta(self.medico, self.paciente)
        self.assertIn(consulta, self.medico.consultas_medico.all())
        self.assertIn(consulta, self.paciente.consultas_paciente.all())

    def test_remover_especialidade_zera_fk_do_medico_set_null(self):
        esp = Especialidade.objects.create(nome_especialidade="Pediatria")
        self.medico.id_especialidade = esp
        self.medico.save()
        esp.delete()
        self.medico.refresh_from_db()
        self.assertIsNone(self.medico.id_especialidade_id)

    def test_consulta_sem_medico_ou_paciente_viola_not_null(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Consulta.objects.create(id_medico_id=None, id_paciente=self.paciente,
                                    data_consulta=timezone.localdate(), horario_consulta="09:00")
