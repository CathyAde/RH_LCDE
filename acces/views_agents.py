"""
views_agents.py - Les vues du MODULE 1 « Agents et familles ».

On les met dans un fichier à part pour ne pas alourdir views.py :
chaque module aura son propre fichier de vues.
"""
from functools import wraps

from django.contrib import messages
from django.db import Error, transaction
from django.db.models import ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import AgentForm, MembreForm
from .models import Acces, ActionSociale, Agent, Compte, MembreFamille, Mouvement
# On réutilise le décorateur de connexion déjà écrit dans views.py
from .views import connecte_requis

ID_MODULE = "1"  # code du module « Agents et familles » dans T_MODULE / T_ACCES


# ---------------------------------------------------------------------------
# FONCTIONS UTILITAIRES
# ---------------------------------------------------------------------------

def module1_requis(vue):
    """
    DÉCORATEUR : réserve la vue aux personnes connectées ET autorisées sur le module 1
    (ligne T_ACCES avec AUTORISE = 1). Même vérification que dans la vue « module » :
    un module grisé à l'écran doit aussi être bloqué si on tape l'adresse à la main.
    """

    @connecte_requis  # d'abord : être connecté (fournit « utilisateur »)
    @wraps(vue)
    def enveloppe(request, utilisateur, *args, **kwargs):
        if not Acces.objects.filter(user=utilisateur, module=ID_MODULE, autorise=True).exists():
            messages.error(request, "Vous n'avez pas accès à ce module.")
            return redirect("accueil")
        return vue(request, utilisateur, *args, **kwargs)

    return enveloppe


def _auteur(utilisateur):
    """Nom écrit dans CREE_PAR / MODIFIE_PAR (même format que dans modifier_acces)."""
    return f"{utilisateur.nom_user} {utilisateur.pren_user}"


def _enregistrer(formulaire, utilisateur):
    """
    Enregistre un formulaire en remplissant les colonnes d'audit.
    commit=False : Django prépare l'objet SANS l'écrire en base, pour qu'on puisse
    compléter les colonnes d'audit avant le vrai enregistrement (save).
    """
    objet = formulaire.save(commit=False)
    if objet._state.adding:  # nouvelle ligne
        objet.cree_par = _auteur(utilisateur)  # DATE_CREATION est remplie automatiquement
    else:  # ligne existante
        objet.modifie_par = _auteur(utilisateur)
        objet.date_modification = timezone.now()
    objet.save()
    return objet


# ---------------------------------------------------------------------------
# LISTE DES AGENTS (avec recherche)
# ---------------------------------------------------------------------------

@module1_requis
def agents_liste(request, utilisateur):
    """Liste des agents qui ont un compte dans le système ; la recherche filtre sur matricule, nom ou prénom."""
    q = request.GET.get("q", "").strip()
    # select_related : charge direction et fonction en même temps (évite une requête par ligne)
    # Seuls les agents « dans le système » : ceux dont le matricule a un compte (T_COMPTE)
    agents = Agent.objects.select_related("direction", "fonction").filter(
        id_agent__in=Compte.objects.values("user_id")
    )
    if q:
        # Q(...) | Q(...) = « OU » ; icontains = contient, sans tenir compte des majuscules
        agents = agents.filter(
            Q(id_agent__icontains=q) | Q(nom_agent__icontains=q) | Q(pren_agent__icontains=q)
        )
    return render(
        request, "acces/agents_liste.html", {"utilisateur": utilisateur, "agents": agents, "q": q}
    )


# ---------------------------------------------------------------------------
# FICHE D'UN AGENT (identité + famille)
# ---------------------------------------------------------------------------

@module1_requis
def agent_fiche(request, utilisateur, id_agent):
    """Affiche la fiche d'un agent et la liste des membres de sa famille."""
    # get_object_or_404 : renvoie l'objet, ou affiche une page « 404 introuvable » s'il n'existe pas
    agent = get_object_or_404(
        Agent.objects.select_related("direction", "fonction", "situation_familiale"), pk=id_agent
    )
    membres = agent.membres.select_related("lien_parente")  # « membres » = related_name du modèle
    return render(
        request,
        "acces/agent_fiche.html",
        {"utilisateur": utilisateur, "agent": agent, "membres": membres},
    )


# ---------------------------------------------------------------------------
# CRÉER / MODIFIER UN AGENT
# ---------------------------------------------------------------------------

@module1_requis
def agent_creer(request, utilisateur):
    """Formulaire de création d'un agent."""
    # request.POST or None : si le formulaire vient d'être envoyé, on le remplit avec les
    # données reçues ; sinon (simple ouverture de la page) on affiche un formulaire vide.
    formulaire = AgentForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():  # is_valid : lance tous les contrôles
        agent = _enregistrer(formulaire, utilisateur)
        messages.success(request, f"Agent {agent.id_agent} créé.")
        return redirect("agent_fiche", id_agent=agent.id_agent)
    return render(
        request,
        "acces/formulaire.html",
        {"titre": "Nouvel agent", "form": formulaire, "retour": "agents_liste", "retour_args": []},
    )


