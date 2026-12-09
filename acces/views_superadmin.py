"""
views_superadmin.py - Les vues du SUPER ADMINISTRATEUR.

Le super administrateur crée les administrateurs et les utilisateurs (table T_USER),
les modifie, réinitialise leur compte (mot de passe oublié), les désactive / réactive,
et supprime ceux qui n'ont jamais créé de compte.
"""
from functools import wraps

from django.contrib import messages
from django.db import Error, transaction
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms_superadmin import UtilisateurForm
from .models import ROLES_ADMIN, Acces, Compte, Module, User
from .views import MODULE_PARAMETRAGE, connecte_requis
# On réutilise l'enregistrement avec colonnes d'audit déjà écrit pour le module 1
from .views_agents import _auteur, _enregistrer


def super_admin_requis(vue):
    """
    DÉCORATEUR : comme connecte_requis, mais réserve la vue au super administrateur.
    Tout autre utilisateur est renvoyé vers l'accueil avec un message d'erreur.
    """

    @connecte_requis  # d'abord : vérifier qu'une session est ouverte
    @wraps(vue)
    def enveloppe(request, utilisateur, *args, **kwargs):
        if not utilisateur.est_super_admin:
            messages.error(request, "Cet écran est réservé au super administrateur.")
            return redirect("accueil")
        return vue(request, utilisateur, *args, **kwargs)

    return enveloppe


def _initialiser_acces(cible, auteur):
    """
    Crée dans T_ACCES une ligne « refusé » (0) pour chaque module du nouvel utilisateur,
    s'il n'en a pas déjà. Un administrateur lui donnera ensuite ses accès (module 7).
    Le module 7 est exclu : il dépend du rôle, pas de T_ACCES.
    Retourne False si l'écriture a échoué.
    """
    existants = set(Acces.objects.filter(user=cible).values_list("module_id", flat=True))
    try:
        for m in Module.objects.exclude(pk=MODULE_PARAMETRAGE):
            if m.pk not in existants:
                Acces.objects.create(user=cible, module=m, autorise=False, cree_par=_auteur(auteur))
    except Error:
        return False
    return True


# ---------------------------------------------------------------------------
# LISTE DES UTILISATEURS (avec recherche et chiffres clés)
# ---------------------------------------------------------------------------

@super_admin_requis
def utilisateurs_liste(request, utilisateur):
    """Liste des utilisateurs ; la recherche filtre sur matricule, nom ou prénom."""
    q = request.GET.get("q", "").strip()
    utilisateurs = User.objects.select_related("direction", "fonction", "type_user")
    if q:
        utilisateurs = utilisateurs.filter(
            Q(id_user__icontains=q) | Q(nom_user__icontains=q) | Q(pren_user__icontains=q)
        )

    # Matricules qui ont déjà créé leur compte (T_COMPTE)
    avec_compte = set(Compte.objects.values_list("pk", flat=True))
    lignes = list(utilisateurs)
    for u in lignes:
        u.a_compte = u.id_user in avec_compte  # petite info en plus, utilisée par le template

    # Chiffres clés (sur tous les utilisateurs, pas seulement ceux de la recherche)
    roles = list(User.objects.values_list("type_user_id", flat=True))
    stats = {
        "total": len(roles),
        "admins": sum(1 for r in roles if r in ROLES_ADMIN),
        "comptes": len(avec_compte),
        "sans_compte": len(roles) - len(avec_compte),
        "inactifs": User.objects.filter(actif=False).count(),
    }
    return render(
        request,
        "acces/utilisateurs_liste.html",
        {"utilisateur": utilisateur, "utilisateurs": lignes, "q": q, "stats": stats},
    )


# ---------------------------------------------------------------------------
# CRÉER / MODIFIER UN UTILISATEUR
# ---------------------------------------------------------------------------

@super_admin_requis
def utilisateur_creer(request, utilisateur):
    """Formulaire de création d'un administrateur ou d'un utilisateur."""
    formulaire = UtilisateurForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        nouveau = _enregistrer(formulaire, utilisateur)
        if _initialiser_acces(nouveau, utilisateur):
            messages.success(
                request,
                f"Utilisateur {nouveau.id_user} créé. Il peut maintenant créer son compte (Créer mon compte).",
            )
        else:
            messages.error(
                request,
                f"Utilisateur {nouveau.id_user} créé, mais ses accès n'ont pas pu être initialisés dans T_ACCES.",
            )
        return redirect("utilisateurs_liste")
    return render(
        request,
        "acces/formulaire.html",
        {"titre": "Nouvel utilisateur", "form": formulaire, "retour": "utilisateurs_liste", "retour_args": []},
    )


