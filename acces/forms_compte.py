"""
forms_compte.py - Formulaires d'inscription et de changement de mot de passe.
"""
from django import forms

from .views import MATRICULE_RE, MSG_FORMAT


def _verifier_force(mot_de_passe):
    """Règle du mot de passe : 8 caractères minimum, au moins une lettre et un chiffre."""
    if len(mot_de_passe) < 8:
        return "Le mot de passe doit comporter au moins 8 caractères."
    if not any(c.isalpha() for c in mot_de_passe) or not any(c.isdigit() for c in mot_de_passe):
        return "Le mot de passe doit contenir au moins une lettre et un chiffre."
    return None


class InscriptionForm(forms.Form):
    matricule = forms.CharField(
        label="Matricule", max_length=4,
        widget=forms.TextInput(attrs={
            "maxlength": "4", "pattern": "0[0-9]{3}", "placeholder": "0080",
            "inputmode": "numeric", "autofocus": True,
        }),
    )
    mot_de_passe = forms.CharField(
        label="Mot de passe (8 caractères minimum, lettres et chiffres)",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    confirmation = forms.CharField(
        label="Confirmer le mot de passe",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_matricule(self):
        matricule = self.cleaned_data["matricule"].strip()
        if not MATRICULE_RE.match(matricule):
            raise forms.ValidationError(MSG_FORMAT)
        return matricule

    def clean(self):
        donnees = super().clean()
        mdp, confirmation = donnees.get("mot_de_passe"), donnees.get("confirmation")
        if mdp:
            erreur = _verifier_force(mdp)
            if erreur:
                self.add_error("mot_de_passe", erreur)
            elif confirmation and mdp != confirmation:
                self.add_error("confirmation", "Les deux mots de passe ne sont pas identiques.")
        return donnees


class ChangerMotDePasseForm(forms.Form):
    ancien = forms.CharField(
        label="Mot de passe actuel",
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password", "autofocus": True}),
    )
    nouveau = forms.CharField(
        label="Nouveau mot de passe (8 caractères minimum, lettres et chiffres)",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    confirmation = forms.CharField(
        label="Confirmer le nouveau mot de passe",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean(self):
        donnees = super().clean()
        ancien, nouveau, confirmation = (
            donnees.get("ancien"), donnees.get("nouveau"), donnees.get("confirmation")
        )
        if nouveau:
            erreur = _verifier_force(nouveau)
            if erreur:
                self.add_error("nouveau", erreur)
            elif ancien and nouveau == ancien:
                self.add_error("nouveau", "Le nouveau mot de passe doit être différent de l'ancien.")
            elif confirmation and nouveau != confirmation:
                self.add_error("confirmation", "Les deux mots de passe ne sont pas identiques.")
        return donnees