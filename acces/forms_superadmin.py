"""
forms_superadmin.py - Le formulaire de création / modification d'un utilisateur (super administrateur).

Le super administrateur ne peut attribuer que les rôles « Administrateur » (1) et
« Utilisateur » (2) : le rôle de super administrateur se donne directement dans la base.
"""
from django import forms

from .models import ROLE_ADMIN, ROLE_UTILISATEUR, TypeUser, User
# Même règle du matricule que partout ailleurs : un seul endroit à changer
from .views import MATRICULE_RE, MSG_FORMAT


class UtilisateurForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["id_user", "nom_user", "pren_user", "direction", "fonction", "type_user"]
        labels = {
            "id_user": "Matricule",
            "nom_user": "Nom",
            "pren_user": "Prénom",
            "direction": "Direction",
            "fonction": "Fonction",
            "type_user": "Rôle",
        }
        error_messages = {"id_user": {"unique": "Ce matricule existe déjà."}}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Seuls les rôles « Administrateur » et « Utilisateur » sont proposés
        self.fields["type_user"].queryset = TypeUser.objects.filter(pk__in=[ROLE_ADMIN, ROLE_UTILISATEUR])
        # Le matricule est la clé primaire : on ne le choisit qu'à la création
        if not self.instance._state.adding:
            self.fields["id_user"].disabled = True
        else:
            self.fields["id_user"].widget.attrs.update(
                {"maxlength": "4", "pattern": "0[0-9]{3}", "placeholder": "0101", "inputmode": "numeric"}
            )

    def clean_id_user(self):
        """Contrôle serveur du matricule (le contrôle du navigateur peut être contourné)."""
        matricule = self.cleaned_data["id_user"].strip()
        if not MATRICULE_RE.match(matricule):
            raise forms.ValidationError(MSG_FORMAT)
        return matricule