@module1_requis
def agent_modifier(request, utilisateur, id_agent):
    """Formulaire de modification d'un agent existant (le matricule est verrouillé)."""
    agent = get_object_or_404(Agent, pk=id_agent)
    # instance=agent : le formulaire est pré-rempli avec les données actuelles de l'agent
    formulaire = AgentForm(request.POST or None, instance=agent)
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Fiche modifiée.")
        return redirect("agent_fiche", id_agent=agent.id_agent)
    return render(
        request,
        "acces/formulaire.html",
        {
            "titre": f"Modifier l'agent {agent.id_agent}",
            "form": formulaire,
            "retour": "agent_fiche",
            "retour_args": [agent.id_agent],
        },
    )


# ---------------------------------------------------------------------------
# SUPPRIMER UN AGENT
# ---------------------------------------------------------------------------

@require_POST  # une suppression ne doit jamais se faire par un simple lien (GET)
@module1_requis
def agent_supprimer(request, utilisateur, id_agent):
    """
    Supprime un agent et les membres de sa famille. Réservé aux administrateurs.
    Refusé si l'agent a des mouvements (module 2) : on ne perd pas son historique de carrière.
    """
    agent = get_object_or_404(Agent, pk=id_agent)
    if not utilisateur.est_admin:
        messages.error(request, "Seul un administrateur peut supprimer un agent.")
        return redirect("agent_fiche", id_agent=id_agent)
    if Mouvement.objects.filter(agent=agent).exists():
        messages.error(
            request,
            f"L'agent {id_agent} a des enregistrements dans le module 2 (congés, mutations...) : "
            "supprimez-les d'abord.",
        )
        return redirect("agent_fiche", id_agent=id_agent)
    if ActionSociale.objects.filter(agent=agent).exists():
        messages.error(
            request,
            f"L'agent {id_agent} a des enregistrements dans le module 3 (action sociale) : "
            "supprimez-les d'abord.",
        )
        return redirect("agent_fiche", id_agent=id_agent)
    try:
        # transaction.atomic : tout est supprimé (l'agent et sa famille), ou rien si une erreur survient
        with transaction.atomic():
            agent.delete()  # les membres de sa famille sont supprimés avec lui (on_delete=CASCADE)
    except (Error, ProtectedError):
        messages.error(request, f"Suppression impossible : l'agent {id_agent} est utilisé ailleurs.")
        return redirect("agent_fiche", id_agent=id_agent)
    messages.success(request, f"Agent {id_agent} supprimé.")
    return redirect("agents_liste")


# ---------------------------------------------------------------------------
# FAMILLE : AJOUTER / SUPPRIMER UN MEMBRE
# ---------------------------------------------------------------------------

@module1_requis
def membre_creer(request, utilisateur, id_agent):
    """Ajoute un membre de famille à l'agent dont le matricule est dans l'adresse."""
    agent = get_object_or_404(Agent, pk=id_agent)
    formulaire = MembreForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        membre = formulaire.save(commit=False)
        membre.agent = agent  # le rattachement vient de l'adresse, pas du formulaire
        membre.cree_par = _auteur(utilisateur)
        membre.save()
        messages.success(request, "Membre de la famille ajouté.")
        return redirect("agent_fiche", id_agent=agent.id_agent)
    return render(
        request,
        "acces/formulaire.html",
        {
            "titre": f"Ajouter un membre de la famille - {agent.nom_agent} {agent.pren_agent}",
            "form": formulaire,
            "retour": "agent_fiche",
            "retour_args": [agent.id_agent],
        },
    )


@require_POST  # une suppression ne doit jamais se faire par un simple lien (GET)
@module1_requis
def membre_supprimer(request, utilisateur, id_agent, id_membre):
    """Supprime un membre de famille. On vérifie qu'il appartient bien à cet agent."""
    membre = get_object_or_404(MembreFamille, pk=id_membre, agent_id=id_agent)
    try:
        membre.delete()
    except ProtectedError:
        # Ce membre est utilisé dans le module 3 (hospitalisation, décès...) : on ne l'efface pas
        messages.error(
            request,
            "Ce membre a des enregistrements dans le module 3 (action sociale) : supprimez-les d'abord.",
        )
        return redirect("agent_fiche", id_agent=id_agent)
    messages.success(request, "Membre de la famille supprimé.")
    return redirect("agent_fiche", id_agent=id_agent)

# """
# views_agents.py - Les vues du MODULE 1 « Agents et familles ».

