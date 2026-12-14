"""
views_actionsociale.py - Les vues du MODULE 3 « Action sociale ».

Les 14 écrans (décès, hospitalisations, frais pharmaceutiques, soins médicaux, selon le bénéficiaire :
agent, conjoint, enfant, père, mère) utilisent les mêmes vues : le type et le bénéficiaire sont dans
l'adresse (/action-sociale/02/E/ = hospitalisations d'enfants).
"""
from functools import wraps

from django.contrib import messages
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms_actionsociale import ActionSocialeForm, ChoixAgentForm, membres_du_lien
from .models import (
    BENEFICIAIRES, TYPES_ACTION_BENEFICIAIRES, Acces, ActionSociale, Agent, TypeActionSociale,
)
from .views import connecte_requis
# On réutilise l'enregistrement avec colonnes d'audit déjà écrit pour le module 1
from .views_agents import _enregistrer

ID_MODULE = "3"  # code du module « Action sociale » dans T_MODULE / T_ACCES
LIBELLES_BENEF = dict(BENEFICIAIRES)


def module3_requis(vue):
    """
    DÉCORATEUR : réserve la vue aux personnes connectées ET autorisées sur le module 3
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


def _type_et_beneficiaire(id_type, benef):
    """Retourne le type d'action ; 404 si la combinaison (type, bénéficiaire) n'existe pas dans le cahier des charges."""
    type_action = get_object_or_404(TypeActionSociale, pk=id_type)
    if benef not in TYPES_ACTION_BENEFICIAIRES.get(id_type, ()):
        raise Http404("Écran inconnu.")
    return type_action


def _titre(type_action, benef):
    return f"{type_action.libelle_type_action} - {LIBELLES_BENEF[benef]}"


# ---------------------------------------------------------------------------
# ÉCRAN D'ENTRÉE : les 4 types et leurs bénéficiaires
# ---------------------------------------------------------------------------

@module3_requis
def action_sociale_accueil(request, utilisateur):
    """Les écrans du module 3, regroupés par type, avec le nombre d'enregistrements de chacun."""
    # Nombre d'enregistrements par (type, bénéficiaire), en une seule requête SQL
    nombres = {
        (ligne["type_action_id"], ligne["beneficiaire"]): ligne["nb"]
        for ligne in ActionSociale.objects.values("type_action_id", "beneficiaire").annotate(nb=Count("pk"))
    }
    sections = [
        {
            "libelle": t.libelle_type_action,
            "cartes": [
                {"id_type": t.id_type_action, "benef": b, "libelle": LIBELLES_BENEF[b],
                 "nb": nombres.get((t.id_type_action, b), 0)}
                for b in TYPES_ACTION_BENEFICIAIRES.get(t.id_type_action, ())
            ],
        }
        for t in TypeActionSociale.objects.all()
    ]
    return render(request, "acces/action_sociale_accueil.html", {"utilisateur": utilisateur, "sections": sections})


# ---------------------------------------------------------------------------
# LISTE (avec recherche)
# ---------------------------------------------------------------------------

@module3_requis
def actions_liste(request, utilisateur, id_type, benef):
    """Liste des enregistrements d'un écran ; la recherche filtre sur matricule, nom ou prénom de l'agent."""
    type_action = _type_et_beneficiaire(id_type, benef)
    q = request.GET.get("q", "").strip()
    actions = ActionSociale.objects.filter(type_action=type_action, beneficiaire=benef).select_related(
        "agent", "membre", "membre__lien_parente"
    )
    if q:
        actions = actions.filter(
            Q(agent__id_agent__icontains=q) | Q(agent__nom_agent__icontains=q) | Q(agent__pren_agent__icontains=q)
        )
    return render(
        request,
        "acces/actions_liste.html",
        {
            "utilisateur": utilisateur, "type_action": type_action, "benef": benef,
            "titre": _titre(type_action, benef), "actions": actions, "q": q,
        },
    )


