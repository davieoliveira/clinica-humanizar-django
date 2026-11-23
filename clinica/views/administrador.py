from django.contrib import messages
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from usuarios.decorators import tipo_requerido
from usuarios.models import Usuario
from clinica.forms import UsuarioAdministrativoForm

TIPOS_USUARIO = {
    "paciente": "Paciente",
    "recepcionista": "Recepcionista",
    "medico": "Médico",
    "administrador": "Administrador",
}


@tipo_requerido("administrador")
def home_administrador(request):
    context = {
        "total_usuarios": Usuario.objects.count(),
        "total_pacientes": Usuario.objects.filter(tipo_usuario="paciente").count(),
        "total_medicos": Usuario.objects.filter(tipo_usuario="medico").count(),
        "total_recepcionistas": Usuario.objects.filter(tipo_usuario="recepcionista").count(),
        "total_administradores": Usuario.objects.filter(tipo_usuario="administrador").count(),
    }
    return render(request, "administrador/home.html", context)


@tipo_requerido("administrador")
def listar_usuarios_administrador(request):
    tipo = request.GET.get("tipo", "")
    usuarios = Usuario.objects.all().order_by("nome_usuario")
    if tipo in TIPOS_USUARIO:
        usuarios = usuarios.filter(tipo_usuario=tipo)
    return render(request, "administrador/usuarios.html", {
        "usuarios": usuarios, "tipos_usuario": TIPOS_USUARIO, "tipo_selecionado": tipo,
    })


@tipo_requerido("administrador")
@require_http_methods(["GET", "POST"])
def cadastrar_usuario_administrador(request, tipo_usuario):
    if tipo_usuario not in TIPOS_USUARIO:
        messages.error(request, "Tipo de usuário inválido.")
        return redirect("administrador_usuarios")

    if request.method == "POST":
        form = UsuarioAdministrativoForm(request.POST, tipo_usuario=tipo_usuario)
        if form.is_valid():
            try:
                form.save()
            except IntegrityError:
                form.add_error(None, "E-mail, CPF ou CRM já cadastrado. Confira os dados e tente novamente.")
            else:
                messages.success(request, f"{TIPOS_USUARIO[tipo_usuario]} cadastrado(a) com sucesso.")
                return redirect("administrador_usuarios")
    else:
        form = UsuarioAdministrativoForm(tipo_usuario=tipo_usuario)

    return render(request, "administrador/cadastrar_usuario.html", {
        "form": form, "tipo_usuario": tipo_usuario,
        "titulo_tipo": TIPOS_USUARIO[tipo_usuario],
    })
