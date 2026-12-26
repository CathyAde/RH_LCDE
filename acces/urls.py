"""
urls.py - La table de routage de l'app « acces ».
Pas de « app_name » : views.py et les templates utilisent des noms sans préfixe.
"""
from django.urls import path

from . import (
    views, views_actionsociale, views_agents, views_carriere, views_compte, views_document,
    views_formation, views_personnel, views_superadmin,
)

urlpatterns = [
    path("", views.connexion, name="connexion"),
    path("deconnexion/", views.deconnexion, name="deconnexion"),
    path("accueil/", views.accueil, name="accueil"),
    path("module/<str:id_module>/", views.module, name="module"),
    path("profil/", views.profil, name="profil"),
    path("profil/modifier/", views.modifier_acces, name="modifier_acces"),

    # ---------- Compte : inscription et mot de passe ----------
    path("inscription/", views_compte.inscription, name="inscription"),
    path("mot-de-passe/", views_compte.changer_mot_de_passe, name="changer_mot_de_passe"),

    # ---------- MODULE 1 : Agents et familles ----------
    # IMPORTANT : « agents/nouveau/ » doit être AVANT « agents/<str:id_agent>/ »,
    # sinon Django prendrait « nouveau » pour un matricule.
    path("agents/", views_agents.agents_liste, name="agents_liste"),
    path("agents/nouveau/", views_agents.agent_creer, name="agent_creer"),
    path("agents/<str:id_agent>/", views_agents.agent_fiche, name="agent_fiche"),
    path("agents/<str:id_agent>/modifier/", views_agents.agent_modifier, name="agent_modifier"),
    path("agents/<str:id_agent>/supprimer/", views_agents.agent_supprimer, name="agent_supprimer"),
    path("agents/<str:id_agent>/famille/ajouter/", views_agents.membre_creer, name="membre_creer"),
    path(
        "agents/<str:id_agent>/famille/<int:id_membre>/supprimer/",
        views_agents.membre_supprimer,
        name="membre_supprimer",
    ),

    # ---------- MODULE 2 : Gestion du personnel ----------
    path("personnel/", views_personnel.personnel_accueil, name="personnel_accueil"),
    path("personnel/<str:id_type>/", views_personnel.mouvements_liste, name="mouvements_liste"),
    path("personnel/<str:id_type>/nouveau/", views_personnel.mouvement_creer, name="mouvement_creer"),
    path(
        "personnel/<str:id_type>/<int:id_mouvement>/modifier/",
        views_personnel.mouvement_modifier,
        name="mouvement_modifier",
    ),
    path(
        "personnel/<str:id_type>/<int:id_mouvement>/supprimer/",
        views_personnel.mouvement_supprimer,
        name="mouvement_supprimer",
    ),

    # ---------- MODULE 3 : Action sociale ----------
    path("action-sociale/", views_actionsociale.action_sociale_accueil, name="action_sociale_accueil"),
    path("action-sociale/<str:id_type>/<str:benef>/", views_actionsociale.actions_liste, name="actions_liste"),
    path(
        "action-sociale/<str:id_type>/<str:benef>/nouveau/",
        views_actionsociale.action_creer,
        name="action_creer",
    ),
    path(
        "action-sociale/<str:id_type>/<str:benef>/<int:id_action>/modifier/",
        views_actionsociale.action_modifier,
        name="action_modifier",
    ),
    path(
        "action-sociale/<str:id_type>/<str:benef>/<int:id_action>/supprimer/",
        views_actionsociale.action_supprimer,
        name="action_supprimer",
    ),

    # ---------- MODULE 4 : Gestion des formations ----------
    path("formations/", views_formation.formations_accueil, name="formations_accueil"),
    path("formations/professionnelles/", views_formation.formations_liste, name="formations_liste"),
    path("formations/professionnelles/nouveau/", views_formation.formation_creer, name="formation_creer"),
    path(
        "formations/professionnelles/<int:id_formation>/modifier/",
        views_formation.formation_modifier,
        name="formation_modifier",
    ),
    path(
        "formations/professionnelles/<int:id_formation>/supprimer/",
        views_formation.formation_supprimer,
        name="formation_supprimer",
    ),
    path("formations/stages/", views_formation.stages_liste, name="stages_liste"),
    path("formations/stages/nouveau/", views_formation.stage_creer, name="stage_creer"),
    path("formations/stages/<int:id_stage>/modifier/", views_formation.stage_modifier, name="stage_modifier"),
    path("formations/stages/<int:id_stage>/supprimer/", views_formation.stage_supprimer, name="stage_supprimer"),

    # ---------- MODULE 5 : Gestion des carrières ----------
    path("carrieres/", views_carriere.carriere_accueil, name="carriere_accueil"),
    path("carrieres/<str:id_type>/", views_carriere.carrieres_liste, name="carrieres_liste"),
    path("carrieres/<str:id_type>/nouveau/", views_carriere.carriere_creer, name="carriere_creer"),
    path(
        "carrieres/<str:id_type>/<int:id_carriere>/modifier/",
        views_carriere.carriere_modifier,
        name="carriere_modifier",
    ),
    path(
        "carrieres/<str:id_type>/<int:id_carriere>/supprimer/",
        views_carriere.carriere_supprimer,
        name="carriere_supprimer",
    ),

    # ---------- MODULE 6 : Documents administratifs ----------
    path("documents/", views_document.documents_accueil, name="documents_accueil"),
    path("documents/<str:id_type>/", views_document.documents_liste, name="documents_liste"),
    path("documents/<str:id_type>/nouveau/", views_document.document_creer, name="document_creer"),
    path("documents/<str:id_type>/<int:id_document>/", views_document.document_voir, name="document_voir"),
    path(
        "documents/<str:id_type>/<int:id_document>/modifier/",
        views_document.document_modifier,
        name="document_modifier",
    ),
    path(
        "documents/<str:id_type>/<int:id_document>/supprimer/",
        views_document.document_supprimer,
        name="document_supprimer",
    ),

    path("documents/<str:id_type>/importer/", views_document.document_importer, name="document_importer"),
    path("documents/<str:id_type>/importes/<int:id_import>/", views_document.import_telecharger, name="import_telecharger"),
    path(
        "documents/<str:id_type>/importes/<int:id_import>/supprimer/",
        views_document.import_supprimer,
        name="import_supprimer",
    ),

    # ---------- SUPER ADMINISTRATEUR : gestion des utilisateurs ----------
    path("utilisateurs/", views_superadmin.utilisateurs_liste, name="utilisateurs_liste"),
    path("utilisateurs/nouveau/", views_superadmin.utilisateur_creer, name="utilisateur_creer"),
    path("utilisateurs/<str:id_user>/modifier/", views_superadmin.utilisateur_modifier, name="utilisateur_modifier"),
    path(
        "utilisateurs/<str:id_user>/reinitialiser/",
        views_superadmin.utilisateur_reinitialiser,
        name="utilisateur_reinitialiser",
    ),
    path("utilisateurs/<str:id_user>/basculer/", views_superadmin.utilisateur_basculer, name="utilisateur_basculer"),
    path("utilisateurs/<str:id_user>/supprimer/", views_superadmin.utilisateur_supprimer, name="utilisateur_supprimer"),
]