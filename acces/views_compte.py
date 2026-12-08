"""
views_compte.py - Inscription et changement de mot de passe.
"""
from django.contrib import messages
from django.contrib.auth.hashers import check_password, make_password
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.utils import timezone

from .forms_compte import ChangerMotDePasseForm, InscriptionForm
from .models import Compte
from .views import _trouver, connecte_requis


def inscription(request):
    """
    Création du compte : le matricule doit exister dans T_USER (créé par l'administration)
    et ne doit pas déjà avoir de compte.
    """
    formulaire = InscriptionForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        matricule = formulaire.cleaned_data["matricule"]
        utilisateur = _trouver(matricule)
        if utilisateur is None:
            formulaire.add_error("matricule", "Matricule inconnu.")
        elif Compte.objects.filter(pk=matricule).exists():
            formulaire.add_error("matricule", "Un compte existe déjà pour ce matricule.")
        else:
            try:
                # create() fait toujours un INSERT : jamais d'écrasement d'un compte existant.
                # La clé primaire de T_COMPTE bloque aussi un doublon si deux envois arrivent en même temps.
                Compte.objects.create(
                    user=utilisateur,
                    mot_de_passe=make_password(formulaire.cleaned_data["mot_de_passe"]),
                    cree_par=f"{utilisateur.nom_user} {utilisateur.pren_user}",
                )
            except IntegrityError:
                formulaire.add_error("matricule", "Un compte existe déjà pour ce matricule.")
            else:
                messages.success(request, "Compte créé. Vous pouvez maintenant vous connecter.")
                return redirect("connexion")
    return render(
        request,
        "acces/formulaire.html",
        {"titre": "Créer mon compte", "form": formulaire, "retour": "connexion", "retour_args": []},
    )


@connecte_requis
def changer_mot_de_passe(request, utilisateur):
    """Changement du mot de passe de l'utilisateur connecté (il doit donner l'ancien)."""
    compte = Compte.objects.filter(pk=utilisateur.pk).first()
    if compte is None:  # session ouverte avant la mise en place des comptes
        request.session.flush()
        return redirect("connexion")

    formulaire = ChangerMotDePasseForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        if not check_password(formulaire.cleaned_data["ancien"], compte.mot_de_passe):
            formulaire.add_error("ancien", "Mot de passe actuel incorrect.")
        else:
            compte.mot_de_passe = make_password(formulaire.cleaned_data["nouveau"])
            compte.modifie_par = f"{utilisateur.nom_user} {utilisateur.pren_user}"
            compte.date_modification = timezone.now()
            compte.save()
            messages.success(request, "Mot de passe modifié.")
            return redirect("accueil")
    return render(
        request,
        "acces/formulaire.html",
        {"titre": "Changer mon mot de passe", "form": formulaire, "retour": "accueil", "retour_args": []},
    )