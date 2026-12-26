"""
forms_document.py - Les formulaires du MODULE 6 « Gestion des documents administratifs ».
"""
from django import forms
from django.core.validators import FileExtensionValidator

from .forms import _champ_date  # même widget « date » que pour les agents
from .forms_personnel import AgentChamp  # champ « matricule de l'agent »
from .models import Agent, Document, DocumentImporte

# Types pour lesquels l'agent est obligatoire (choisi à la première étape)
TYPES_AGENT_REQUIS = ("01", "04", "05")


class ChoixPersonneForm(forms.Form):
    """Actes de naissance et de décès : l'agent lui-même ou un membre de sa famille."""

    concerne = forms.ChoiceField(label="Personne concernée")

    def __init__(self, *args, personnes, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["concerne"].choices = personnes


class DocumentForm(forms.ModelForm):
    agent = AgentChamp(
        queryset=Agent.objects.all(),
        required=False,
        label="Matricule de l'agent",
        widget=forms.TextInput(attrs={
            "maxlength": "4", "pattern": "0[0-9]{3}", "placeholder": "0080", "inputmode": "numeric",
        }),
        error_messages={"invalid_choice": "Matricule inconnu."},
    )

    class Meta:
        model = Document
        fields = [
            "agent", "numero", "date_document", "lieu", "objet", "contenu",
            "signataire_nom", "signataire_fonction",
        ]
        labels = {
            "numero": "Numéro (suggéré, modifiable)",
            "date_document": "Date du document",
            "lieu": "Lieu d'établissement",
            "objet": "Objet",
            "contenu": "Texte du document",
            "signataire_nom": "Nom du signataire",
            "signataire_fonction": "Fonction du signataire",
        }
        widgets = {
            "date_document": _champ_date(),
            "contenu": forms.Textarea(attrs={"rows": 16}),
        }

    def __init__(self, *args, type_document=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.type_id = type_document.pk if type_document else None
        if self.type_id in TYPES_AGENT_REQUIS:
            # L'agent est choisi à la première étape (ou, en modification, ne change pas) : affiché mais grisé
            self.fields["agent"].disabled = True
            self.fields["agent"].required = False
        elif not self.instance._state.adding:
            self.fields["agent"].disabled = True
        else:
            self.fields["agent"].label = "Matricule de l'agent (facultatif)"

    def clean_numero(self):
        """Un numéro n'est utilisé qu'une fois pour un type de document (même règle que UQ_DOCUMENT_NUMERO en SQL)."""
        numero = self.cleaned_data["numero"].strip()
        doublons = Document.objects.filter(type_document_id=self.type_id, numero__iexact=numero)
        if self.instance.pk:
            doublons = doublons.exclude(pk=self.instance.pk)
        if doublons.exists():
            raise forms.ValidationError("Ce numéro est déjà utilisé pour ce type de document.")
        return numero


EXTENSIONS = ["pdf", "jpg", "jpeg", "png", "doc", "docx", "xls", "xlsx"]
TAILLE_MAX = 10 * 1024 * 1024  # 10 Mo


class ImportForm(forms.ModelForm):
    agent = AgentChamp(
        queryset=Agent.objects.all(), required=False, label="Matricule de l'agent (facultatif)",
        widget=forms.TextInput(attrs={"maxlength": "4", "pattern": "0[0-9]{3}", "placeholder": "0080"}),
        error_messages={"invalid_choice": "Matricule inconnu."},
    )

    class Meta:
        model = DocumentImporte
        fields = ["titre", "date_document", "agent", "fichier"]
        labels = {"titre": "Titre", "date_document": "Date du document", "fichier": "Fichier (10 Mo maximum)"}
        widgets = {
            "date_document": _champ_date(),
            "fichier": forms.FileInput(attrs={"accept": ",".join("." + e for e in EXTENSIONS)}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["fichier"].validators.append(FileExtensionValidator(EXTENSIONS))

    def clean_fichier(self):
        fichier = self.cleaned_data["fichier"]
        if fichier.size > TAILLE_MAX:
            raise forms.ValidationError("Le fichier dépasse 10 Mo.")
        return fichier