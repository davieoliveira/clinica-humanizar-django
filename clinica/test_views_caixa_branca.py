"""Testes unitários das ramificações das views da aplicação clínica.

As consultas ao MariaDB são substituídas por mocks: estes testes verificam
as decisões da camada de apresentação sem depender de uma base real.
"""
from unittest.mock import Mock, patch

from django.db import IntegrityError
from django.test import RequestFactory, SimpleTestCase

from clinica import views


class FakeSession(dict):
    def flush(self):
        self.clear()
        self.flushed = True


class ViewsAdministradorTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def admin_request(self, method="get", path="/administrador/"):
        request = getattr(self.factory, method)(path)
        request.session = FakeSession(usuario_id=1, usuario_tipo="administrador")
        return request

    @patch("clinica.views.administrador.render", return_value="ADMIN")
    @patch("clinica.views.administrador.Usuario.objects")
    def test_home_administrador_calcula_totais(self, manager, render):
        manager.count.return_value = 10
        manager.filter.return_value.count.return_value = 2
        response = views.home_administrador(self.admin_request())
        self.assertEqual(response, "ADMIN")
        self.assertEqual(render.call_args.args[2]["total_usuarios"], 10)
        self.assertEqual(render.call_args.args[2]["total_pacientes"], 2)
        self.assertEqual(manager.filter.call_count, 4)

    @patch("clinica.views.administrador.render", return_value="LISTA")
    @patch("clinica.views.administrador.Usuario.objects")
    def test_listagem_filtra_quando_tipo_e_conhecido(self, manager, render):
        manager.all.return_value.order_by.return_value.filter.return_value = ["usuario"]
        response = views.listar_usuarios_administrador(
            self.admin_request(path="/administrador/usuarios/?tipo=medico")
        )
        self.assertEqual(response, "LISTA")
        manager.all.return_value.order_by.return_value.filter.assert_called_once_with(tipo_usuario="medico")

    @patch("clinica.views.administrador.render", return_value="LISTA")
    @patch("clinica.views.administrador.Usuario.objects")
    def test_listagem_nao_filtra_tipo_invalido(self, manager, render):
        base = manager.all.return_value.order_by.return_value
        request = self.admin_request(path="/administrador/usuarios/?tipo=desconhecido")
        views.listar_usuarios_administrador(request)
        base.filter.assert_not_called()

    @patch("clinica.views.administrador.messages.error")
    @patch("clinica.views.administrador.redirect", return_value="REDIRECT")
    def test_cadastro_rejeita_tipo_desconhecido(self, redirect, erro):
        response = views.cadastrar_usuario_administrador(
            self.admin_request(path="/administrador/usuarios/cadastrar/invalido/"), "invalido"
        )
        self.assertEqual(response, "REDIRECT")
        erro.assert_called_once()
        redirect.assert_called_once_with("administrador_usuarios")

    @patch("clinica.views.administrador.render", return_value="FORM")
    @patch("clinica.views.administrador.UsuarioAdministrativoForm")
    def test_cadastro_get_mostra_formulario(self, form_cls, render):
        response = views.cadastrar_usuario_administrador(
            self.admin_request(path="/administrador/usuarios/cadastrar/paciente/"), "paciente"
        )
        self.assertEqual(response, "FORM")
        form_cls.assert_called_once_with(tipo_usuario="paciente")

    @patch("clinica.views.administrador.messages.success")
    @patch("clinica.views.administrador.redirect", return_value="REDIRECT")
    @patch("clinica.views.administrador.render")
    @patch("clinica.views.administrador.UsuarioAdministrativoForm")
    def test_cadastro_post_valido_salva(self, form_cls, render, redirect, sucesso):
        form = Mock()
        form.is_valid.return_value = True
        form_cls.return_value = form
        response = views.cadastrar_usuario_administrador(
            self.admin_request("post", "/administrador/usuarios/cadastrar/paciente/"), "paciente"
        )
        self.assertEqual(response, "REDIRECT")
        form.save.assert_called_once()
        sucesso.assert_called_once()
        redirect.assert_called_once_with("administrador_usuarios")

    @patch("clinica.views.administrador.render", return_value="FORM")
    @patch("clinica.views.administrador.UsuarioAdministrativoForm")
    def test_cadastro_post_invalido_reexibe_formulario(self, form_cls, render):
        form = Mock()
        form.is_valid.return_value = False
        form_cls.return_value = form
        response = views.cadastrar_usuario_administrador(
            self.admin_request("post", "/administrador/usuarios/cadastrar/paciente/"), "paciente"
        )
        self.assertEqual(response, "FORM")

    @patch("clinica.views.administrador.render", return_value="FORM")
    @patch("clinica.views.administrador.UsuarioAdministrativoForm")
    def test_cadastro_trata_integrity_error(self, form_cls, render):
        form = Mock()
        form.is_valid.return_value = True
        form.save.side_effect = IntegrityError
        form_cls.return_value = form
        response = views.cadastrar_usuario_administrador(
            self.admin_request("post", "/administrador/usuarios/cadastrar/paciente/"), "paciente"
        )
        self.assertEqual(response, "FORM")
        form.add_error.assert_called_once()


class ViewsPacienteTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def patient_request(self, method="get"):
        request = getattr(self.factory, method)("/paciente/consultas/solicitar/")
        request.session = FakeSession(usuario_id=22, usuario_tipo="paciente")
        return request

    @patch("clinica.views.paciente.render", return_value="HOME")
    def test_home_paciente_renderiza(self, render):
        request = self.patient_request()
        self.assertEqual(views.home_paciente(request), "HOME")

    @patch("clinica.views.paciente.render", return_value="CONSULTAS")
    @patch("clinica.views.paciente.Consulta.objects")
    def test_lista_consultas_filtra_pelo_paciente_da_sessao(self, manager, render):
        manager.select_related.return_value.filter.return_value.order_by.return_value = []
        response = views.listar_consultas_paciente(self.patient_request())
        self.assertEqual(response, "CONSULTAS")
        manager.select_related.return_value.filter.assert_called_once_with(id_paciente_id=22)

    @patch("clinica.views.paciente.render", return_value="FORM")
    @patch("clinica.views.paciente.SolicitarConsultaForm")
    def test_solicitar_consulta_get_exibe_form(self, form_cls, render):
        response = views.solicitar_consulta(self.patient_request())
        self.assertEqual(response, "FORM")
        form_cls.assert_called_once_with(paciente_id=22)

    @patch("clinica.views.paciente.render", return_value="FORM")
    @patch("clinica.views.paciente.SolicitarConsultaForm")
    def test_solicitar_consulta_post_invalido_nao_salva(self, form_cls, render):
        form = Mock()
        form.is_valid.return_value = False
        form_cls.return_value = form
        response = views.solicitar_consulta(self.patient_request("post"))
        self.assertEqual(response, "FORM")
        form.save.assert_not_called()

    @patch("clinica.views.paciente.messages.success")
    @patch("clinica.views.paciente.redirect", return_value="CONSULTAS")
    @patch("clinica.views.paciente.SolicitarConsultaForm")
    def test_solicitar_consulta_post_valido_define_paciente_e_status(self, form_cls, redirect, sucesso):
        form = Mock()
        form.is_valid.return_value = True
        consulta = Mock()
        form.save.return_value = consulta
        form_cls.return_value = form
        response = views.solicitar_consulta(self.patient_request("post"))
        self.assertEqual(response, "CONSULTAS")
        self.assertEqual(consulta.id_paciente_id, 22)
        self.assertEqual(consulta.status_consulta, "pendente")
        consulta.save.assert_called_once()
        sucesso.assert_called_once()


class ViewsMedicoTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def doctor_request(self, query=""):
        request = self.factory.get("/medico/" + query)
        request.session = FakeSession(usuario_id=8, usuario_tipo="medico")
        return request

    @patch("clinica.views.medico.render", return_value="HOME")
    @patch("clinica.views.medico.Usuario.objects")
    @patch("clinica.views.medico.Consulta.objects")
    @patch("clinica.views.medico.timezone.localdate", return_value="2026-12-04")
    def test_home_medico_sem_filtro(self, hoje, consulta_manager, usuario_manager, render):
        consultas = Mock()
        consultas.values.return_value = []
        consultas.select_related.return_value.order_by.return_value = consultas
        consulta_manager.filter.return_value = consultas
        pacientes = Mock()
        usuario_manager.filter.return_value.order_by.return_value = pacientes
        response = views.home_medico(self.doctor_request())
        self.assertEqual(response, "HOME")
        self.assertEqual(consulta_manager.filter.call_args.kwargs["id_medico_id"], 8)
        pacientes.filter.assert_not_called()

    @patch("clinica.views.medico.render", return_value="HOME")
    @patch("clinica.views.medico.Usuario.objects")
    @patch("clinica.views.medico.Consulta.objects")
    @patch("clinica.views.medico.timezone.localdate", return_value="2026-12-04")
    def test_home_medico_aplica_filtro_de_paciente_existente(self, hoje, consulta_manager, usuario_manager, render):
        consultas = Mock()
        consultas.values.return_value = []
        consultas.select_related.return_value.order_by.return_value = consultas
        consulta_manager.filter.return_value = consultas
        pacientes = Mock()
        pacientes.filter.return_value.exists.return_value = True
        usuario_manager.filter.return_value.order_by.return_value = pacientes
        response = views.home_medico(self.doctor_request("?paciente=22"))
        self.assertEqual(response, "HOME")
        consultas.filter.assert_called_once_with(id_paciente_id=22)

    @patch("clinica.views.medico.render", return_value="HOME")
    @patch("clinica.views.medico.Usuario.objects")
    @patch("clinica.views.medico.Consulta.objects")
    @patch("clinica.views.medico.timezone.localdate", return_value="2026-12-04")
    def test_home_medico_ignora_paciente_inexistente_e_valor_nao_numerico(self, hoje, consulta_manager, usuario_manager, render):
        consultas = Mock()
        consultas.values.return_value = []
        consultas.select_related.return_value.order_by.return_value = consultas
        consulta_manager.filter.return_value = consultas
        pacientes = Mock()
        pacientes.filter.return_value.exists.return_value = False
        usuario_manager.filter.return_value.order_by.return_value = pacientes
        views.home_medico(self.doctor_request("?paciente=999"))
        consultas.filter.assert_not_called()
        views.home_medico(self.doctor_request("?paciente=abc"))

    @patch("clinica.views.medico.render", return_value="CONSULTAS")
    @patch("clinica.views.medico.Consulta.objects")
    def test_lista_consultas_medico_filtra_medico_logado(self, manager, render):
        manager.select_related.return_value.filter.return_value.order_by.return_value = []
        response = views.listar_consultas_medico(self.doctor_request())
        self.assertEqual(response, "CONSULTAS")
        manager.select_related.return_value.filter.assert_called_once_with(id_medico_id=8)

class ViewsRecepcionistaTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def receptionist_request(self, method="get", path="/recepcionista/"):
        request = getattr(self.factory, method)(path)
        request.session = FakeSession(usuario_id=4, usuario_tipo="recepcionista")
        return request

    @patch("clinica.views.recepcionista.render", return_value="HOME")
    @patch("clinica.views.recepcionista.Usuario.objects")
    @patch("clinica.views.recepcionista.Consulta.objects")
    @patch("clinica.views.recepcionista.timezone.localdate", return_value="2026-12-04")
    def test_home_sem_filtro_de_medico(self, hoje, consulta_manager, usuario_manager, render):
        consultas = Mock()
        consultas.select_related.return_value.order_by.return_value = consultas
        consulta_manager.filter.return_value = consultas
        medicos = Mock()
        usuario_manager.filter.return_value.order_by.return_value = medicos
        self.assertEqual(views.home_recepcionista(self.receptionist_request()), "HOME")
        consultas.filter.assert_not_called()

    @patch("clinica.views.recepcionista.render", return_value="HOME")
    @patch("clinica.views.recepcionista.Usuario.objects")
    @patch("clinica.views.recepcionista.Consulta.objects")
    @patch("clinica.views.recepcionista.timezone.localdate", return_value="2026-12-04")
    def test_home_filtra_medico_existente(self, hoje, consulta_manager, usuario_manager, render):
        consultas = Mock()
        consultas.select_related.return_value.order_by.return_value = consultas
        consulta_manager.filter.return_value = consultas
        medicos = Mock()
        medicos.filter.return_value.exists.return_value = True
        usuario_manager.filter.return_value.order_by.return_value = medicos
        request = self.receptionist_request(path="/recepcionista/?medico=9")
        self.assertEqual(views.home_recepcionista(request), "HOME")
        consultas.filter.assert_called_once_with(id_medico_id=9)

    @patch("clinica.views.recepcionista.render", return_value="HOME")
    @patch("clinica.views.recepcionista.Usuario.objects")
    @patch("clinica.views.recepcionista.Consulta.objects")
    @patch("clinica.views.recepcionista.timezone.localdate", return_value="2026-12-04")
    def test_home_ignora_medico_inexistente_ou_filtro_nao_numerico(self, hoje, consulta_manager, usuario_manager, render):
        consultas = Mock()
        consultas.select_related.return_value.order_by.return_value = consultas
        consulta_manager.filter.return_value = consultas
        medicos = Mock()
        medicos.filter.return_value.exists.return_value = False
        usuario_manager.filter.return_value.order_by.return_value = medicos
        views.home_recepcionista(self.receptionist_request(path="/recepcionista/?medico=999"))
        consultas.filter.assert_not_called()
        views.home_recepcionista(self.receptionist_request(path="/recepcionista/?medico=abc"))

    @patch("clinica.views.recepcionista.get_object_or_404")
    @patch("clinica.views.recepcionista.Consulta.objects")
    @patch("clinica.views.recepcionista.messages.error")
    @patch("clinica.views.recepcionista.redirect", return_value="PENDENTES")
    def test_aprovar_consulta_bloqueia_conflito(self, redirect, erro, manager, obter):
        consulta = Mock(id_medico_id=2, data_consulta="2026-12-10", horario_consulta="09:00", id_consulta=5)
        consulta.id_paciente.nome_usuario = "Paciente"
        obter.return_value = consulta
        manager.filter.return_value.exclude.return_value.exists.return_value = True
        response = views.aprovar_consulta(self.receptionist_request("post"), 5)
        self.assertEqual(response, "PENDENTES")
        erro.assert_called_once()
        consulta.save.assert_not_called()

    @patch("clinica.views.recepcionista.get_object_or_404")
    @patch("clinica.views.recepcionista.Consulta.objects")
    @patch("clinica.views.recepcionista.messages.success")
    @patch("clinica.views.recepcionista.redirect", return_value="PENDENTES")
    def test_aprovar_consulta_confirma_quando_nao_ha_conflito(self, redirect, sucesso, manager, obter):
        consulta = Mock(id_medico_id=2, data_consulta="2026-12-10", horario_consulta="09:00", id_consulta=5)
        consulta.id_paciente.nome_usuario = "Paciente"
        obter.return_value = consulta
        manager.filter.return_value.exclude.return_value.exists.return_value = False
        response = views.aprovar_consulta(self.receptionist_request("post"), 5)
        self.assertEqual(response, "PENDENTES")
        self.assertEqual(consulta.status_consulta, "confirmada")
        consulta.save.assert_called_once_with(update_fields=["status_consulta"])
        sucesso.assert_called_once()

    @patch("clinica.views.recepcionista.render", return_value="FORM")
    @patch("clinica.views.recepcionista.ConsultaForm")
    def test_cadastrar_consulta_get(self, form_cls, render):
        self.assertEqual(views.cadastrar_consulta(self.receptionist_request()), "FORM")
        form_cls.assert_called_once_with()

    @patch("clinica.views.recepcionista.render", return_value="FORM")
    @patch("clinica.views.recepcionista.ConsultaForm")
    def test_cadastrar_consulta_post_invalido(self, form_cls, render):
        form = Mock()
        form.is_valid.return_value = False
        form_cls.return_value = form
        self.assertEqual(views.cadastrar_consulta(self.receptionist_request("post")), "FORM")
        form.save.assert_not_called()

    @patch("clinica.views.recepcionista.messages.success")
    @patch("clinica.views.recepcionista.redirect", return_value="AGENDA")
    @patch("clinica.views.recepcionista.ConsultaForm")
    def test_cadastrar_consulta_post_valido(self, form_cls, redirect, sucesso):
        form = Mock()
        form.is_valid.return_value = True
        form_cls.return_value = form
        self.assertEqual(views.cadastrar_consulta(self.receptionist_request("post")), "AGENDA")
        form.save.assert_called_once()
        sucesso.assert_called_once()

    @patch("clinica.views.recepcionista.get_object_or_404")
    @patch("clinica.views.recepcionista.messages.success")
    @patch("clinica.views.recepcionista.redirect", return_value="AGENDA")
    def test_excluir_consulta_remove_registro(self, redirect, sucesso, obter):
        consulta = Mock()
        obter.return_value = consulta
        self.assertEqual(views.excluir_consulta(self.receptionist_request("post"), 12), "AGENDA")
        consulta.delete.assert_called_once()
        sucesso.assert_called_once()
