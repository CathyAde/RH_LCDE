"""
forms_carriere.py - Le formulaire du MODULE 5 « Gestion des carrières ».

Un seul formulaire sert pour les 4 types. Les champs propres à un type (durée d'une bonification,
période d'une reconstitution) ne sont gardés que pour ce type ; ceux qui sont obligatoires changent aussi.
"""
from django import forms

from .forms import _champ_date  # même widget « date » que pour les agents
from .forms_personnel import AgentChamp  # champ « matricule de l'agent »
from .models import Agent, Carriere

TYPE_AVANCEMENT = "01"
TYPE_BONIFICATION = "02"
TYPE_RECLASSEMENT = "03"
TYPE_RECONSTITUTION = "04"


class CarriereForm(forms.ModelForm):
    agent = AgentChamp(
        queryset=Agent.objects.all(),
        label="Matricule de l'agent",
        widget=forms.TextInput(attrs={
            "maxlength": "4", "pattern": "0[0-9]{3}", "placeholder": "0080", "inputmode": "numeric",
        }),
        error_messages={"invalid_choice": "Matricule inconnu.", "required": "Le matricule est obligatoire."},
    )

    class Meta:
        model = Carriere
        fields = [
            "agent", "date_effet", "categorie_ancienne", "echelon_ancien", "categorie_nouvelle",
            "echelon_nouveau", "duree_bonification", "periode_debut", "periode_fin",
            "num_decision", "date_decision", "motif", "observations",
        ]
        labels = {
            "date_effet": "Date d'effet",
            "categorie_ancienne": "Ancienne catégorie ou grade",
            "echelon_ancien": "Ancien échelon",
            "categorie_nouvelle": "Nouvelle catégorie ou grade",
            "echelon_nouveau": "Nouvel échelon",
            "duree_bonification": "Durée de la bonification (mois)",
            "periode_debut": "Début de la période reconstituée",
            "periode_fin": "Fin de la période reconstituée",
            "num_decision": "Référence de la décision",
            "date_decision": "Date de signature",
            "motif": "Motif",
            "observations": "Observations",
        }
        widgets = {
            "date_effet": _champ_date(),
            "periode_debut": _champ_date(),
            "periode_fin": _champ_date(),
            "date_decision": _champ_date(),
            "duree_bonification": forms.NumberInput(attrs={"min": "1", "step": "1", "inputmode": "numeric"}),
            "observations": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, type_carriere=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.type_id = type_carriere.pk if type_carriere else None
        f = self.fields

        # Champs réservés à un type : on retire les autres
        if self.type_id != TYPE_BONIFICATION:
            del f["duree_bonification"]
        else:
            f["duree_bonification"].required = True
        if self.type_id != TYPE_RECONSTITUTION:
            del f["periode_debut"]
            del f["periode_fin"]
        else:
            f["periode_debut"].required = True
            f["periode_fin"].required = True

        # Champs obligatoires selon le type
        if self.type_id == TYPE_AVANCEMENT:
            f["echelon_ancien"].required = True
            f["echelon_nouveau"].required = True
        elif self.type_id == TYPE_RECLASSEMENT:
            f["categorie_nouvelle"].required = True

        # L'agent d'un enregistrement existant ne change pas (affiché mais grisé)
        if not self.instance._state.adding:
            f["agent"].disabled = True

    def clean(self):
        """Contrôles qui comparent plusieurs champs."""
        donnees = super().clean()
        debut, fin = donnees.get("periode_debut"), donnees.get("periode_fin")
        if debut and fin and fin < debut:
            self.add_error("periode_fin", "La fin de la période ne peut pas être avant son début.")
        # Un avancement ou un reclassement change la situation : l'ancienne et la nouvelle doivent différer
        if self.type_id in (TYPE_AVANCEMENT, TYPE_RECLASSEMENT):
            ancienne = ((donnees.get("categorie_ancienne") or "").strip().lower(), (donnees.get("echelon_ancien") or "").strip().lower())
            nouvelle = ((donnees.get("categorie_nouvelle") or "").strip().lower(), (donnees.get("echelon_nouveau") or "").strip().lower())
            if any(ancienne) and ancienne == nouvelle:
                raise forms.ValidationError("La nouvelle situation doit être différente de l'ancienne.")
        return donnees