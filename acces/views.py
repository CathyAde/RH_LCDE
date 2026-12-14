"""
views.py - Les « vues » : le cerveau de l'application.

Une vue est une fonction Python qui reçoit la requête du navigateur
(« request »), prépare les données, puis renvoie une page (HTML) ou
redirige vers une autre adresse.

Le trajet complet d'une page :
  navigateur -> urls.py (trouve la bonne vue) -> views.py (prépare les données
  avec les modèles de models.py) -> template .html (met en forme) -> navigateur
"""
import re
from functools import wraps
from urllib.parse import quote

from django.contrib import messages
from django.contrib.auth.hashers import check_password
from django.db import Error, connection
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .models import Acces, Compte, Module, User

# ---------------------------------------------------------------------------
# CONSTANTES
# ---------------------------------------------------------------------------

# Expression régulière (« regex ») qui décrit un matricule valide :
#   ^      début du texte
#   0      le premier caractère est un 0
#   [0-9]{3}  suivi de exactement 3 chiffres
#   $      fin du texte
# Exemples valides : 0080, 0101. Refusés : 1080, 080, 00A0.
MATRICULE_RE = re.compile(r"^0[0-9]{3}$")
MSG_FORMAT = "Le matricule doit comporter 4 chiffres et commencer par 0 (ex. 0080)."

# Libellés et icônes de l'écran d'accueil, d'après la maquette.
# Ils sont écrits ici (et non lus dans la base) car la base n'est pas modifiée :
# T_ACCES indique seulement si l'accès au module est autorisé (1) ou non (0).
# Format : "code du module": ("libellé affiché", "nom de l'icône")
# Les noms d'icônes correspondent à ceux du fichier templates/acces/_icone.html.
MODULES = {
    "1": ("Agents et familles", "users"),
    "2": ("Gestion du personnel", "briefcase"),
    "3": ("Action sociale", "heart"),
    "4": ("Gestion des formations", "graduation"),
    "5": ("Gestion des carrières", "trending"),
    "6": ("Documents administratifs", "document"),
    "7": ("Paramétrage", "settings"),
}
# Quels modules vont dans quelle colonne de l'écran d'accueil
COLONNE_GAUCHE = ("1", "2", "3")
COLONNE_DROITE = ("4", "5", "6")
# Le module 7 est à part (en bas à gauche) et dépend du rôle, pas de T_ACCES
MODULE_PARAMETRAGE = "7"


# ---------------------------------------------------------------------------
# FONCTIONS UTILITAIRES (réutilisées par plusieurs vues)
# ---------------------------------------------------------------------------

def _trouver(matricule):
    """
    Cherche un utilisateur par son matricule. Retourne None s'il n'existe pas.
    (Le « _ » au début du nom indique une fonction interne à ce fichier.)
    """
    return (
        # select_related : va chercher la fonction, la direction et le type EN MÊME
        # TEMPS que l'utilisateur (une seule requête SQL au lieu de quatre).
        User.objects.select_related("fonction", "direction", "type_user")
        .filter(pk=matricule)  # pk = clé primaire = le matricule
        .first()               # premier résultat, ou None s'il n'y en a aucun
    )


def _utilisateur_connecte(request):
    """
    Retourne l'utilisateur dont la session est ouverte, ou None.
    La « session » est une mémoire côté serveur, liée au navigateur par un cookie :
    on y a rangé le matricule au moment de la connexion.
    """
    matricule = request.session.get("matricule")
    utilisateur = _trouver(matricule) if matricule else None
    # Un utilisateur désactivé perd sa session dès sa prochaine action
    if utilisateur is not None and not utilisateur.actif:
        request.session.flush()
        return None
    return utilisateur


