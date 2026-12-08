"""
urls.py - La table de routage de l'app « acces ».
Pas de « app_name » : views.py et les templates utilisent des noms sans préfixe.
"""
from django.urls import path

from . import views, views_agents

from . import views, views_agents, views_compte

urlpatterns = [
    path("", views.connexion, name="connexion"),
    path("deconnexion/", views.deconnexion, name="deconnexion"),
    path("accueil/", views.accueil, name="accueil"),
    path("module/<str:id_module>/", views.module, name="module"),
    path("profil/", views.profil, name="profil"),
    path("profil/modifier/", views.modifier_acces, name="modifier_acces"),
    path("inscription/", views_compte.inscription, name="inscription"),
    path("mot-de-passe/", views_compte.changer_mot_de_passe, name="changer_mot_de_passe"),

    # ---------- MODULE 1 : Agents et familles ----------
    # IMPORTANT : « agents/nouveau/ » doit être AVANT « agents/<str:id_agent>/ »,
    # sinon Django prendrait « nouveau » pour un matricule.
    path("agents/", views_agents.agents_liste, name="agents_liste"),
    path("agents/nouveau/", views_agents.agent_creer, name="agent_creer"),
    path("agents/<str:id_agent>/", views_agents.agent_fiche, name="agent_fiche"),
    path("agents/<str:id_agent>/modifier/", views_agents.agent_modifier, name="agent_modifier"),
    path("agents/<str:id_agent>/famille/ajouter/", views_agents.membre_creer, name="membre_creer"),
    path(
        "agents/<str:id_agent>/famille/<int:id_membre>/supprimer/",
        views_agents.membre_supprimer,
        name="membre_supprimer",
    ),
]
