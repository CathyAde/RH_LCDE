"""
views_carriere.py - Les vues du MODULE 5 « Gestion des carrières ».

Les 4 sous-parties (avancements automatiques, bonifications, reclassements, reconstitutions de
carrière) utilisent les mêmes vues : le type est dans l'adresse (/carrieres/03/ = reclassements).
"""
from functools import wraps

from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms_carriere import CarriereForm
from .models import Acces, Carriere, TypeCarriere
from .views import connecte_requis
# On réutilise l'enregistrement avec colonnes d'audit déjà écrit pour le module 1
from .views_agents import _enregistrer

ID_MODULE = "5"  # code du module « Gestion des carrières » dans T_MODULE / T_ACCES


def module5_requis(vue):
    """
    DÉCORATEUR : réserve la vue aux personnes connectées ET autorisées sur le module 5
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


@module5_requis
def carriere_accueil(request, utilisateur):
    """Les 4 sous-parties du module 5, avec le nombre d'enregistrements de chacune."""
    types = TypeCarriere.objects.annotate(nb=Count("carrieres"))
    cartes = [{"id": t.id_type_carriere, "libelle": t.libelle_type_carriere, "nb": t.nb} for t in types]
    return render(request, "acces/carriere_accueil.html", {"utilisateur": utilisateur, "cartes": cartes})


@module5_requis
def carrieres_liste(request, utilisateur, id_type):
    """Liste des enregistrements d'un type ; la recherche filtre sur matricule, nom ou prénom de l'agent."""
    type_carriere = get_object_or_404(TypeCarriere, pk=id_type)
    q = request.GET.get("q", "").strip()
    carrieres = Carriere.objects.filter(type_carriere=type_carriere).select_related("agent")
    if q:
        carrieres = carrieres.filter(
            Q(agent__id_agent__icontains=q) | Q(agent__nom_agent__icontains=q) | Q(agent__pren_agent__icontains=q)
        )
    return render(
        request,
        "acces/carrieres_liste.html",
        {"utilisateur": utilisateur, "type_carriere": type_carriere, "carrieres": carrieres, "q": q},
    )


@module5_requis
def carriere_creer(request, utilisateur, id_type):
    """Formulaire de création (?agent=0080 pré-remplit le matricule)."""
    type_carriere = get_object_or_404(TypeCarriere, pk=id_type)
    formulaire = CarriereForm(
        request.POST or None,
        # Le type vient de l'adresse, pas du formulaire : on le met dans l'objet dès le départ
        instance=Carriere(type_carriere=type_carriere),
        type_carriere=type_carriere,
        initial={"agent": request.GET.get("agent", "")},
    )
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Enregistrement ajouté.")
        return redirect("carrieres_liste", id_type=id_type)
    return render(
        request,
        "acces/formulaire.html",
        {
            "titre": f"Nouveau - {type_carriere.libelle_type_carriere}",
            "form": formulaire,
            "retour": "carrieres_liste",
            "retour_args": [id_type],
        },
    )


@module5_requis
def carriere_modifier(request, utilisateur, id_type, id_carriere):
    """Formulaire de modification (l'agent est verrouillé)."""
    carriere = get_object_or_404(
        Carriere.objects.select_related("type_carriere"), pk=id_carriere, type_carriere_id=id_type
    )
    formulaire = CarriereForm(request.POST or None, instance=carriere, type_carriere=carriere.type_carriere)
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Enregistrement modifié.")
        return redirect("carrieres_liste", id_type=id_type)
    return render(
        request,
        "acces/formulaire.html",
        {
            "titre": f"Modifier - {carriere.type_carriere.libelle_type_carriere}",
            "form": formulaire,
            "retour": "carrieres_liste",
            "retour_args": [id_type],
        },
    )


@require_POST  # une suppression ne doit jamais se faire par un simple lien (GET)
@module5_requis
def carriere_supprimer(request, utilisateur, id_type, id_carriere):
    get_object_or_404(Carriere, pk=id_carriere, type_carriere_id=id_type).delete()
    messages.success(request, "Enregistrement supprimé.")
    return redirect("carrieres_liste", id_type=id_type)