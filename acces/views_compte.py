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
from .views import MATRICULE_RE, MSG_FORMAT, _trouver, _utilisateur_connecte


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
        elif not utilisateur.actif:
            formulaire.add_error("matricule", "Ce compte est désactivé. Contactez l'administrateur.")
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


def changer_mot_de_passe(request):
    """
    Écran « changement de mot de passe » (d'après le PDF) : matricule, nom, prénom,
    ancien mot de passe, nouveau mot de passe (x2).
    - Connecté : le matricule est celui de la session (on ne peut pas en choisir un autre).
    - Non connecté : on saisit le matricule, puis on le valide pour afficher le nom et le prénom.
    """
    connecte = _utilisateur_connecte(request)
    erreur, cible = None, None

    if connecte:
        matricule = connecte.id_user
    elif request.method == "POST":
        matricule = request.POST.get("matricule", "").strip()
    else:
        matricule = request.GET.get("matricule", "").strip()

    if matricule:
        if not MATRICULE_RE.match(matricule):
            erreur = MSG_FORMAT
        else:
            cible = _trouver(matricule)
            if cible is None:
                erreur = "Matricule inconnu."
            elif not Compte.objects.filter(pk=matricule).exists():
                erreur = "Aucun compte pour ce matricule : créez-le d'abord (Créer mon compte)."
                cible = None

    formulaire = ChangerMotDePasseForm(request.POST or None) if cible else None
    if cible and request.method == "POST" and formulaire.is_valid():
        compte = Compte.objects.get(pk=matricule)
        if not check_password(formulaire.cleaned_data["ancien"], compte.mot_de_passe):
            formulaire.add_error("ancien", "Mot de passe actuel incorrect.")
        else:
            compte.mot_de_passe = make_password(formulaire.cleaned_data["nouveau"])
            compte.modifie_par = f"{cible.nom_user} {cible.pren_user}"
            compte.date_modification = timezone.now()
            compte.save()
            messages.success(request, "Mot de passe modifié.")
            return redirect("accueil" if connecte else "connexion")

    return render(
        request,
        "acces/mot_de_passe.html",
        {"connecte": connecte, "matricule": matricule, "cible": cible, "form": formulaire, "erreur": erreur},
    )