# ---------------------------------------------------------------------------
# CRÉER / MODIFIER / SUPPRIMER
# ---------------------------------------------------------------------------

def _retour_liste(id_type, benef):
    return redirect("actions_liste", id_type=id_type, benef=benef)


@module3_requis
def action_creer(request, utilisateur, id_type, benef):
    """
    Création d'un enregistrement. Pour l'agent : un seul formulaire. Pour un conjoint, un enfant,
    un père ou une mère : d'abord on choisit l'agent, puis le membre de sa famille concerné.
    """
    type_action = _type_et_beneficiaire(id_type, benef)
    titre = _titre(type_action, benef)
    page_liste = reverse("actions_liste", args=[id_type, benef])

    agent, membres = None, None
    if benef != "A":
        # Étape 1 : choisir l'agent (son matricule est ensuite gardé dans l'adresse : ?agent=0080)
        agent = Agent.objects.filter(pk=request.GET.get("agent", "").strip()).first()
        if agent is None:
            choix = ChoixAgentForm(request.POST or None)
            if request.method == "POST" and choix.is_valid():
                return redirect(f"{request.path}?agent={choix.cleaned_data['agent'].pk}")
            return render(
                request,
                "acces/formulaire.html",
                {"titre": f"{titre} : choisir l'agent", "form": choix, "retour_url": page_liste},
            )
        # Étape 2 : le membre de la famille doit exister dans la fiche de l'agent (module 1)
        membres = membres_du_lien(agent, benef)
        if not membres.exists():
            messages.error(
                request,
                f"{agent.nom_agent} {agent.pren_agent} n'a aucun(e) {LIBELLES_BENEF[benef].lower()} enregistré(e) : "
                "ajoutez-le d'abord dans sa fiche (module 1).",
            )
            return redirect(page_liste)

    formulaire = ActionSocialeForm(
        request.POST or None,
        # Le type et le bénéficiaire viennent de l'adresse, pas du formulaire : on les met dans l'objet dès le départ
        instance=ActionSociale(type_action=type_action, beneficiaire=benef),
        type_action=type_action, beneficiaire=benef, membres=membres,
        initial={"agent": agent.pk if agent else request.GET.get("agent", "")},
    )
    if agent is not None:
        formulaire.fields["agent"].disabled = True  # déjà choisi à l'étape 1
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Enregistrement ajouté.")
        return redirect(page_liste)
    return render(
        request,
        "acces/formulaire.html",
        {"titre": f"Nouveau - {titre}", "form": formulaire, "retour_url": page_liste},
    )


@module3_requis
def action_modifier(request, utilisateur, id_type, benef, id_action):
    """Modification d'un enregistrement (l'agent et le membre de la famille sont verrouillés)."""
    type_action = _type_et_beneficiaire(id_type, benef)
    action = get_object_or_404(
        ActionSociale.objects.select_related("agent"), pk=id_action, type_action=type_action, beneficiaire=benef
    )
    membres = membres_du_lien(action.agent, benef) if benef != "A" else None
    formulaire = ActionSocialeForm(
        request.POST or None, instance=action,
        type_action=type_action, beneficiaire=benef, membres=membres,
    )
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Enregistrement modifié.")
        return _retour_liste(id_type, benef)
    return render(
        request,
        "acces/formulaire.html",
        {"titre": f"Modifier - {_titre(type_action, benef)}", "form": formulaire,
         "retour_url": reverse("actions_liste", args=[id_type, benef])},
    )


@require_POST  # une suppression ne doit jamais se faire par un simple lien (GET)
@module3_requis
def action_supprimer(request, utilisateur, id_type, benef, id_action):
    """Supprime un enregistrement. On vérifie qu'il est bien de l'écran donné dans l'adresse."""
    action = get_object_or_404(ActionSociale, pk=id_action, type_action_id=id_type, beneficiaire=benef)
    action.delete()
    messages.success(request, "Enregistrement supprimé.")
    return _retour_liste(id_type, benef)