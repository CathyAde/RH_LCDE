"""
charger_directions_fonctions.py - Commande Django qui remplit T_DIRECTION et T_FONCTION
avec les directions et fonctions courantes d'une entreprise.

Emplacement du fichier (les dossiers « management » et « commands » doivent chacun
contenir un fichier __init__.py vide, sinon Django ne trouve pas la commande) :

    acces/management/__init__.py
    acces/management/commands/__init__.py
    acces/management/commands/charger_directions_fonctions.py

Utilisation (dans le terminal, venv activé) :

    python manage.py charger_directions_fonctions --simuler   # montre ce qui serait ajouté
    python manage.py charger_directions_fonctions             # ajoute vraiment

On peut la relancer sans risque : ce qui existe déjà n'est jamais dupliqué ni modifié.
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from acces.models import Direction, Fonction

# Nom écrit dans la colonne CREE_PAR (colonne d'audit obligatoire dans toutes les tables)
AUTEUR = "Système"

# ---------------------------------------------------------------------------
# DONNÉES À CHARGER
# Modifie librement ces deux listes avant de lancer la commande : une ligne = un libellé.
# ---------------------------------------------------------------------------

DIRECTIONS = [
    "Direction Générale",
    "Secrétariat Général",
    "Direction des Ressources Humaines",
    "Direction des Finances et de la Comptabilité",
    "Direction Commerciale et Clientèle",
    "Direction du Recouvrement",
    "Direction Technique et de l'Exploitation",
    # Métiers de l'eau : captage, traitement, distribution, branchements, laboratoire
    "Direction de la Production d'Eau Potable",
    "Direction de la Distribution",
    "Direction des Branchements et du Comptage",
    "Direction des Études et des Travaux",
    "Direction de la Maintenance et de l'Électromécanique",
    "Direction du Laboratoire et de la Qualité de l'Eau",
    "Direction des Systèmes d'Information",
    "Direction Juridique et de la Conformité",
    "Direction des Achats et de l'Approvisionnement",
    "Direction de la Logistique et des Moyens Généraux",
    "Direction Qualité, Hygiène, Sécurité et Environnement",
    "Direction de la Communication",
    "Direction de l'Audit et du Contrôle de Gestion",
    "Direction de la Formation et du Développement",
]

FONCTIONS = [
    # Encadrement
    "Directeur Général",
    "Directeur Général Adjoint",
    "Secrétaire Général",
    "Directeur",
    "Directeur Adjoint",
    "Chef de Département",
    "Chef de Service",
    "Chef de Bureau",
    "Chef d'Équipe",
    # Ressources humaines et administration
    "Responsable des Ressources Humaines",
    "Gestionnaire RH",
    "Chargé de Recrutement",
    "Chargé de Paie",
    "Chargé de Formation",
    "Assistant de Direction",
    "Secrétaire",
    "Archiviste",
    "Standardiste",
    # Finances et comptabilité
    "Directeur Financier",
    "Chef Comptable",
    "Comptable",
    "Contrôleur de Gestion",
    "Trésorier",
    "Caissier",
    "Auditeur Interne",
    # Commercial, marketing et communication
    "Responsable Commercial",
    "Chargé de Clientèle",
    "Responsable Marketing",
    "Chargé de Communication",
    # Technique et production
    "Ingénieur",
    "Technicien",
    "Technicien Supérieur",
    "Opérateur",
    "Électricien",
    "Mécanicien",
    "Magasinier",
    "Conducteur de Travaux",
    # Informatique
    "Responsable Informatique",
    "Développeur",
    "Analyste",
    "Administrateur Systèmes et Réseaux",
    "Technicien Support Informatique",
    # Juridique, qualité, achats, logistique
    "Juriste",
    "Responsable Qualité",
    "Responsable HSE",
    "Responsable Logistique",
    "Responsable des Achats",
    "Acheteur",
    # Production d'eau potable (captage, traitement, pompage)
    "Chef de Station de Traitement",
    "Opérateur de Station de Traitement",
    "Opérateur de Pompage",
    "Opérateur de Supervision",
    "Ingénieur Hydraulicien",
    "Chimiste",
    "Technicien de Laboratoire",
    "Responsable du Laboratoire",
    # Distribution, réseaux et branchements
    "Chef de Réseau",
    "Chef de Secteur",
    "Chef de Centre",
    "Chef d'Agence",
    "Chef de Chantier",
    "Fontainier",
    "Plombier",
    "Poseur de Branchements",
    "Électromécanicien",
    "Dessinateur Projeteur",
    "Topographe",
    "Chargé de la Lutte contre les Pertes d'Eau",
    # Clientèle, relève, facturation et recouvrement
    "Chargé de Facturation",
    "Agent Commercial",
    "Agent d'Accueil",
    "Releveur de Compteurs",
    "Agent de Recouvrement",
    "Agent de Coupure et de Remise en Service",
    # Conseil et santé au travail
    "Conseiller Technique",
    "Médecin du Travail",
    "Infirmier",
    # Services généraux
    "Chauffeur",
    "Agent de Sécurité",
    "Agent d'Entretien",
    "Agent de Maintenance",
    "Planton",
]


def _charger(modele, champ_id, champ_libelle, libelles, simuler, sortie):
    """
    Ajoute dans la table du « modele » les libellés qui n'y sont pas encore.
    Retourne le nombre de lignes ajoutées.
    """
    # On lit ce qui existe déjà : (code, libellé) de chaque ligne
    existants = list(modele.objects.values_list(champ_id, champ_libelle))
    codes_pris = {code for code, _ in existants}
    # casefold() = minuscules robustes : « Comptable » et « comptable » sont le même libellé
    # (la colonne est UNIQUE en base, donc on évite l'erreur en vérifiant avant)
    # (dictionnaire { libellé : code } pour pouvoir afficher le code des lignes déjà présentes)
    libelles_connus = {libelle.casefold(): code for code, libelle in existants}

    # Les codes font 2 caractères (CHAR(2)) : on prend le plus petit code libre « 01 » à « 99 »
    codes_libres = (f"{n:02d}" for n in range(1, 100) if f"{n:02d}" not in codes_pris)

    ajoutes = 0
    for libelle in libelles:
        if libelle.casefold() in libelles_connus:
            # Déjà présent : on ne touche à rien, mais on l'affiche (« = ») pour que le
            # résultat montre la liste COMPLÈTE et pas seulement les nouveautés
            sortie.write(f"  = {libelles_connus[libelle.casefold()]}  {libelle} (déjà présent)")
            continue
        try:
            code = next(codes_libres)
        except StopIteration:
            # Plus de place : CHAR(2) ne permet que 99 codes numériques
            raise CommandError(f"Plus de code libre (01 à 99) pour {modele.__name__}.")

        sortie.write(f"  + {code}  {libelle}")
        if not simuler:
            # objects.create : INSERT direct. L'audit (date de création) est rempli par Django.
            modele.objects.create(**{champ_id: code, champ_libelle: libelle, "cree_par": AUTEUR})
        libelles_connus[libelle.casefold()] = code
        ajoutes += 1
    return ajoutes


class Command(BaseCommand):
    help = "Charge les directions et fonctions courantes d'une entreprise (sans doublon)."

    def add_arguments(self, parser):
        # --simuler : affiche les ajouts prévus sans rien écrire en base
        parser.add_argument(
            "--simuler", action="store_true", help="Affiche ce qui serait ajouté, sans écrire en base."
        )

    # atomic : si une erreur survient au milieu, TOUT est annulé (pas de chargement à moitié)
    @transaction.atomic
    def handle(self, *args, **options):
        simuler = options["simuler"]
        self.stdout.write(self.style.MIGRATE_HEADING("Directions"))
        nb_dir = _charger(
            Direction, "id_direction", "libelle_direction", DIRECTIONS, simuler, self.stdout
        )
        self.stdout.write(self.style.MIGRATE_HEADING("Fonctions"))
        nb_fon = _charger(
            Fonction, "id_fonction", "libelle_fonction", FONCTIONS, simuler, self.stdout
        )

        verbe = "seraient ajoutées" if simuler else "ajoutées"
        self.stdout.write(
            self.style.SUCCESS(f"Terminé : {nb_dir} direction(s) et {nb_fon} fonction(s) {verbe}.")
        )