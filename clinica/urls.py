from django.urls import path
from . import views

urlpatterns = [
    # Administrador
    path("administrador/", views.home_administrador, name="home_administrador"),
    path("administrador/usuarios/", views.listar_usuarios_administrador, name="administrador_usuarios"),
    path("administrador/usuarios/cadastrar/<str:tipo_usuario>/", views.cadastrar_usuario_administrador, name="administrador_cadastrar_usuario"),

    # Paciente
    path("paciente/", views.home_paciente, name="home_paciente"),
    path("paciente/consultas/", views.listar_consultas_paciente, name="listar_consultas_paciente"),
    path("paciente/consultas/solicitar/", views.solicitar_consulta, name="solicitar_consulta"),

    # Médico
    path("medico/", views.home_medico, name="home_medico"),
    path("medico/consultas/", views.listar_consultas_medico, name="listar_consultas_medico"),

    # Recepcionista
    path("recepcionista/", views.home_recepcionista, name="home_recepcionista"),
    path("recepcionista/consultas/", views.listar_consultas, name="listar_consultas"),
    path("recepcionista/consultas/cadastrar/", views.cadastrar_consulta, name="cadastrar_consulta"),
    path("recepcionista/consultas/pendentes/", views.listas_consultas_pendentes, name="consultas_pendentes"),
    path("recepcionista/consultas/<int:id_consulta>/aprovar/", views.aprovar_consulta, name="aprovar_consulta"),
    path("recepcionista/consultas/<int:id_consulta>/editar/", views.editar_consulta, name="editar_consulta"),
    path("recepcionista/consultas/<int:id_consulta>/excluir/", views.excluir_consulta, name="excluir_consulta"),
    path("recepcionista/consultas/cadastrar-paciente/", views.cadastrar_paciente, name="cadastrar_paciente"),
]