def connecte_requis(vue):
    """
    DÉCORATEUR : à placer au-dessus d'une vue (@connecte_requis) pour
    l'interdire aux personnes non connectées. Elles sont renvoyées vers la connexion.
    Si la personne est connectée, la vue est exécutée et reçoit en plus
    l'utilisateur en 2e argument (après « request »).
    """

    @wraps(vue)  # garde le nom et la description de la vue d'origine
    def enveloppe(request, *args, **kwargs):
        utilisateur = _utilisateur_connecte(request)
        if utilisateur is None:
            return redirect("connexion")  # redirige vers l'adresse nommée « connexion »
        return vue(request, utilisateur, *args, **kwargs)

    return enveloppe


def admin_requis(vue):
    """
    DÉCORATEUR : comme connecte_requis, mais réserve en plus la vue aux administrateurs.
    Un simple utilisateur est renvoyé vers l'accueil avec un message d'erreur.
    """

    @connecte_requis  # d'abord : vérifier qu'une session est ouverte
    @wraps(vue)
    def enveloppe(request, utilisateur, *args, **kwargs):
        if not utilisateur.est_admin:
            # messages : petits messages affichés une seule fois à l'écran suivant
            messages.error(request, "Cet écran est réservé aux administrateurs.")
            return redirect("accueil")
        return vue(request, utilisateur, *args, **kwargs)

    return enveloppe


def _retour_profil(matricule):
    """Redirige vers l'écran de gestion des accès, en gardant le matricule consulté."""
    url = reverse("profil")  # reverse : retrouve l'adresse à partir de son nom
    # On n'ajoute le matricule à l'adresse que s'il a un format valide.
    # quote() protège les caractères spéciaux dans une adresse.
    if MATRICULE_RE.match(matricule or ""):
        url += f"?matricule={quote(matricule)}"
    return redirect(url)


# ---------------------------------------------------------------------------
# ÉCRAN DE CONNEXION
# ---------------------------------------------------------------------------

def connexion(request):
    """Saisie du matricule + mot de passe -> affiche nom, prénom, RÔLE, fonction et direction."""
    utilisateur, erreur = None, None

    if request.method == "POST":
        matricule = request.POST.get("matricule", "").strip()
        mot_de_passe = request.POST.get("mot_de_passe", "")
        if not MATRICULE_RE.match(matricule):
            erreur = MSG_FORMAT
        else:
            candidat = _trouver(matricule)
            if candidat is None:
                erreur = "Matricule inconnu."
            elif not candidat.actif:
                erreur = "Ce compte est désactivé. Contactez l'administrateur."
            else:
                compte = Compte.objects.filter(pk=matricule).first()
                if compte is None:
                    erreur = "Aucun compte pour ce matricule : créez-le d'abord (Créer mon compte)."
                elif not check_password(mot_de_passe, compte.mot_de_passe):
                    erreur = "Mot de passe incorrect."
                else:
                    # Nouvel identifiant de session à chaque connexion (sécurité)
                    request.session.cycle_key()
                    request.session["matricule"] = matricule
                    utilisateur = candidat
    else:
        utilisateur = _utilisateur_connecte(request)

    return render(request, "acces/connexion.html", {"utilisateur": utilisateur, "erreur": erreur})


def deconnexion(request):
    """Bouton « Quitter » : efface la session puis retourne à la connexion."""
    request.session.flush()
    return redirect("connexion")


# ---------------------------------------------------------------------------
# ÉCRAN D'ACCUEIL
# ---------------------------------------------------------------------------

@connecte_requis  # accessible seulement une fois connecté
def accueil(request, utilisateur):
    """Écran d'accueil : modules 1 à 6 (grisés si non autorisés) et Module 7."""

    # Dictionnaire { code du module : autorisé ou non } pour CET utilisateur,
    # construit à partir des lignes de T_ACCES. Exemple : {"1": False, "2": True, ...}
    etat = {a.module_id: a.autorise for a in Acces.objects.filter(user=utilisateur)}

    def carte(id_module):
        """Prépare les infos d'une carte de module pour le template."""
        libelle, icone = MODULES[id_module]
        return {
            "id": id_module,
            "libelle": libelle,
            "icone": icone,
            # etat.get(code, False) : si le module n'a pas de ligne dans T_ACCES,
            # on considère l'accès refusé. bool(...) force un vrai Vrai/Faux.
            "actif": bool(etat.get(id_module, False)),
        }

    parametrage = carte(MODULE_PARAMETRAGE)
    # Le module 7 ne dépend pas de T_ACCES mais du rôle : actif seulement pour un admin
    parametrage["actif"] = utilisateur.est_admin

    return render(
        request,
        "acces/accueil.html",
        {
            "utilisateur": utilisateur,
            # [carte(i) for i in ...] : on fabrique la liste des cartes de chaque colonne
            "gauche": [carte(i) for i in COLONNE_GAUCHE],
            "droite": [carte(i) for i in COLONNE_DROITE],
            "parametrage": parametrage,
        },
    )


