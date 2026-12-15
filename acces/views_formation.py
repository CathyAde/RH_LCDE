"""
views_formation.py - Les vues du MODULE 4 « Gestion des formations ».

Deux sous-parties : les formations professionnelles (suivies par des agents) et les
stages des étudiants. Chacune a sa liste (avec recherche), sa création, sa modification
et sa suppression.
"""
from functools import wraps

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms_formation import FormationForm, StageForm
from .models import Acces, Formation, Stage
from .views import connecte_requis
# On réutilise l'enregistrement avec colonnes d'audit déjà écrit pour le module 1
from .views_agents import _enregistrer

ID_MODULE = "4"  # code du module « Gestion des formations » dans T_MODULE / T_ACCES


def module4_requis(vue):
    """
    DÉCORATEUR : réserve la vue aux personnes connectées ET autorisées sur le module 4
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
# ÉCRAN D'ENTRÉE
# ---------------------------------------------------------------------------

@module4_requis
def formations_accueil(request, utilisateur):
    """Les deux sous-parties du module 4, avec le nombre d'enregistrements de chacune."""
    cartes = [
        {"libelle": "Formations professionnelles", "url": "formations_liste", "nb": Formation.objects.count()},
        {"libelle": "Stages des étudiants", "url": "stages_liste", "nb": Stage.objects.count()},
    ]
    return render(request, "acces/formations_accueil.html", {"utilisateur": utilisateur, "cartes": cartes})


# ---------------------------------------------------------------------------
# FORMATIONS PROFESSIONNELLES
# ---------------------------------------------------------------------------

@module4_requis
def formations_liste(request, utilisateur):
    """Liste des formations ; la recherche filtre sur l'agent (matricule, nom, prénom) ou l'intitulé."""
    q = request.GET.get("q", "").strip()
    formations = Formation.objects.select_related("agent")
    if q:
        formations = formations.filter(
            Q(agent__id_agent__icontains=q) | Q(agent__nom_agent__icontains=q)
            | Q(agent__pren_agent__icontains=q) | Q(intitule__icontains=q)
        )
    return render(
        request, "acces/formations_liste.html", {"utilisateur": utilisateur, "formations": formations, "q": q}
    )


@module4_requis
def formation_creer(request, utilisateur):
    """Formulaire de création d'une formation (?agent=0080 pré-remplit le matricule)."""
    formulaire = FormationForm(request.POST or None, initial={"agent": request.GET.get("agent", "")})
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Formation ajoutée.")
        return redirect("formations_liste")
    return render(
        request,
        "acces/formulaire.html",
        {"titre": "Nouvelle formation", "form": formulaire, "retour": "formations_liste", "retour_args": []},
    )


@module4_requis
def formation_modifier(request, utilisateur, id_formation):
    """Formulaire de modification d'une formation (l'agent est verrouillé)."""
    formation = get_object_or_404(Formation, pk=id_formation)
    formulaire = FormationForm(request.POST or None, instance=formation)
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Formation modifiée.")
        return redirect("formations_liste")
    return render(
        request,
        "acces/formulaire.html",
        {"titre": "Modifier la formation", "form": formulaire, "retour": "formations_liste", "retour_args": []},
    )


@require_POST  # une suppression ne doit jamais se faire par un simple lien (GET)
@module4_requis
def formation_supprimer(request, utilisateur, id_formation):
    get_object_or_404(Formation, pk=id_formation).delete()
    messages.success(request, "Formation supprimée.")
    return redirect("formations_liste")


# ---------------------------------------------------------------------------
# STAGES DES ÉTUDIANTS
# ---------------------------------------------------------------------------

@module4_requis
def stages_liste(request, utilisateur):
    """Liste des stages ; la recherche filtre sur le nom, le prénom du stagiaire ou son établissement."""
    q = request.GET.get("q", "").strip()
    stages = Stage.objects.select_related("direction", "tuteur")
    if q:
        stages = stages.filter(
            Q(nom_stagiaire__icontains=q) | Q(pren_stagiaire__icontains=q) | Q(etablissement__icontains=q)
        )
    return render(request, "acces/stages_liste.html", {"utilisateur": utilisateur, "stages": stages, "q": q})


@module4_requis
def stage_creer(request, utilisateur):
    """Formulaire de création d'un stage."""
    formulaire = StageForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Stage ajouté.")
        return redirect("stages_liste")
    return render(
        request,
        "acces/formulaire.html",
        {"titre": "Nouveau stage", "form": formulaire, "retour": "stages_liste", "retour_args": []},
    )


@module4_requis
def stage_modifier(request, utilisateur, id_stage):
    """Formulaire de modification d'un stage."""
    stage = get_object_or_404(Stage, pk=id_stage)
    formulaire = StageForm(request.POST or None, instance=stage)
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Stage modifié.")
        return redirect("stages_liste")
    return render(
        request,
        "acces/formulaire.html",
        {"titre": "Modifier le stage", "form": formulaire, "retour": "stages_liste", "retour_args": []},
    )


@require_POST
@module4_requis
def stage_supprimer(request, utilisateur, id_stage):
    get_object_or_404(Stage, pk=id_stage).delete()
    messages.success(request, "Stage supprimé.")
    return redirect("stages_liste")