"""
forms_actionsociale.py - Les formulaires du MODULE 3 « Action sociale ».

Un seul formulaire sert pour les 14 écrans (4 types x leurs bénéficiaires). Les champs et les
libellés s'adaptent au type (décès, hospitalisation, frais pharmaceutiques, soins médicaux).
"""
import unicodedata

from django import forms

from .forms import _champ_date  # même widget « date » que pour les agents
from .forms_personnel import AgentChamp  # champ « matricule de l'agent »
from .models import ActionSociale, Agent, MembreFamille

TYPE_DECES = "01"
TYPE_HOSPITALISATION = "02"
TYPE_FRAIS_PHARMA = "03"
TYPE_SOINS = "04"

# Mot par lequel commence le libellé du lien de parenté (T_LIEN_PARENTE) de chaque bénéficiaire
MOT_LIEN = {"C": "conjoint", "E": "enfant", "P": "pere", "M": "mere"}

# Libellés des champs selon le type : (date, établissement, motif, montant)
LIBELLES = {
    TYPE_DECES: ("Date du décès", "Lieu du décès", "Cause ou circonstances", "Montant de l'assistance (FCFA)"),
    TYPE_HOSPITALISATION: ("Date d'entrée", "Établissement", "Motif de l'hospitalisation", "Montant pris en charge (FCFA)"),
    TYPE_FRAIS_PHARMA: ("Date des frais", "Pharmacie", "Nature des frais (ordonnance)", "Montant pris en charge (FCFA)"),
    TYPE_SOINS: ("Date des soins", "Établissement ou praticien", "Nature des soins", "Montant pris en charge (FCFA)"),
}


def _sans_accent(texte):
    return unicodedata.normalize("NFD", texte).encode("ascii", "ignore").decode().lower()


def membres_du_lien(agent, beneficiaire):
    """Les membres de la famille de l'agent qui correspondent au bénéficiaire (ex. ses enfants)."""
    mot = MOT_LIEN[beneficiaire]
    ids = [
        m.pk for m in agent.membres.select_related("lien_parente")
        if _sans_accent(m.lien_parente.libelle_lien_parente).startswith(mot)
    ]
    return MembreFamille.objects.filter(pk__in=ids).select_related("lien_parente")


def _champ_agent(**extra):
    return AgentChamp(
        queryset=Agent.objects.all(),
        label="Matricule de l'agent",
        widget=forms.TextInput(attrs={
            "maxlength": "4", "pattern": "0[0-9]{3}", "placeholder": "0080", "inputmode": "numeric",
        }),
        error_messages={"invalid_choice": "Matricule inconnu.", "required": "Le matricule est obligatoire."},
        **extra,
    )


class ChoixAgentForm(forms.Form):
    """Première étape (conjoint, enfant, père, mère) : on choisit l'agent, puis le membre de sa famille."""

    agent = _champ_agent()


class ActionSocialeForm(forms.ModelForm):
    agent = _champ_agent()

    class Meta:
        model = ActionSociale
        fields = [
            "agent", "membre", "date_evenement", "date_fin", "etablissement",
            "motif", "montant", "reference", "observations",
        ]
        labels = {
            "membre": "Membre de la famille",
            "date_fin": "Date de sortie",
            "reference": "Référence de la pièce justificative",
            "observations": "Observations",
        }
        widgets = {
            "date_evenement": _champ_date(),
            "date_fin": _champ_date(),
            "montant": forms.NumberInput(attrs={"min": "0", "step": "1", "inputmode": "numeric"}),
            "observations": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, type_action=None, beneficiaire="A", membres=None, **kwargs):
        super().__init__(*args, **kwargs)
        type_id = type_action.pk if type_action else None
        lib_date, lib_etab, lib_motif, lib_montant = LIBELLES.get(type_id, LIBELLES[TYPE_SOINS])
        self.fields["date_evenement"].label = lib_date
        self.fields["etablissement"].label = lib_etab
        self.fields["motif"].label = lib_motif
        self.fields["montant"].label = lib_montant

        # La date de sortie n'a de sens que pour une hospitalisation
        if type_id != TYPE_HOSPITALISATION:
            del self.fields["date_fin"]

        # Le membre de la famille (conjoint, enfant...) : seulement ceux de CET agent, du bon lien
        if beneficiaire == "A":
            del self.fields["membre"]
        else:
            champ = self.fields["membre"]
            champ.required = True
            champ.queryset = membres if membres is not None else MembreFamille.objects.none()
            champ.empty_label = "- Choisir -"
            champ.label_from_instance = lambda m: (
                f"{m.nom_membre} {m.pren_membre} (né(e) le {m.date_naissance:%d/%m/%Y})"
            )

        # À la modification, l'agent et le membre ne changent pas (affichés mais grisés)
        if not self.instance._state.adding:
            self.fields["agent"].disabled = True
            if "membre" in self.fields:
                self.fields["membre"].disabled = True

    def clean(self):
        """Contrôle qui compare deux champs (même règle que CK_ACTION_DATES en SQL)."""
        donnees = super().clean()
        debut, fin = donnees.get("date_evenement"), donnees.get("date_fin")
        if debut and fin and fin < debut:
            self.add_error("date_fin", "La date de sortie ne peut pas être avant la date d'entrée.")
        return donnees