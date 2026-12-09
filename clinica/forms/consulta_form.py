from django import forms
from django.utils import timezone
from usuarios.models import Usuario
from ..models import Consulta


# Expediente da clínica: consultas em horas cheias, das 07:00 às 18:00 (inclusive).
HORA_INICIO_ATENDIMENTO = 7
HORA_FIM_ATENDIMENTO = 18


class ConsultaForm(forms.ModelForm):
    STATUS_CHOICES = [
        ("pendente", "Pendente"),
        ("confirmada", "Confirmada"),
        ("realizada", "Realizada"),
        ("cancelada", "Cancelada"),
    ]

    status_consulta = forms.ChoiceField(
        choices=STATUS_CHOICES,
        initial="confirmada",
        label="Status",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = Consulta
        fields = [
            "id_paciente",
            "id_medico",
            "data_consulta",
            "horario_consulta",
            "status_consulta",
            "detalhes_consulta",
        ]
        labels = {
            "id_paciente": "Paciente",
            "id_medico": "Médico",
            "data_consulta": "Data",
            "horario_consulta": "Horário",
            "detalhes_consulta": "Detalhes",
        }
        widgets = {
            "id_paciente": forms.Select(attrs={"class": "form-select"}),
            "id_medico": forms.Select(attrs={"class": "form-select"}),
            "data_consulta": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"type": "date", "class": "form-control"},
            ),
            "horario_consulta": forms.Select(
                choices=[(f"{h:02d}:00", f"{h:02d}:00") for h in range(HORA_INICIO_ATENDIMENTO, HORA_FIM_ATENDIMENTO + 1)],
                attrs={"class": "form-select"},
            ),
            "detalhes_consulta": forms.Textarea(
                attrs={"rows": 3, "class": "form-control"}
            ),
        }

    def __init__(self, *args, paciente_id=None, **kwargs):
        super().__init__(*args, **kwargs)

        # Só filtra pacientes se o campo existir no formulário (na recepção)
        if "id_paciente" in self.fields:
            self.fields["id_paciente"].queryset = Usuario.objects.filter(
                tipo_usuario="paciente"
            ).order_by("nome_usuario")

        self.fields["id_medico"].queryset = Usuario.objects.filter(
            tipo_usuario="medico"
        ).order_by("nome_usuario")

        # Para formatar input
        self.fields["id_medico"].empty_label = "Selecione um médico"
        
        # Para formatar opções do input com especialidade do médico e seu nome
        self.fields["id_medico"].label_from_instance = (
            lambda m: (
                f"Dr(a). {m.nome_usuario} — {m.id_especialidade.nome_especialidade}"
                if m.id_especialidade
                else f"Dr(a). {m.nome_usuario}"
            )
        )

    def clean_horario_consulta(self):
        # O <select> só oferece 07:00-18:00, mas o servidor não pode confiar no navegador:
        # uma requisição montada à mão poderia enviar 03:00 ou 10:30 (DEF-01).
        horario = self.cleaned_data["horario_consulta"]
        fora_da_hora_cheia = horario.minute != 0 or horario.second != 0
        fora_do_expediente = not (
            HORA_INICIO_ATENDIMENTO <= horario.hour <= HORA_FIM_ATENDIMENTO
        )
        if fora_da_hora_cheia or fora_do_expediente:
            raise forms.ValidationError(
                "Escolha um horário entre 07:00 e 18:00, em horas cheias."
            )
        return horario

    def clean(self):
        dados = super().clean()

        medico = dados.get("id_medico")
        data = dados.get("data_consulta")
        horario = dados.get("horario_consulta")
        status = dados.get("status_consulta")

        # Bloqueia datas no passado ao criar uma nova consulta
        if not self.instance.pk and data and data < timezone.localdate():
            raise forms.ValidationError(
                "A data da consulta não pode ser no passado."
            )

        # Se o horário já está ocupado por outra consulta, bloqueia (ver se vou por esse caminho ou se deixo o recepcionista resolver isso)
        if medico and data and horario and status != "cancelada":
            conflito = (
                Consulta.objects
                .filter(id_medico=medico, data_consulta=data, horario_consulta=horario)
                .exclude(status_consulta="cancelada")
                .exclude(pk=self.instance.pk)
            )
            if conflito.exists():
                raise forms.ValidationError(
                    "Esse médico já tem uma consulta nesse dia e horário."
                )

        return dados


class SolicitarConsultaForm(ConsultaForm):
    status_consulta = None  # Remove o campo de status para o paciente (recepcinista que manipula isso)

    class Meta(ConsultaForm.Meta):
        fields = [
            "id_medico",
            "data_consulta",
            "horario_consulta",
            "detalhes_consulta",
        ]