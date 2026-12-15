"""
forms_formation.py - Les formulaires du MODULE 4 « Gestion des formations ».

Deux formulaires : une formation professionnelle (suivie par un agent) et un stage d'étudiant
(le stagiaire est une personne extérieure, son identité est saisie dans le formulaire).
"""
from django import forms

from .forms import _champ_date  # même widget « date » que pour les agents
from .forms_personnel import AgentChamp  # champ « matricule de l'agent »
from .models import Agent, Formation, Stage

_ATTRS_MATRICULE = {"maxlength": "4", "pattern": "0[0-9]{3}", "placeholder": "0080", "inputmode": "numeric"}


class FormationForm(forms.ModelForm):
    agent = AgentChamp(
        queryset=Agent.objects.all(),
        label="Matricule de l'agent",
        widget=forms.TextInput(attrs=_ATTRS_MATRICULE),
        error_messages={"invalid_choice": "Matricule inconnu.", "required": "Le matricule est obligatoire."},
    )

    class Meta:
        model = Formation
        fields = [
            "agent", "intitule", "organisme", "lieu", "date_debut", "date_fin",
            "cout", "diplome", "reference", "observations",
        ]
        labels = {
            "intitule": "Intitulé de la formation",
            "organisme": "Organisme de formation",
            "lieu": "Lieu",
            "date_debut": "Date de début",
            "date_fin": "Date de fin (si connue)",
            "cout": "Coût (FCFA)",
            "diplome": "Diplôme ou attestation obtenu(e)",
            "reference": "Référence de la décision",
            "observations": "Observations",
        }
        widgets = {
            "date_debut": _champ_date(),
            "date_fin": _champ_date(),
            "cout": forms.NumberInput(attrs={"min": "0", "step": "1", "inputmode": "numeric"}),
            "observations": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # L'agent d'une formation existante ne change pas (affiché mais grisé)
        if not self.instance._state.adding:
            self.fields["agent"].disabled = True

    def clean(self):
        """Contrôle qui compare deux champs (même règle que CK_FORMATION_DATES en SQL)."""
        donnees = super().clean()
        debut, fin = donnees.get("date_debut"), donnees.get("date_fin")
        if debut and fin and fin < debut:
            self.add_error("date_fin", "La date de fin ne peut pas être avant la date de début.")
        return donnees


class StageForm(forms.ModelForm):
    # Le tuteur est un agent de l'entreprise : on saisit son matricule (facultatif)
    tuteur = AgentChamp(
        queryset=Agent.objects.all(),
        required=False,
        label="Matricule du tuteur (si connu)",
        widget=forms.TextInput(attrs=_ATTRS_MATRICULE),
        error_messages={"invalid_choice": "Matricule inconnu."},
    )

    class Meta:
        model = Stage
        fields = [
            "nom_stagiaire", "pren_stagiaire", "sexe", "telephone", "email",
            "etablissement", "filiere", "niveau", "direction", "tuteur",
            "date_debut", "date_fin", "theme", "gratification", "reference", "observations",
        ]
        labels = {
            "nom_stagiaire": "Nom du stagiaire",
            "pren_stagiaire": "Prénom du stagiaire",
            "sexe": "Sexe",
            "telephone": "Téléphone",
            "email": "Email",
            "etablissement": "Établissement d'origine",
            "filiere": "Filière",
            "niveau": "Niveau d'études (ex. Licence 3)",
            "direction": "Direction d'accueil",
            "date_debut": "Date de début",
            "date_fin": "Date de fin",
            "theme": "Thème ou sujet du stage",
            "gratification": "Gratification (FCFA)",
            "reference": "Référence de la convention",
            "observations": "Observations",
        }
        widgets = {
            "date_debut": _champ_date(),
            "date_fin": _champ_date(),
            "gratification": forms.NumberInput(attrs={"min": "0", "step": "1", "inputmode": "numeric"}),
            "observations": forms.Textarea(attrs={"rows": 3}),
        }

    def clean(self):
        """Contrôle qui compare deux champs (même règle que CK_STAGE_DATES en SQL)."""
        donnees = super().clean()
        debut, fin = donnees.get("date_debut"), donnees.get("date_fin")
        if debut and fin and fin < debut:
            self.add_error("date_fin", "La date de fin ne peut pas être avant la date de début.")
        return donnees