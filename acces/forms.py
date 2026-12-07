"""
forms.py - Les « formulaires » du module 1.

Un ModelForm fabrique automatiquement un formulaire à partir d'un modèle :
Django sait quels champs afficher, leur type, s'ils sont obligatoires, et il
vérifie les données saisies (format, longueur, champ vide...) avant d'enregistrer.
Cela évite d'écrire à la main chaque <input> et chaque contrôle.
"""
from django import forms

from .models import Agent, MembreFamille
# On réutilise la règle du matricule définie dans views.py : un seul endroit à changer
from .views import MATRICULE_RE, MSG_FORMAT

# Widget « date » : le navigateur affiche un calendrier.
# format="%Y-%m-%d" : c'est le format que ce champ HTML exige pour réafficher une date existante.
def _champ_date():
    return forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class AgentForm(forms.ModelForm):
    class Meta:
        model = Agent
        # On liste uniquement les champs que l'utilisateur remplit.
        # Les colonnes d'audit (cree_par, date_modification...) sont remplies par la vue.
        fields = [
            "id_agent", "nom_agent", "pren_agent", "sexe", "date_naissance",
            "lieu_naissance", "nationalite", "situation_familiale",
            "direction", "fonction", "date_entree", "telephone", "email", "adresse",
        ]
        # labels : le texte affiché devant chaque champ
        labels = {
            "id_agent": "Matricule",
            "nom_agent": "Nom",
            "pren_agent": "Prénom",
            "sexe": "Sexe",
            "date_naissance": "Date de naissance",
            "lieu_naissance": "Lieu de naissance",
            "nationalite": "Nationalité",
            "situation_familiale": "Situation familiale",
            "direction": "Direction",
            "fonction": "Fonction",
            "date_entree": "Date d'entrée",
            "telephone": "Téléphone",
            "email": "Email",
            "adresse": "Adresse",
        }
        widgets = {"date_naissance": _champ_date(), "date_entree": _champ_date()}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Le matricule est la clé primaire : on ne peut le choisir qu'à la création.
        # _state.adding est vrai pour un nouvel agent, faux pour un agent déjà en base.
        if not self.instance._state.adding:
            # disabled : champ affiché mais grisé, et sa valeur ne peut pas être changée
            self.fields["id_agent"].disabled = True
        else:
            # pattern/maxlength : le navigateur contrôle déjà le format avant l'envoi
            self.fields["id_agent"].widget.attrs.update(
                {"maxlength": "4", "pattern": "0[0-9]{3}", "placeholder": "0080"}
            )

    def clean_id_agent(self):
        """Contrôle serveur du matricule (le contrôle du navigateur peut être contourné)."""
        matricule = self.cleaned_data["id_agent"].strip()
        if not MATRICULE_RE.match(matricule):
            raise forms.ValidationError(MSG_FORMAT)
        return matricule

    def clean(self):
        """Contrôle qui compare deux champs (même règle que CK_AGENT_DATES en SQL)."""
        donnees = super().clean()
        naissance, entree = donnees.get("date_naissance"), donnees.get("date_entree")
        if naissance and entree and naissance >= entree:
            raise forms.ValidationError(
                "La date de naissance doit être antérieure à la date d'entrée."
            )
        return donnees


class MembreForm(forms.ModelForm):
    class Meta:
        model = MembreFamille
        # « agent » n'est pas dans la liste : la vue le renseigne d'après l'adresse
        fields = ["lien_parente", "nom_membre", "pren_membre", "sexe", "date_naissance", "a_charge"]
        labels = {
            "lien_parente": "Lien de parenté",
            "nom_membre": "Nom",
            "pren_membre": "Prénom",
            "sexe": "Sexe",
            "date_naissance": "Date de naissance",
            "a_charge": "À la charge de l'agent",
        }
        widgets = {"date_naissance": _champ_date()}