@connecte_requis
def module(request, utilisateur, id_module):
    """
    Page provisoire d'un module (1 à 6) : vérifie le droit d'accès puis affiche
    « en cours de développement ». id_module vient de l'adresse (/module/2/).
    """
    if id_module == MODULE_PARAMETRAGE:
        return redirect("profil")  # le module 7 a son propre écran
    if id_module not in MODULES:
        raise Http404("Module inconnu.")  # affiche la page d'erreur 404

    # Vérifie dans T_ACCES que cet utilisateur a bien AUTORISE = 1 pour ce module.
    # Même si le module est grisé à l'écran, quelqu'un pourrait taper l'adresse à la
    # main : cette vérification côté serveur bloque ce contournement.
    if not Acces.objects.filter(user=utilisateur, module=id_module, autorise=True).exists():
        messages.error(request, "Vous n'avez pas accès à ce module.")
        return redirect("accueil")

    # Module 1 : il a ses propres écrans (voir views_agents.py)
    if id_module == "1":
        return redirect("agents_liste")

    # Module 2 : il a ses propres écrans (voir views_personnel.py)
    if id_module == "2":
        return redirect("personnel_accueil")

    # Module 3 : il a ses propres écrans (voir views_actionsociale.py)
    if id_module == "3":
        return redirect("action_sociale_accueil")

    libelle, _ = MODULES[id_module]  # « _ » = valeur ignorée (ici l'icône)
    return render(
        request,
        "acces/module.html",
        {"utilisateur": utilisateur, "id_module": id_module, "libelle": libelle},
    )


# ---------------------------------------------------------------------------
# MODULE 7 : PARAMÉTRAGE (gestion des accès, réservé aux administrateurs)
# ---------------------------------------------------------------------------

@admin_requis
def profil(request, utilisateur):
    """Affiche, pour un matricule saisi, la liste des modules avec 1 (autorisé) ou 0."""
    # request.GET : les paramètres de l'adresse (.../profil/?matricule=0101)
    matricule = request.GET.get("matricule", "").strip()
    cible, lignes, erreur = None, [], None  # « cible » = l'utilisateur consulté

    if matricule:
        if not MATRICULE_RE.match(matricule):
            erreur = MSG_FORMAT
        else:
            cible = _trouver(matricule)
            if cible is None:
                erreur = "Matricule inconnu."

    if cible:
        # Même principe que sur l'accueil : { code du module : autorisé ou non }
        etat = {a.module_id: a.autorise for a in Acces.objects.filter(user=cible)}
        lignes = [
            {
                "id": m.id_module,
                # Libellé de la maquette si on le connaît, sinon celui de la base
                "libelle": MODULES.get(m.id_module, (m.libelle_module,))[0],
                # int(...) transforme Vrai/Faux en 1/0 pour l'affichage
                "autorise": int(etat.get(m.id_module, False)),
            }
            # Tous les modules de T_MODULE, sauf le 7 (qui dépend du rôle)
            for m in Module.objects.exclude(pk=MODULE_PARAMETRAGE)
        ]

    return render(
        request,
        "acces/profil.html",
        {"admin": utilisateur, "matricule": matricule, "cible": cible, "lignes": lignes, "erreur": erreur},
    )