@super_admin_requis
def utilisateur_modifier(request, utilisateur, id_user):
    """Modification d'un utilisateur (le matricule est verrouillé)."""
    cible = get_object_or_404(User, pk=id_user)
    if cible.est_super_admin:
        messages.error(request, "Le compte d'un super administrateur ne se modifie pas ici.")
        return redirect("utilisateurs_liste")
    formulaire = UtilisateurForm(request.POST or None, instance=cible)
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, f"Utilisateur {cible.id_user} modifié.")
        return redirect("utilisateurs_liste")
    return render(
        request,
        "acces/formulaire.html",
        {
            "titre": f"Modifier l'utilisateur {cible.id_user}",
            "form": formulaire,
            "retour": "utilisateurs_liste",
            "retour_args": [],
        },
    )


# ---------------------------------------------------------------------------
# RÉINITIALISER UN COMPTE (mot de passe oublié)
# ---------------------------------------------------------------------------

@require_POST  # une action qui modifie des données ne passe jamais par un simple lien (GET)
@super_admin_requis
def utilisateur_reinitialiser(request, utilisateur, id_user):
    """
    Supprime le compte (T_COMPTE) de l'utilisateur : son mot de passe est effacé et il peut
    en créer un nouveau avec « Créer mon compte ». Sa fiche (T_USER) et ses accès ne changent pas.
    """
    cible = get_object_or_404(User, pk=id_user)
    if cible.est_super_admin:
        messages.error(request, "Le compte d'un super administrateur ne se réinitialise pas ici.")
    else:
        Compte.objects.filter(pk=cible.pk).delete()
        messages.success(
            request, f"Compte de {cible.id_user} réinitialisé : il peut créer un nouveau mot de passe."
        )
    return redirect("utilisateurs_liste")


# ---------------------------------------------------------------------------
# DÉSACTIVER / RÉACTIVER UN UTILISATEUR
# ---------------------------------------------------------------------------

@require_POST
@super_admin_requis
def utilisateur_basculer(request, utilisateur, id_user):
    """
    Désactive un utilisateur actif (il ne peut plus se connecter) ou réactive un utilisateur
    désactivé. Rien n'est effacé : sa fiche, son compte et ses accès sont conservés.
    """
    cible = get_object_or_404(User, pk=id_user)
    if cible.est_super_admin or cible.pk == utilisateur.pk:
        messages.error(request, "Ce compte ne peut pas être désactivé.")
        return redirect("utilisateurs_liste")
    cible.actif = not cible.actif
    cible.modifie_par = _auteur(utilisateur)
    cible.date_modification = timezone.now()
    cible.save(update_fields=["actif", "modifie_par", "date_modification"])
    messages.success(
        request, f"Utilisateur {cible.id_user} {'réactivé' if cible.actif else 'désactivé'}."
    )
    return redirect("utilisateurs_liste")


# ---------------------------------------------------------------------------
# SUPPRIMER UN UTILISATEUR (seulement s'il n'a jamais créé de compte)
# ---------------------------------------------------------------------------

@require_POST
@super_admin_requis
def utilisateur_supprimer(request, utilisateur, id_user):
    """
    Supprime un utilisateur créé par erreur. Refusé s'il a déjà un compte : on le désactive
    alors à la place, pour garder l'historique.
    """
    cible = get_object_or_404(User, pk=id_user)
    if cible.est_super_admin or cible.pk == utilisateur.pk:
        messages.error(request, "Ce compte ne peut pas être supprimé.")
    elif Compte.objects.filter(pk=cible.pk).exists():
        messages.error(
            request,
            f"{cible.id_user} a déjà un compte : désactivez-le au lieu de le supprimer.",
        )
    else:
        try:
            # transaction.atomic : tout est supprimé, ou rien si une erreur survient
            with transaction.atomic():
                Acces.objects.filter(user=cible).delete()  # ses lignes de T_ACCES d'abord
                cible.delete()
            messages.success(request, f"Utilisateur {id_user} supprimé.")
        except (Error, ProtectedError):
            messages.error(request, f"Suppression impossible : {id_user} est utilisé ailleurs. Désactivez-le.")
    return redirect("utilisateurs_liste")