import re
from django import forms
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password

from .models import Usuario


class CadastroPacienteForm(forms.ModelForm):

    GENERO_CHOICES = [
        ("", "Prefiro não informar"),
        ("Masculino", "Masculino"),
        ("Feminino", "Feminino"),
        ("Outro", "Outro"),
    ]

    email_usuario = forms.EmailField(max_length=150, label="E-mail")
    genero_usuario = forms.ChoiceField(
        choices=GENERO_CHOICES, required=False, label="Gênero"
    )

    senha = forms.CharField(label="Senha", widget=forms.PasswordInput)
    confirmar_senha = forms.CharField(
        label="Confirmar senha", widget=forms.PasswordInput
    )

    class Meta:
        model = Usuario
        fields = ["nome_usuario", "email_usuario", "cpf", "genero_usuario"]
        labels = {
            "nome_usuario": "Nome completo",
            "cpf": "CPF",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for nome, campo in self.fields.items():
            classe = "form-select" if nome == "genero_usuario" else "form-control"
            if nome == "cpf":
                classe = f"{classe} cpf-mask"
            campo.widget.attrs["class"] = classe

        self.fields["nome_usuario"].widget.attrs["placeholder"] = "Seu nome completo"
        self.fields["email_usuario"].widget.attrs["placeholder"] = "nome@exemplo.com"
        self.fields["cpf"].widget.attrs["placeholder"] = "000.000.000-00"
        self.fields["cpf"].widget.attrs["maxlength"] = "14"
        self.fields["cpf"].widget.attrs["inputmode"] = "numeric"

    def clean_nome_usuario(self):
        return self.cleaned_data["nome_usuario"].strip()

    def clean_email_usuario(self):
        email = self.cleaned_data["email_usuario"].strip().lower()

        if Usuario.objects.filter(email_usuario=email).exists():
            raise forms.ValidationError("Já existe uma conta com esse e-mail.")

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
            raise forms.ValidationError("Já existe uma conta com esse CPF.")

        return cpf_formatado

    def clean(self):
        dados = super().clean()
        senha = dados.get("senha")
        confirmar = dados.get("confirmar_senha")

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

        usuario.senha_usuario = make_password(self.cleaned_data["senha"])
        usuario.tipo_usuario = "paciente"
        usuario.genero_usuario = self.cleaned_data["genero_usuario"] or None
        usuario.crm_usuario = None
        usuario.id_especialidade = None

        if commit:
            usuario.save()

        return usuario