@require_POST   # cette vue n'accepte que l'envoi d'un formulaire (POST), pas une simple visite
@admin_requis
def modifier_acces(request, utilisateur):
    """Reçoit le clic sur « Autoriser » ou « Retirer » et met à jour T_ACCES."""
    matricule = request.POST.get("matricule", "")
    id_module = request.POST.get("module", "")
    # Le formulaire envoie "1" (autoriser) ou "0" (retirer). Toute autre valeur = 0.
    autorise = 1 if request.POST.get("autorise") == "1" else 0

    # On revérifie tout côté serveur : ne jamais faire confiance au formulaire
    if (
        not MATRICULE_RE.match(matricule)
        or len(id_module) != 1
        or id_module == MODULE_PARAMETRAGE
    ):
        messages.error(request, "Données invalides.")
    else:
        try:
            # On appelle la procédure stockée sp_modifier_acces (script SQL 05).
            # Elle met à jour T_ACCES et renseigne MODIFIE_PAR et DATE_MODIFICATION.
            # Les %s sont des emplacements remplis par Django avec la liste fournie
            # juste après : cela protège contre l'« injection SQL » (on n'assemble
            # jamais soi-même le texte de la requête avec les valeurs saisies).
            with connection.cursor() as cur:
                cur.execute(
                    "EXEC dbo.sp_modifier_acces %s, %s, %s, %s",
                    [matricule, id_module, autorise, f"{utilisateur.nom_user} {utilisateur.pren_user}"],
                )
            messages.success(request, f"Accès au module {id_module} mis à jour pour {matricule}.")
        except Error as e:
            # Par exemple : matricule ou module inconnu (erreurs levées par la procédure)
            messages.error(request, f"Modification impossible : {e}")

    return _retour_profil(matricule)

# """
# views.py - Les « vues » : le cerveau de l'application.

# Une vue est une fonction Python qui reçoit la requête du navigateur
# (« request »), prépare les données, puis renvoie une page (HTML) ou
# redirige vers une autre adresse.

# Le trajet complet d'une page :
#   navigateur -> urls.py (trouve la bonne vue) -> views.py (prépare les données
#   avec les modèles de models.py) -> template .html (met en forme) -> navigateur
# """
# import re
# from functools import wraps
# from urllib.parse import quote

# from django.contrib import messages
# from django.contrib.auth.hashers import check_password
# from django.db import Error, connection
# from django.http import Http404
# from django.shortcuts import redirect, render
# from django.urls import reverse
# from django.views.decorators.http import require_POST

# from .models import Acces, Compte, Module, User

# # ---------------------------------------------------------------------------
# # CONSTANTES
# # ---------------------------------------------------------------------------

# # Expression régulière (« regex ») qui décrit un matricule valide :
# #   ^      début du texte
# #   0      le premier caractère est un 0
# #   [0-9]{3}  suivi de exactement 3 chiffres
# #   $      fin du texte
# # Exemples valides : 0080, 0101. Refusés : 1080, 080, 00A0.
# MATRICULE_RE = re.compile(r"^0[0-9]{3}$")
# MSG_FORMAT = "Le matricule doit comporter 4 chiffres et commencer par 0 (ex. 0080)."

# # Libellés et icônes de l'écran d'accueil, d'après la maquette.
# # Ils sont écrits ici (et non lus dans la base) car la base n'est pas modifiée :
# # T_ACCES indique seulement si l'accès au module est autorisé (1) ou non (0).
# # Format : "code du module": ("libellé affiché", "nom de l'icône")
# # Les noms d'icônes correspondent à ceux du fichier templates/acces/_icone.html.
# MODULES = {
#     "1": ("Agents et familles", "users"),
#     "2": ("Gestion du personnel", "briefcase"),
#     "3": ("Action sociale", "heart"),
#     "4": ("Gestion des formations", "graduation"),
#     "5": ("Gestion des carrières", "trending"),
#     "6": ("Documents administratifs", "document"),
#     "7": ("Paramétrage", "settings"),
# }
# # Quels modules vont dans quelle colonne de l'écran d'accueil
# COLONNE_GAUCHE = ("1", "2", "3")
# COLONNE_DROITE = ("4", "5", "6")
# # Le module 7 est à part (en bas à gauche) et dépend du rôle, pas de T_ACCES
# MODULE_PARAMETRAGE = "7"


