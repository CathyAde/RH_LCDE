"""
views_personnel.py - Les vues du MODULE 2 « Gestion du personnel ».

Les 12 sous-parties (congés, détachements, mutations...) fonctionnent de la même façon :
une seule série de vues sert pour tous les types, le type est donné dans l'adresse
(/personnel/09/ = les mutations).
"""
from functools import wraps

from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms_personnel import MouvementForm
from .models import Acces, Mouvement, TypeMouvement
from .views import connecte_requis
# On réutilise l'enregistrement avec colonnes d'audit déjà écrit pour le module 1
from .views_agents import _enregistrer

ID_MODULE = "2"  # code du module « Gestion du personnel » dans T_MODULE / T_ACCES

# Icône de chaque carte (noms de templates/acces/_icone.html) ; « document » par défaut
ICONES = {"02": "heart", "03": "briefcase", "04": "users", "08": "trending", "09": "trending"}


def module2_requis(vue):
    """
    DÉCORATEUR : réserve la vue aux personnes connectées ET autorisées sur le module 2
    (ligne T_ACCES avec AUTORISE = 1). Même principe que module1_requis.
    """

    @connecte_requis
    @wraps(vue)
    def enveloppe(request, utilisateur, *args, **kwargs):
        if not Acces.objects.filter(user=utilisateur, module=ID_MODULE, autorise=True).exists():
            messages.error(request, "Vous n'avez pas accès à ce module.")
            return redirect("accueil")
        return vue(request, utilisateur, *args, **kwargs)

    return enveloppe


# ---------------------------------------------------------------------------
# ÉCRAN D'ENTRÉE : les 12 sous-parties
# ---------------------------------------------------------------------------

@module2_requis
def personnel_accueil(request, utilisateur):
    """Les 12 cartes du module 2, avec le nombre d'enregistrements de chacune."""
    # annotate + Count : compte les mouvements de chaque type en une seule requête SQL
    types = TypeMouvement.objects.annotate(nb=Count("mouvements"))
    cartes = [
        {
            "id": t.id_type_mouvement,
            "libelle": t.libelle_type_mouvement,
            "icone": ICONES.get(t.id_type_mouvement, "document"),
            "nb": t.nb,
        }
        for t in types
    ]
    return render(request, "acces/personnel_accueil.html", {"utilisateur": utilisateur, "cartes": cartes})


# ---------------------------------------------------------------------------
# LISTE D'UN TYPE (avec recherche)
# ---------------------------------------------------------------------------

@module2_requis
def mouvements_liste(request, utilisateur, id_type):
    """Liste des mouvements d'un type ; la recherche filtre sur matricule, nom ou prénom de l'agent."""
    type_mvt = get_object_or_404(TypeMouvement, pk=id_type)
    q = request.GET.get("q", "").strip()
    mouvements = Mouvement.objects.filter(type_mouvement=type_mvt).select_related(
        "agent", "direction_origine", "direction_destination", "fonction_nouvelle"
    )
    if q:
        mouvements = mouvements.filter(
            Q(agent__id_agent__icontains=q) | Q(agent__nom_agent__icontains=q) | Q(agent__pren_agent__icontains=q)
        )
    return render(
        request,
        "acces/mouvements_liste.html",
        {"utilisateur": utilisateur, "type_mvt": type_mvt, "mouvements": mouvements, "q": q},
    )


# ---------------------------------------------------------------------------
# CRÉER / MODIFIER / SUPPRIMER
# ---------------------------------------------------------------------------

@module2_requis
def mouvement_creer(request, utilisateur, id_type):
    """Formulaire de création d'un mouvement du type donné par l'adresse."""
    type_mvt = get_object_or_404(TypeMouvement, pk=id_type)
    formulaire = MouvementForm(
        request.POST or None,
        # Le type vient de l'adresse, pas du formulaire : on le met dans l'objet dès le départ
        instance=Mouvement(type_mouvement=type_mvt),
        type_mouvement=type_mvt,
        # /personnel/09/nouveau/?agent=0080 : matricule déjà rempli
        initial={"agent": request.GET.get("agent", "")},
    )
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Enregistrement ajouté.")
        return redirect("mouvements_liste", id_type=id_type)
    return render(
        request,
        "acces/formulaire.html",
        {
            "titre": f"Nouveau - {type_mvt.libelle_type_mouvement}",
            "form": formulaire,
            "retour": "mouvements_liste",
            "retour_args": [id_type],
        },
    )


@module2_requis
def mouvement_modifier(request, utilisateur, id_type, id_mouvement):
    """Formulaire de modification d'un mouvement (l'agent est verrouillé)."""
    mouvement = get_object_or_404(
        Mouvement.objects.select_related("type_mouvement"), pk=id_mouvement, type_mouvement_id=id_type
    )
    formulaire = MouvementForm(
        request.POST or None, instance=mouvement, type_mouvement=mouvement.type_mouvement
    )
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Enregistrement modifié.")
        return redirect("mouvements_liste", id_type=id_type)
    return render(
        request,
        "acces/formulaire.html",
        {
            "titre": f"Modifier - {mouvement.type_mouvement.libelle_type_mouvement}",
            "form": formulaire,
            "retour": "mouvements_liste",
            "retour_args": [id_type],
        },
    )


@require_POST  # une suppression ne doit jamais se faire par un simple lien (GET)
@module2_requis
def mouvement_supprimer(request, utilisateur, id_type, id_mouvement):
    """Supprime un mouvement. On vérifie qu'il est bien du type donné dans l'adresse."""
    mouvement = get_object_or_404(Mouvement, pk=id_mouvement, type_mouvement_id=id_type)
    mouvement.delete()
    messages.success(request, "Enregistrement supprimé.")
    return redirect("mouvements_liste", id_type=id_type)