# On les met dans un fichier à part pour ne pas alourdir views.py :
# chaque module aura son propre fichier de vues.
# """
# from functools import wraps

# from django.contrib import messages
# from django.db import Error, transaction
# from django.db.models import ProtectedError, Q
# from django.shortcuts import get_object_or_404, redirect, render
# from django.utils import timezone
# from django.views.decorators.http import require_POST

# from .forms import AgentForm, MembreForm
# from .models import Acces, Agent, Compte, MembreFamille, Mouvement
# # On réutilise le décorateur de connexion déjà écrit dans views.py
# from .views import connecte_requis

# ID_MODULE = "1"  # code du module « Agents et familles » dans T_MODULE / T_ACCES


# # ---------------------------------------------------------------------------
# # FONCTIONS UTILITAIRES
# # ---------------------------------------------------------------------------

# def module1_requis(vue):
#     """
#     DÉCORATEUR : réserve la vue aux personnes connectées ET autorisées sur le module 1
#     (ligne T_ACCES avec AUTORISE = 1). Même vérification que dans la vue « module » :
#     un module grisé à l'écran doit aussi être bloqué si on tape l'adresse à la main.
#     """

#     @connecte_requis  # d'abord : être connecté (fournit « utilisateur »)
#     @wraps(vue)
#     def enveloppe(request, utilisateur, *args, **kwargs):
#         if not Acces.objects.filter(user=utilisateur, module=ID_MODULE, autorise=True).exists():
#             messages.error(request, "Vous n'avez pas accès à ce module.")
#             return redirect("accueil")
#         return vue(request, utilisateur, *args, **kwargs)

#     return enveloppe


# def _auteur(utilisateur):
#     """Nom écrit dans CREE_PAR / MODIFIE_PAR (même format que dans modifier_acces)."""
#     return f"{utilisateur.nom_user} {utilisateur.pren_user}"


# def _enregistrer(formulaire, utilisateur):
#     """
#     Enregistre un formulaire en remplissant les colonnes d'audit.
#     commit=False : Django prépare l'objet SANS l'écrire en base, pour qu'on puisse
#     compléter les colonnes d'audit avant le vrai enregistrement (save).
#     """
#     objet = formulaire.save(commit=False)
#     if objet._state.adding:  # nouvelle ligne
#         objet.cree_par = _auteur(utilisateur)  # DATE_CREATION est remplie automatiquement
#     else:  # ligne existante
#         objet.modifie_par = _auteur(utilisateur)
#         objet.date_modification = timezone.now()
#     objet.save()
#     return objet


# # ---------------------------------------------------------------------------
# # LISTE DES AGENTS (avec recherche)
# # ---------------------------------------------------------------------------

# @module1_requis
# def agents_liste(request, utilisateur):
#     """Liste des agents qui ont un compte dans le système ; la recherche filtre sur matricule, nom ou prénom."""
#     q = request.GET.get("q", "").strip()
#     # select_related : charge direction et fonction en même temps (évite une requête par ligne)
#     # Seuls les agents « dans le système » : ceux dont le matricule a un compte (T_COMPTE)
#     agents = Agent.objects.select_related("direction", "fonction").filter(
#         id_agent__in=Compte.objects.values("user_id")
#     )
#     if q:
#         # Q(...) | Q(...) = « OU » ; icontains = contient, sans tenir compte des majuscules
#         agents = agents.filter(
#             Q(id_agent__icontains=q) | Q(nom_agent__icontains=q) | Q(pren_agent__icontains=q)
#         )
#     return render(
#         request, "acces/agents_liste.html", {"utilisateur": utilisateur, "agents": agents, "q": q}
#     )


# # ---------------------------------------------------------------------------
# # FICHE D'UN AGENT (identité + famille)
# # ---------------------------------------------------------------------------

# @module1_requis
# def agent_fiche(request, utilisateur, id_agent):
#     """Affiche la fiche d'un agent et la liste des membres de sa famille."""
#     # get_object_or_404 : renvoie l'objet, ou affiche une page « 404 introuvable » s'il n'existe pas
#     agent = get_object_or_404(
#         Agent.objects.select_related("direction", "fonction", "situation_familiale"), pk=id_agent
#     )
#     membres = agent.membres.select_related("lien_parente")  # « membres » = related_name du modèle
#     return render(
#         request,
#         "acces/agent_fiche.html",
#         {"utilisateur": utilisateur, "agent": agent, "membres": membres},
#     )


# # ---------------------------------------------------------------------------
# # CRÉER / MODIFIER UN AGENT
# # ---------------------------------------------------------------------------

