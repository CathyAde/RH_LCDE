"""
forms_personnel.py - Le formulaire des mouvements du MODULE 2 « Gestion du personnel ».

Un seul formulaire sert pour les 12 types. Les champs propres à un type
(directions pour une mutation, fonction pour une nomination) ne sont gardés
que pour ce type : les autres sont retirés dans __init__.
"""
from django import forms

from .forms import _champ_date  # même widget « date » que pour les agents
from .models import Agent, Mouvement

TYPE_MUTATION = "09"
TYPE_NOMINATION = "10"


class AgentChamp(forms.ModelChoiceField):
    """Champ où l'on tape le matricule de l'agent (au lieu d'une longue liste déroulante)."""

    def to_python(self, value):
        if isinstance(value, str):
            value = value.strip()  # enlève les espaces autour du matricule
        return super().to_python(value)


class MouvementForm(forms.ModelForm):
    agent = AgentChamp(
        queryset=Agent.objects.all(),
        label="Matricule de l'agent",
        widget=forms.TextInput(attrs={
            "maxlength": "4", "pattern": "0[0-9]{3}", "placeholder": "0080", "inputmode": "numeric",
        }),
        error_messages={"invalid_choice": "Matricule inconnu.", "required": "Le matricule est obligatoire."},
    )

    class Meta:
        model = Mouvement
        fields = [
            "agent", "date_debut", "date_fin", "num_decision", "date_decision", "motif",
            "direction_origine", "direction_destination", "fonction_nouvelle", "observations",
        ]
        labels = {
            "date_debut": "Date de début",
            "date_fin": "Date de fin (si connue)",
            "num_decision": "Référence de la décision",
            "date_decision": "Date de signature",
            "motif": "Motif",
            "direction_origine": "Direction d'origine",
            "direction_destination": "Nouvelle direction",
            "fonction_nouvelle": "Nouvelle fonction",
            "observations": "Observations",
        }
        widgets = {
            "date_debut": _champ_date(),
            "date_fin": _champ_date(),
            "date_decision": _champ_date(),
            "observations": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, type_mouvement=None, **kwargs):
        super().__init__(*args, **kwargs)
        type_id = type_mouvement.pk if type_mouvement else None

        # Champs réservés aux mutations
        if type_id == TYPE_MUTATION:
            self.fields["direction_origine"].required = True
            self.fields["direction_destination"].required = True
        else:
            del self.fields["direction_origine"]
            del self.fields["direction_destination"]

        # Champ réservé aux nominations
        if type_id == TYPE_NOMINATION:
            self.fields["fonction_nouvelle"].required = True
        else:
            del self.fields["fonction_nouvelle"]

        # L'agent d'un mouvement existant ne change pas (affiché mais grisé)
        if not self.instance._state.adding:
            self.fields["agent"].disabled = True

    def clean(self):
        """Contrôles qui comparent plusieurs champs (même règle que CK_MOUVEMENT_DATES en SQL)."""
        donnees = super().clean()
        debut, fin = donnees.get("date_debut"), donnees.get("date_fin")
        if debut and fin and fin < debut:
            self.add_error("date_fin", "La date de fin ne peut pas être avant la date de début.")
        origine, destination = donnees.get("direction_origine"), donnees.get("direction_destination")
        if origine and destination and origine == destination:
            self.add_error("direction_destination", "La nouvelle direction doit être différente de l'ancienne.")
        return donnees