# # ---------------------------------------------------------------------------
# # FONCTIONS UTILITAIRES (réutilisées par plusieurs vues)
# # ---------------------------------------------------------------------------

# def _trouver(matricule):
#     """
#     Cherche un utilisateur par son matricule. Retourne None s'il n'existe pas.
#     (Le « _ » au début du nom indique une fonction interne à ce fichier.)
#     """
#     return (
#         # select_related : va chercher la fonction, la direction et le type EN MÊME
#         # TEMPS que l'utilisateur (une seule requête SQL au lieu de quatre).
#         User.objects.select_related("fonction", "direction", "type_user")
#         .filter(pk=matricule)  # pk = clé primaire = le matricule
#         .first()               # premier résultat, ou None s'il n'y en a aucun
#     )


# def _utilisateur_connecte(request):
#     """
#     Retourne l'utilisateur dont la session est ouverte, ou None.
#     La « session » est une mémoire côté serveur, liée au navigateur par un cookie :
#     on y a rangé le matricule au moment de la connexion.
#     """
#     matricule = request.session.get("matricule")
#     utilisateur = _trouver(matricule) if matricule else None
#     # Un utilisateur désactivé perd sa session dès sa prochaine action
#     if utilisateur is not None and not utilisateur.actif:
#         request.session.flush()
#         return None
#     return utilisateur


# def connecte_requis(vue):
#     """
#     DÉCORATEUR : à placer au-dessus d'une vue (@connecte_requis) pour
#     l'interdire aux personnes non connectées. Elles sont renvoyées vers la connexion.
#     Si la personne est connectée, la vue est exécutée et reçoit en plus
#     l'utilisateur en 2e argument (après « request »).
#     """

#     @wraps(vue)  # garde le nom et la description de la vue d'origine
#     def enveloppe(request, *args, **kwargs):
#         utilisateur = _utilisateur_connecte(request)
#         if utilisateur is None:
#             return redirect("connexion")  # redirige vers l'adresse nommée « connexion »
#         return vue(request, utilisateur, *args, **kwargs)

#     return enveloppe


# def admin_requis(vue):
#     """
#     DÉCORATEUR : comme connecte_requis, mais réserve en plus la vue aux administrateurs.
#     Un simple utilisateur est renvoyé vers l'accueil avec un message d'erreur.
#     """

#     @connecte_requis  # d'abord : vérifier qu'une session est ouverte
#     @wraps(vue)
#     def enveloppe(request, utilisateur, *args, **kwargs):
#         if not utilisateur.est_admin:
#             # messages : petits messages affichés une seule fois à l'écran suivant
#             messages.error(request, "Cet écran est réservé aux administrateurs.")
#             return redirect("accueil")
#         return vue(request, utilisateur, *args, **kwargs)

#     return enveloppe


# def _retour_profil(matricule):
#     """Redirige vers l'écran de gestion des accès, en gardant le matricule consulté."""
#     url = reverse("profil")  # reverse : retrouve l'adresse à partir de son nom
#     # On n'ajoute le matricule à l'adresse que s'il a un format valide.
#     # quote() protège les caractères spéciaux dans une adresse.
#     if MATRICULE_RE.match(matricule or ""):
#         url += f"?matricule={quote(matricule)}"
#     return redirect(url)


# # ---------------------------------------------------------------------------
# # ÉCRAN DE CONNEXION
# # ---------------------------------------------------------------------------

# def connexion(request):
#     """Saisie du matricule + mot de passe -> affiche nom, prénom, RÔLE, fonction et direction."""
#     utilisateur, erreur = None, None

