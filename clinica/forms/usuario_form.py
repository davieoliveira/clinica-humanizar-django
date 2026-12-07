import re

from django import forms
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password

from usuarios.models import Usuario
from clinica.models import Especialidade


class UsuarioAdministrativoForm(forms.ModelForm):
    email_usuario = forms.EmailField(max_length=150, label="E-mail")
    senha = forms.CharField(label="Senha", widget=forms.PasswordInput, strip=False)
    confirmar_senha = forms.CharField(label="Confirmar senha", widget=forms.PasswordInput, strip=False)

    GENERO_CHOICES = [
        ("", "Prefiro não informar"),
        ("Masculino", "Masculino"),
        ("Feminino", "Feminino"),
        ("Outro", "Outro"),
    ]
    genero_usuario = forms.ChoiceField(choices=GENERO_CHOICES, required=False, label="Gênero")
    id_especialidade = forms.ModelChoiceField(
        queryset=Especialidade.objects.all(), required=False, label="Especialidade",
        empty_label="Selecione uma especialidade"
    )

    class Meta:
        model = Usuario
        fields = ["nome_usuario", "email_usuario", "cpf", "genero_usuario", "crm_usuario", "id_especialidade"]
        labels = {
            "nome_usuario": "Nome completo", "email_usuario": "E-mail",
            "cpf": "CPF", "crm_usuario": "CRM",
        }
        widgets = {
            "nome_usuario": forms.TextInput(attrs={"placeholder": "Nome completo"}),
            "email_usuario": forms.EmailInput(attrs={"placeholder": "nome@exemplo.com"}),
            "cpf": forms.TextInput(attrs={
                "placeholder": "000.000.000-00",
                "maxlength": "14",
                "inputmode": "numeric",
            }),
            "crm_usuario": forms.TextInput(attrs={"placeholder": "Número do CRM"}),
        }

    def __init__(self, *args, tipo_usuario, **kwargs):
        self.tipo_usuario = tipo_usuario
        super().__init__(*args, **kwargs)
        for nome, campo in self.fields.items():
            css_class = "form-select" if isinstance(campo, (forms.ChoiceField, forms.ModelChoiceField)) else "form-control"
            if nome == "cpf":
                css_class = f"{css_class} cpf-mask"
            campo.widget.attrs["class"] = css_class
        if tipo_usuario == "medico":
            self.fields["crm_usuario"].required = True
            self.fields["id_especialidade"].required = True
        else:
            self.fields.pop("crm_usuario")
            self.fields.pop("id_especialidade")

    def clean_nome_usuario(self):
        return self.cleaned_data["nome_usuario"].strip()

    def clean_email_usuario(self):
        email = self.cleaned_data["email_usuario"].strip().lower()
        if Usuario.objects.filter(email_usuario=email).exists():
            raise forms.ValidationError("Já existe um usuário com esse e-mail.")
        return email

    def clean_cpf(self):
        numeros = re.sub(r"\D", "", self.cleaned_data.get("cpf") or "")
        if len(numeros) != 11:
            raise forms.ValidationError("Informe um CPF com 11 números.")

        cpf_formatado = f"{numeros[:3]}.{numeros[3:6]}.{numeros[6:9]}-{numeros[9:]}"

        qs = Usuario.objects.filter(cpf=cpf_formatado)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Já existe um usuário com esse CPF.")

        return cpf_formatado

    def clean_crm_usuario(self):
        crm = (self.cleaned_data.get("crm_usuario") or "").strip()
        if self.tipo_usuario == "medico":
            if not crm:
                raise forms.ValidationError("Informe o CRM do médico.")
            if Usuario.objects.filter(crm_usuario=crm).exists():
                raise forms.ValidationError("Já existe um médico com esse CRM.")
        return crm or None

    def clean(self):
        dados = super().clean()
        senha, confirmar = dados.get("senha"), dados.get("confirmar_senha")
        if senha:
            try:
                validate_password(senha)
            except forms.ValidationError as erro:
                self.add_error("senha", erro)
        if senha and confirmar and senha != confirmar:
            self.add_error("confirmar_senha", "As senhas não conferem.")
        return dados

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.tipo_usuario = self.tipo_usuario
        usuario.senha_usuario = make_password(self.cleaned_data["senha"])
        usuario.genero_usuario = self.cleaned_data.get("genero_usuario") or None
        if self.tipo_usuario != "medico":
            usuario.crm_usuario = None
            usuario.id_especialidade = None
        if commit:
            usuario.save()
        return usuario