# @module1_requis
# def agent_creer(request, utilisateur):
#     """Formulaire de création d'un agent."""
#     # request.POST or None : si le formulaire vient d'être envoyé, on le remplit avec les
#     # données reçues ; sinon (simple ouverture de la page) on affiche un formulaire vide.
#     formulaire = AgentForm(request.POST or None)
#     if request.method == "POST" and formulaire.is_valid():  # is_valid : lance tous les contrôles
#         agent = _enregistrer(formulaire, utilisateur)
#         messages.success(request, f"Agent {agent.id_agent} créé.")
#         return redirect("agent_fiche", id_agent=agent.id_agent)
#     return render(
#         request,
#         "acces/formulaire.html",
#         {"titre": "Nouvel agent", "form": formulaire, "retour": "agents_liste", "retour_args": []},
#     )


# @module1_requis
# def agent_modifier(request, utilisateur, id_agent):
#     """Formulaire de modification d'un agent existant (le matricule est verrouillé)."""
#     agent = get_object_or_404(Agent, pk=id_agent)
#     # instance=agent : le formulaire est pré-rempli avec les données actuelles de l'agent
#     formulaire = AgentForm(request.POST or None, instance=agent)
#     if request.method == "POST" and formulaire.is_valid():
#         _enregistrer(formulaire, utilisateur)
#         messages.success(request, "Fiche modifiée.")
#         return redirect("agent_fiche", id_agent=agent.id_agent)
#     return render(
#         request,
#         "acces/formulaire.html",
#         {
#             "titre": f"Modifier l'agent {agent.id_agent}",
#             "form": formulaire,
#             "retour": "agent_fiche",
#             "retour_args": [agent.id_agent],
#         },
#     )


# # ---------------------------------------------------------------------------
# # SUPPRIMER UN AGENT
# # ---------------------------------------------------------------------------

# @require_POST  # une suppression ne doit jamais se faire par un simple lien (GET)
# @module1_requis
# def agent_supprimer(request, utilisateur, id_agent):
#     """
#     Supprime un agent et les membres de sa famille. Réservé aux administrateurs.
#     Refusé si l'agent a des mouvements (module 2) : on ne perd pas son historique de carrière.
#     """
#     agent = get_object_or_404(Agent, pk=id_agent)
#     if not utilisateur.est_admin:
#         messages.error(request, "Seul un administrateur peut supprimer un agent.")
#         return redirect("agent_fiche", id_agent=id_agent)
#     if Mouvement.objects.filter(agent=agent).exists():
#         messages.error(
#             request,
#             f"L'agent {id_agent} a des enregistrements dans le module 2 (congés, mutations...) : "
#             "supprimez-les d'abord.",
#         )
#         return redirect("agent_fiche", id_agent=id_agent)
#     try:
#         # transaction.atomic : tout est supprimé (l'agent et sa famille), ou rien si une erreur survient
#         with transaction.atomic():
#             agent.delete()  # les membres de sa famille sont supprimés avec lui (on_delete=CASCADE)
#     except (Error, ProtectedError):
#         messages.error(request, f"Suppression impossible : l'agent {id_agent} est utilisé ailleurs.")
#         return redirect("agent_fiche", id_agent=id_agent)
#     messages.success(request, f"Agent {id_agent} supprimé.")
#     return redirect("agents_liste")


# # ---------------------------------------------------------------------------
# # FAMILLE : AJOUTER / SUPPRIMER UN MEMBRE
# # ---------------------------------------------------------------------------

# @module1_requis
# def membre_creer(request, utilisateur, id_agent):
#     """Ajoute un membre de famille à l'agent dont le matricule est dans l'adresse."""
#     agent = get_object_or_404(Agent, pk=id_agent)
#     formulaire = MembreForm(request.POST or None)
#     if request.method == "POST" and formulaire.is_valid():
#         membre = formulaire.save(commit=False)
#         membre.agent = agent  # le rattachement vient de l'adresse, pas du formulaire
#         membre.cree_par = _auteur(utilisateur)
#         membre.save()
#         messages.success(request, "Membre de la famille ajouté.")
#         return redirect("agent_fiche", id_agent=agent.id_agent)
#     return render(
#         request,
#         "acces/formulaire.html",
#         {
#             "titre": f"Ajouter un membre de la famille - {agent.nom_agent} {agent.pren_agent}",
#             "form": formulaire,
#             "retour": "agent_fiche",
#             "retour_args": [agent.id_agent],
#         },
#     )


# @require_POST  # une suppression ne doit jamais se faire par un simple lien (GET)
# @module1_requis
# def membre_supprimer(request, utilisateur, id_agent, id_membre):
#     """Supprime un membre de famille. On vérifie qu'il appartient bien à cet agent."""
#     membre = get_object_or_404(MembreFamille, pk=id_membre, agent_id=id_agent)
#     membre.delete()
#     messages.success(request, "Membre de la famille supprimé.")
#     return redirect("agent_fiche", id_agent=id_agent)