#     if request.method == "POST":
#         matricule = request.POST.get("matricule", "").strip()
#         mot_de_passe = request.POST.get("mot_de_passe", "")
#         if not MATRICULE_RE.match(matricule):
#             erreur = MSG_FORMAT
#         else:
#             candidat = _trouver(matricule)
#             if candidat is None:
#                 erreur = "Matricule inconnu."
#             elif not candidat.actif:
#                 erreur = "Ce compte est désactivé. Contactez l'administrateur."
#             else:
#                 compte = Compte.objects.filter(pk=matricule).first()
#                 if compte is None:
#                     erreur = "Aucun compte pour ce matricule : créez-le d'abord (Créer mon compte)."
#                 elif not check_password(mot_de_passe, compte.mot_de_passe):
#                     erreur = "Mot de passe incorrect."
#                 else:
#                     # Nouvel identifiant de session à chaque connexion (sécurité)
#                     request.session.cycle_key()
#                     request.session["matricule"] = matricule
#                     utilisateur = candidat
#     else:
#         utilisateur = _utilisateur_connecte(request)

#     return render(request, "acces/connexion.html", {"utilisateur": utilisateur, "erreur": erreur})


# def deconnexion(request):
#     """Bouton « Quitter » : efface la session puis retourne à la connexion."""
#     request.session.flush()
#     return redirect("connexion")


# # ---------------------------------------------------------------------------
# # ÉCRAN D'ACCUEIL
# # ---------------------------------------------------------------------------

# @connecte_requis  # accessible seulement une fois connecté
# def accueil(request, utilisateur):
#     """Écran d'accueil : modules 1 à 6 (grisés si non autorisés) et Module 7."""

#     # Dictionnaire { code du module : autorisé ou non } pour CET utilisateur,
#     # construit à partir des lignes de T_ACCES. Exemple : {"1": False, "2": True, ...}
#     etat = {a.module_id: a.autorise for a in Acces.objects.filter(user=utilisateur)}

#     def carte(id_module):
#         """Prépare les infos d'une carte de module pour le template."""
#         libelle, icone = MODULES[id_module]
#         return {
#             "id": id_module,
#             "libelle": libelle,
#             "icone": icone,
#             # etat.get(code, False) : si le module n'a pas de ligne dans T_ACCES,
#             # on considère l'accès refusé. bool(...) force un vrai Vrai/Faux.
#             "actif": bool(etat.get(id_module, False)),
#         }

#     parametrage = carte(MODULE_PARAMETRAGE)
#     # Le module 7 ne dépend pas de T_ACCES mais du rôle : actif seulement pour un admin
#     parametrage["actif"] = utilisateur.est_admin

#     return render(
#         request,
#         "acces/accueil.html",
#         {
#             "utilisateur": utilisateur,
#             # [carte(i) for i in ...] : on fabrique la liste des cartes de chaque colonne
#             "gauche": [carte(i) for i in COLONNE_GAUCHE],
#             "droite": [carte(i) for i in COLONNE_DROITE],
#             "parametrage": parametrage,
#         },
#     )


# @connecte_requis
# def module(request, utilisateur, id_module):
#     """
#     Page provisoire d'un module (1 à 6) : vérifie le droit d'accès puis affiche
#     « en cours de développement ». id_module vient de l'adresse (/module/2/).
#     """
#     if id_module == MODULE_PARAMETRAGE:
#         return redirect("profil")  # le module 7 a son propre écran
#     if id_module not in MODULES:
#         raise Http404("Module inconnu.")  # affiche la page d'erreur 404

#     # Vérifie dans T_ACCES que cet utilisateur a bien AUTORISE = 1 pour ce module.
#     # Même si le module est grisé à l'écran, quelqu'un pourrait taper l'adresse à la
#     # main : cette vérification côté serveur bloque ce contournement.
#     if not Acces.objects.filter(user=utilisateur, module=id_module, autorise=True).exists():
#         messages.error(request, "Vous n'avez pas accès à ce module.")
#         return redirect("accueil")

#     # Module 1 : il a ses propres écrans (voir views_agents.py)
#     if id_module == "1":
#         return redirect("agents_liste")

#     # Module 2 : il a ses propres écrans (voir views_personnel.py)
#     if id_module == "2":
#         return redirect("personnel_accueil")

#     libelle, _ = MODULES[id_module]  # « _ » = valeur ignorée (ici l'icône)
#     return render(
#         request,
#         "acces/module.html",
#         {"utilisateur": utilisateur, "id_module": id_module, "libelle": libelle},
#     )


# # ---------------------------------------------------------------------------
# # MODULE 7 : PARAMÉTRAGE (gestion des accès, réservé aux administrateurs)
# # ---------------------------------------------------------------------------

# @admin_requis
# def profil(request, utilisateur):
#     """Affiche, pour un matricule saisi, la liste des modules avec 1 (autorisé) ou 0."""
#     # request.GET : les paramètres de l'adresse (.../profil/?matricule=0101)
#     matricule = request.GET.get("matricule", "").strip()
#     cible, lignes, erreur = None, [], None  # « cible » = l'utilisateur consulté

#     if matricule:
#         if not MATRICULE_RE.match(matricule):
#             erreur = MSG_FORMAT
#         else:
#             cible = _trouver(matricule)
#             if cible is None:
#                 erreur = "Matricule inconnu."

#     if cible:
#         # Même principe que sur l'accueil : { code du module : autorisé ou non }
#         etat = {a.module_id: a.autorise for a in Acces.objects.filter(user=cible)}
#         lignes = [
#             {
#                 "id": m.id_module,
#                 # Libellé de la maquette si on le connaît, sinon celui de la base
#                 "libelle": MODULES.get(m.id_module, (m.libelle_module,))[0],
#                 # int(...) transforme Vrai/Faux en 1/0 pour l'affichage
#                 "autorise": int(etat.get(m.id_module, False)),
#             }
#             # Tous les modules de T_MODULE, sauf le 7 (qui dépend du rôle)
#             for m in Module.objects.exclude(pk=MODULE_PARAMETRAGE)
#         ]

#     return render(
#         request,
#         "acces/profil.html",
#         {"admin": utilisateur, "matricule": matricule, "cible": cible, "lignes": lignes, "erreur": erreur},
#     )


# @require_POST   # cette vue n'accepte que l'envoi d'un formulaire (POST), pas une simple visite
# @admin_requis
# def modifier_acces(request, utilisateur):
#     """Reçoit le clic sur « Autoriser » ou « Retirer » et met à jour T_ACCES."""
#     matricule = request.POST.get("matricule", "")
#     id_module = request.POST.get("module", "")
#     # Le formulaire envoie "1" (autoriser) ou "0" (retirer). Toute autre valeur = 0.
#     autorise = 1 if request.POST.get("autorise") == "1" else 0

#     # On revérifie tout côté serveur : ne jamais faire confiance au formulaire
#     if (
#         not MATRICULE_RE.match(matricule)
#         or len(id_module) != 1
#         or id_module == MODULE_PARAMETRAGE
#     ):
#         messages.error(request, "Données invalides.")
#     else:
#         try:
#             # On appelle la procédure stockée sp_modifier_acces (script SQL 05).
#             # Elle met à jour T_ACCES et renseigne MODIFIE_PAR et DATE_MODIFICATION.
#             # Les %s sont des emplacements remplis par Django avec la liste fournie
#             # juste après : cela protège contre l'« injection SQL » (on n'assemble
#             # jamais soi-même le texte de la requête avec les valeurs saisies).
#             with connection.cursor() as cur:
#                 cur.execute(
#                     "EXEC dbo.sp_modifier_acces %s, %s, %s, %s",
#                     [matricule, id_module, autorise, f"{utilisateur.nom_user} {utilisateur.pren_user}"],
#                 )
#             messages.success(request, f"Accès au module {id_module} mis à jour pour {matricule}.")
#         except Error as e:
#             # Par exemple : matricule ou module inconnu (erreurs levées par la procédure)
#             messages.error(request, f"Modification impossible : {e}")

#     return _retour_profil(matricule)