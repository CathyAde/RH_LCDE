"""
models.py - Les « modèles » Django de l'app « acces ».

Un modèle = une classe Python qui représente UNE TABLE de la base de données.
Chaque attribut de la classe = une colonne de la table.

IMPORTANT : les tables existent déjà dans SQL Server (créées avec les scripts
SQL 01 à 07). Django ne doit donc ni les créer ni les modifier : c'est le rôle
de « managed = False » dans la classe Meta de chaque modèle.
"""
from django.core.validators import MinValueValidator
from django.db import models

# Codes de la table T_TYPE_USER (les rôles) :
#   0 = Super administrateur, 1 = Administrateur, 2 = Utilisateur
ROLE_SUPER_ADMIN = "0"
ROLE_ADMIN = "1"
ROLE_UTILISATEUR = "2"
# Codes des rôles qui ont les droits d'administration (module 7).
# Le super administrateur a aussi les droits d'un administrateur.
ROLES_ADMIN = ("0", "1")


class AuditMixin(models.Model):
    """
    Les 4 colonnes d'audit présentes dans TOUTES les tables :
    qui a créé / modifié la ligne, et quand.
    « abstract = True » : cette classe ne correspond à aucune table.
    """

    date_creation = models.DateTimeField(db_column="DATE_CREATION", auto_now_add=True)
    cree_par = models.CharField(db_column="CREE_PAR", max_length=200)
    date_modification = models.DateTimeField(db_column="DATE_MODIFICATION", null=True, blank=True)
    modifie_par = models.CharField(db_column="MODIFIE_PAR", max_length=200, null=True, blank=True)

    class Meta:
        abstract = True


class Direction(AuditMixin):
    """Table T_DIRECTION : les directions de l'entreprise."""

    id_direction = models.CharField(db_column="ID_DIRECTION", max_length=2, primary_key=True)
    libelle_direction = models.CharField(db_column="LIBELLE_DIRECTION", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_DIRECTION"
        ordering = ["id_direction"]

    def __str__(self):
        return self.libelle_direction


class Fonction(AuditMixin):
    """Table T_FONCTION : les fonctions (Directeur Général, Chef de Service...)."""

    id_fonction = models.CharField(db_column="ID_FONCTION", max_length=2, primary_key=True)
    libelle_fonction = models.CharField(db_column="LIBELLE_FONCTION", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_FONCTION"
        ordering = ["id_fonction"]

    def __str__(self):
        return self.libelle_fonction


class TypeUser(AuditMixin):
    """Table T_TYPE_USER : les rôles (1 = Administrateur, 2 = Utilisateur)."""

    id_type_user = models.CharField(db_column="ID_TYPE_USER", max_length=1, primary_key=True)
    libelle_type_user = models.CharField(db_column="LIBELLE_TYPE_USER", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_TYPE_USER"
        ordering = ["id_type_user"]

    def __str__(self):
        return self.libelle_type_user


class Module(AuditMixin):
    """Table T_MODULE : les modules de l'application."""

    id_module = models.CharField(db_column="ID_MODULE", max_length=1, primary_key=True)
    libelle_module = models.CharField(db_column="LIBELLE_MODULE", max_length=100)

    class Meta:
        managed = False
        db_table = "T_MODULE"
        ordering = ["id_module"]

    def __str__(self):
        return self.libelle_module


class User(AuditMixin):
    """
    Table T_USER : un utilisateur, identifié par son matricule
    (4 chiffres, commence par 0, ex. 0080).
    """

    id_user = models.CharField(db_column="ID_USER", max_length=4, primary_key=True)
    direction = models.ForeignKey(
        Direction, db_column="ID_DIRECTION", on_delete=models.PROTECT, related_name="users"
    )
    type_user = models.ForeignKey(
        TypeUser, db_column="ID_TYPE_USER", on_delete=models.PROTECT, related_name="users"
    )
    fonction = models.ForeignKey(
        Fonction, db_column="ID_FONCTION", on_delete=models.PROTECT, related_name="users"
    )
    nom_user = models.CharField(db_column="NOM_USER", max_length=100)
    pren_user = models.CharField(db_column="PREN_USER", max_length=100)
    # Vrai (1) : l'utilisateur peut se connecter ; Faux (0) : compte désactivé (script SQL 12)
    actif = models.BooleanField(db_column="ACTIF", default=True)

    class Meta:
        managed = False
        db_table = "T_USER"
        ordering = ["id_user"]

    @property
    def est_admin(self):
        """Vrai si le rôle de l'utilisateur fait partie de ROLES_ADMIN."""
        return self.type_user_id in ROLES_ADMIN

    @property
    def est_super_admin(self):
        """Vrai pour le super administrateur (celui qui crée les administrateurs et les utilisateurs)."""
        return self.type_user_id == ROLE_SUPER_ADMIN

    @property
    def role(self):
        """Libellé du rôle, tel qu'il est dans T_TYPE_USER."""
        return self.type_user.libelle_type_user

    def __str__(self):
        return f"{self.id_user} - {self.nom_user} {self.pren_user}"


class Acces(AuditMixin):
    """
    Table T_ACCES : l'accès d'un utilisateur à un module.
    autorise = True (1) : accès autorisé ; False (0) : accès refusé.
    Clé primaire composée de (ID_USER, ID_MODULE).
    """

    pk = models.CompositePrimaryKey("user", "module")
    user = models.ForeignKey(
        User, db_column="ID_USER", on_delete=models.CASCADE, related_name="acces"
    )
    module = models.ForeignKey(
        Module, db_column="ID_MODULE", on_delete=models.CASCADE, related_name="acces"
    )
    autorise = models.BooleanField(db_column="AUTORISE", default=False)

    class Meta:
        managed = False
        db_table = "T_ACCES"

    def __str__(self):
        return f"{self.user_id}.{self.module_id} = {int(self.autorise)}"


# ===========================================================================
# MODULE 1 : AGENTS ET FAMILLES
# Ces 4 modèles correspondent aux tables créées par le script SQL 08.
# Comme pour les autres : managed = False (Django ne touche pas à la structure).
# ===========================================================================

# Choix possibles pour la colonne SEXE (la base stocke « M » ou « F »).
# Format : (valeur stockée, texte affiché dans la liste déroulante).
SEXES = [("M", "Masculin"), ("F", "Féminin")]


class SituationFamiliale(AuditMixin):
    """Table T_SITUATION_FAMILIALE : Célibataire, Marié(e), Divorcé(e), Veuf(ve)."""

    id_situation_familiale = models.CharField(
        db_column="ID_SITUATION_FAMILIALE", max_length=1, primary_key=True
    )
    libelle_situation_familiale = models.CharField(
        db_column="LIBELLE_SITUATION_FAMILIALE", max_length=100, unique=True
    )

    class Meta:
        managed = False
        db_table = "T_SITUATION_FAMILIALE"
        ordering = ["id_situation_familiale"]

    def __str__(self):
        return self.libelle_situation_familiale


class LienParente(AuditMixin):
    """Table T_LIEN_PARENTE : Conjoint, Enfant, Père, Mère."""

    id_lien_parente = models.CharField(db_column="ID_LIEN_PARENTE", max_length=2, primary_key=True)
    libelle_lien_parente = models.CharField(
        db_column="LIBELLE_LIEN_PARENTE", max_length=100, unique=True
    )

    class Meta:
        managed = False
        db_table = "T_LIEN_PARENTE"
        ordering = ["id_lien_parente"]

    def __str__(self):
        return self.libelle_lien_parente


class Agent(AuditMixin):
    """Table T_AGENT : la fiche d'un agent, identifié par son matricule."""

    id_agent = models.CharField(db_column="ID_AGENT", max_length=4, primary_key=True)
    nom_agent = models.CharField(db_column="NOM_AGENT", max_length=100)
    pren_agent = models.CharField(db_column="PREN_AGENT", max_length=100)
    # choices=SEXES : le formulaire propose une liste déroulante au lieu d'un champ libre
    sexe = models.CharField(db_column="SEXE", max_length=1, choices=SEXES)
    date_naissance = models.DateField(db_column="DATE_NAISSANCE")
    # null=True / blank=True : colonnes facultatives (NULL en base, vides autorisées au formulaire)
    lieu_naissance = models.CharField(db_column="LIEU_NAISSANCE", max_length=100, null=True, blank=True)
    nationalite = models.CharField(db_column="NATIONALITE", max_length=100, null=True, blank=True)
    # Clés étrangères : on retrouve directement l'objet lié (agent.direction.libelle_direction)
    situation_familiale = models.ForeignKey(
        SituationFamiliale, db_column="ID_SITUATION_FAMILIALE",
        on_delete=models.PROTECT, related_name="agents",
    )
    direction = models.ForeignKey(
        Direction, db_column="ID_DIRECTION", on_delete=models.PROTECT, related_name="agents"
    )
    fonction = models.ForeignKey(
        Fonction, db_column="ID_FONCTION", on_delete=models.PROTECT, related_name="agents"
    )
    date_entree = models.DateField(db_column="DATE_ENTREE")
    telephone = models.CharField(db_column="TELEPHONE", max_length=30, null=True, blank=True)
    # EmailField : même stockage qu'un texte, mais le formulaire vérifie le format (a@b.cd)
    email = models.EmailField(db_column="EMAIL", max_length=200, null=True, blank=True)
    adresse = models.CharField(db_column="ADRESSE", max_length=300, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_AGENT"
        ordering = ["id_agent"]

    def __str__(self):
        return f"{self.id_agent} - {self.nom_agent} {self.pren_agent}"


class MembreFamille(AuditMixin):
    """Table T_MEMBRE_FAMILLE : conjoint, enfants, parents d'un agent."""

    # AutoField : numéro attribué automatiquement par SQL Server (colonne IDENTITY)
    id_membre_famille = models.AutoField(db_column="ID_MEMBRE_FAMILLE", primary_key=True)
    # related_name="membres" : agent.membres.all() donne tous les membres de sa famille
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.CASCADE, related_name="membres"
    )
    lien_parente = models.ForeignKey(
        LienParente, db_column="ID_LIEN_PARENTE", on_delete=models.PROTECT, related_name="membres"
    )
    nom_membre = models.CharField(db_column="NOM_MEMBRE", max_length=100)
    pren_membre = models.CharField(db_column="PREN_MEMBRE", max_length=100)
    sexe = models.CharField(db_column="SEXE", max_length=1, choices=SEXES)
    date_naissance = models.DateField(db_column="DATE_NAISSANCE")
    a_charge = models.BooleanField(db_column="A_CHARGE", default=False)

    class Meta:
        managed = False
        db_table = "T_MEMBRE_FAMILLE"
        ordering = ["date_naissance"]  # du plus âgé au plus jeune

    def __str__(self):
        return f"{self.nom_membre} {self.pren_membre} ({self.lien_parente})"


# ===========================================================================
# COMPTE : mot de passe d'un utilisateur (table T_COMPTE, script SQL 09)
# ===========================================================================

class Compte(AuditMixin):
    """
    Table T_COMPTE : le mot de passe (haché) d'un utilisateur.
    OneToOneField + primary_key : un matricule ne peut avoir qu'UN SEUL compte.
    """

    user = models.OneToOneField(
        User, db_column="ID_USER", primary_key=True, on_delete=models.CASCADE, related_name="compte"
    )
    mot_de_passe = models.CharField(db_column="MOT_DE_PASSE", max_length=255)

    class Meta:
        managed = False
        db_table = "T_COMPTE"

    def __str__(self):
        return f"Compte {self.user_id}"


# ===========================================================================
# MODULE 2 : GESTION DU PERSONNEL  (tables créées par le script SQL 10)
# À COLLER À LA FIN de models.py
# ===========================================================================

class TypeMouvement(AuditMixin):
    """Table T_TYPE_MOUVEMENT : les 12 types (congés, détachements, mutations...)."""

    id_type_mouvement = models.CharField(db_column="ID_TYPE_MOUVEMENT", max_length=2, primary_key=True)
    libelle_type_mouvement = models.CharField(
        db_column="LIBELLE_TYPE_MOUVEMENT", max_length=100, unique=True
    )

    class Meta:
        managed = False
        db_table = "T_TYPE_MOUVEMENT"
        ordering = ["id_type_mouvement"]

    def __str__(self):
        return self.libelle_type_mouvement


class Mouvement(AuditMixin):
    """Table T_MOUVEMENT : un événement de la carrière d'un agent (un type, une période, une décision)."""

    id_mouvement = models.AutoField(db_column="ID_MOUVEMENT", primary_key=True)
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.PROTECT, related_name="mouvements"
    )
    type_mouvement = models.ForeignKey(
        TypeMouvement, db_column="ID_TYPE_MOUVEMENT", on_delete=models.PROTECT, related_name="mouvements"
    )
    date_debut = models.DateField(db_column="DATE_DEBUT")
    date_fin = models.DateField(db_column="DATE_FIN", null=True, blank=True)
    num_decision = models.CharField(db_column="NUM_DECISION", max_length=50, null=True, blank=True)
    date_decision = models.DateField(db_column="DATE_DECISION", null=True, blank=True)
    motif = models.CharField(db_column="MOTIF", max_length=300, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)
    # Colonnes propres à certains types : mutations (directions), nominations (fonction)
    direction_origine = models.ForeignKey(
        Direction, db_column="ID_DIRECTION_ORIGINE", on_delete=models.PROTECT,
        null=True, blank=True, related_name="mutations_origine",
    )
    direction_destination = models.ForeignKey(
        Direction, db_column="ID_DIRECTION_DESTINATION", on_delete=models.PROTECT,
        null=True, blank=True, related_name="mutations_destination",
    )
    fonction_nouvelle = models.ForeignKey(
        Fonction, db_column="ID_FONCTION_NOUVELLE", on_delete=models.PROTECT,
        null=True, blank=True, related_name="nominations",
    )

    class Meta:
        managed = False
        db_table = "T_MOUVEMENT"
        ordering = ["-date_debut", "-id_mouvement"]  # le plus récent d'abord

    def __str__(self):
        return f"{self.type_mouvement} - {self.agent_id} ({self.date_debut})"


# ===========================================================================
# MODULE 3 : ACTION SOCIALE  (tables créées par le script SQL 13)
# ===========================================================================

# Bénéficiaire d'une action sociale : un code d'une lettre stocké dans la base.
BENEFICIAIRES = [("A", "Agent"), ("C", "Conjoint"), ("E", "Enfant"), ("P", "Père"), ("M", "Mère")]

# Quels bénéficiaires pour quel type (d'après le cahier des charges) :
# décès (01) : agent, conjoint, enfant, père, mère ; les trois autres : agent, conjoint, enfant.
TYPES_ACTION_BENEFICIAIRES = {
    "01": ("A", "C", "E", "P", "M"),
    "02": ("A", "C", "E"),
    "03": ("A", "C", "E"),
    "04": ("A", "C", "E"),
}


class TypeActionSociale(AuditMixin):
    """Table T_TYPE_ACTION_SOCIALE : Décès, Hospitalisations, Frais pharmaceutiques, Soins médicaux."""

    id_type_action = models.CharField(db_column="ID_TYPE_ACTION", max_length=2, primary_key=True)
    libelle_type_action = models.CharField(db_column="LIBELLE_TYPE_ACTION", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_TYPE_ACTION_SOCIALE"
        ordering = ["id_type_action"]

    def __str__(self):
        return self.libelle_type_action


class ActionSociale(AuditMixin):
    """Table T_ACTION_SOCIALE : un événement (décès, hospitalisation, frais, soins) d'un agent ou de sa famille."""

    id_action = models.AutoField(db_column="ID_ACTION", primary_key=True)
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.PROTECT, related_name="actions_sociales"
    )
    type_action = models.ForeignKey(
        TypeActionSociale, db_column="ID_TYPE_ACTION", on_delete=models.PROTECT, related_name="actions"
    )
    # A = l'agent lui-même ; C / E / P / M = un membre de sa famille (colonne « membre »)
    beneficiaire = models.CharField(db_column="BENEFICIAIRE", max_length=1, choices=BENEFICIAIRES)
    membre = models.ForeignKey(
        MembreFamille, db_column="ID_MEMBRE_FAMILLE", on_delete=models.PROTECT,
        null=True, blank=True, related_name="actions_sociales",
    )
    date_evenement = models.DateField(db_column="DATE_EVENEMENT")
    date_fin = models.DateField(db_column="DATE_FIN", null=True, blank=True)  # sortie d'hospitalisation
    etablissement = models.CharField(db_column="ETABLISSEMENT", max_length=150, null=True, blank=True)
    motif = models.CharField(db_column="MOTIF", max_length=300, null=True, blank=True)
    montant = models.DecimalField(
        db_column="MONTANT", max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    reference = models.CharField(db_column="REFERENCE", max_length=50, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_ACTION_SOCIALE"
        ordering = ["-date_evenement", "-id_action"]  # le plus récent d'abord

    def __str__(self):
        return f"{self.type_action} - {self.agent_id} ({self.date_evenement})"


# ===========================================================================
# MODULE 4 : GESTION DES FORMATIONS  (tables créées par le script SQL 14)
# ===========================================================================

class Formation(AuditMixin):
    """Table T_FORMATION : une formation professionnelle suivie par un agent."""

    id_formation = models.AutoField(db_column="ID_FORMATION", primary_key=True)
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.PROTECT, related_name="formations"
    )
    intitule = models.CharField(db_column="INTITULE", max_length=200)
    organisme = models.CharField(db_column="ORGANISME", max_length=150, null=True, blank=True)
    lieu = models.CharField(db_column="LIEU", max_length=150, null=True, blank=True)
    date_debut = models.DateField(db_column="DATE_DEBUT")
    date_fin = models.DateField(db_column="DATE_FIN", null=True, blank=True)
    cout = models.DecimalField(
        db_column="COUT", max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    diplome = models.CharField(db_column="DIPLOME", max_length=150, null=True, blank=True)
    reference = models.CharField(db_column="REFERENCE", max_length=50, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_FORMATION"
        ordering = ["-date_debut", "-id_formation"]  # le plus récent d'abord

    def __str__(self):
        return f"{self.intitule} - {self.agent_id} ({self.date_debut})"


class Stage(AuditMixin):
    """
    Table T_STAGE : un stage d'étudiant. Le stagiaire n'est pas un agent : son identité
    est enregistrée dans la ligne du stage. Le tuteur (facultatif) est un agent de l'entreprise.
    """

    id_stage = models.AutoField(db_column="ID_STAGE", primary_key=True)
    nom_stagiaire = models.CharField(db_column="NOM_STAGIAIRE", max_length=100)
    pren_stagiaire = models.CharField(db_column="PREN_STAGIAIRE", max_length=100)
    sexe = models.CharField(db_column="SEXE", max_length=1, choices=SEXES, null=True, blank=True)
    telephone = models.CharField(db_column="TELEPHONE", max_length=30, null=True, blank=True)
    email = models.EmailField(db_column="EMAIL", max_length=200, null=True, blank=True)
    etablissement = models.CharField(db_column="ETABLISSEMENT", max_length=150)
    filiere = models.CharField(db_column="FILIERE", max_length=150, null=True, blank=True)
    niveau = models.CharField(db_column="NIVEAU", max_length=50, null=True, blank=True)
    direction = models.ForeignKey(
        Direction, db_column="ID_DIRECTION", on_delete=models.PROTECT, related_name="stages"
    )
    tuteur = models.ForeignKey(
        Agent, db_column="ID_AGENT_TUTEUR", on_delete=models.PROTECT,
        null=True, blank=True, related_name="stages_encadres",
    )
    date_debut = models.DateField(db_column="DATE_DEBUT")
    date_fin = models.DateField(db_column="DATE_FIN")
    theme = models.CharField(db_column="THEME", max_length=300, null=True, blank=True)
    gratification = models.DecimalField(
        db_column="GRATIFICATION", max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    reference = models.CharField(db_column="REFERENCE", max_length=50, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_STAGE"
        ordering = ["-date_debut", "-id_stage"]

    def __str__(self):
        return f"{self.nom_stagiaire} {self.pren_stagiaire} ({self.etablissement})"


# ===========================================================================
# MODULE 5 : GESTION DES CARRIÈRES  (tables créées par le script SQL 15)
# ===========================================================================

def _situation(categorie, echelon):
    """Texte court d'une situation : « Catégorie B, éch. 3 » (ou « - » si rien n'est renseigné)."""
    parts = []
    if categorie:
        parts.append(categorie)
    if echelon:
        parts.append(f"éch. {echelon}")
    return ", ".join(parts) or "-"


class TypeCarriere(AuditMixin):
    """Table T_TYPE_CARRIERE : avancements automatiques, bonifications, reclassements, reconstitutions."""

    id_type_carriere = models.CharField(db_column="ID_TYPE_CARRIERE", max_length=2, primary_key=True)
    libelle_type_carriere = models.CharField(db_column="LIBELLE_TYPE_CARRIERE", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_TYPE_CARRIERE"
        ordering = ["id_type_carriere"]

    def __str__(self):
        return self.libelle_type_carriere


class Carriere(AuditMixin):
    """Table T_CARRIERE : un événement de la carrière d'un agent (un type, une date d'effet, une décision)."""

    id_carriere = models.AutoField(db_column="ID_CARRIERE", primary_key=True)
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.PROTECT, related_name="carrieres"
    )
    type_carriere = models.ForeignKey(
        TypeCarriere, db_column="ID_TYPE_CARRIERE", on_delete=models.PROTECT, related_name="carrieres"
    )
    date_effet = models.DateField(db_column="DATE_EFFET")
    # Situation avant / après : catégorie (ou grade) et échelon, en texte libre
    categorie_ancienne = models.CharField(db_column="CATEGORIE_ANCIENNE", max_length=50, null=True, blank=True)
    echelon_ancien = models.CharField(db_column="ECHELON_ANCIEN", max_length=20, null=True, blank=True)
    categorie_nouvelle = models.CharField(db_column="CATEGORIE_NOUVELLE", max_length=50, null=True, blank=True)
    echelon_nouveau = models.CharField(db_column="ECHELON_NOUVEAU", max_length=20, null=True, blank=True)
    # Propre aux bonifications : durée en mois
    duree_bonification = models.IntegerField(
        db_column="DUREE_BONIFICATION", null=True, blank=True, validators=[MinValueValidator(1)]
    )
    # Propre aux reconstitutions de carrière : la période reconstituée
    periode_debut = models.DateField(db_column="DATE_DEBUT_PERIODE", null=True, blank=True)
    periode_fin = models.DateField(db_column="DATE_FIN_PERIODE", null=True, blank=True)
    num_decision = models.CharField(db_column="NUM_DECISION", max_length=50, null=True, blank=True)
    date_decision = models.DateField(db_column="DATE_DECISION", null=True, blank=True)
    motif = models.CharField(db_column="MOTIF", max_length=300, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_CARRIERE"
        ordering = ["-date_effet", "-id_carriere"]  # le plus récent d'abord

    @property
    def situation_ancienne(self):
        return _situation(self.categorie_ancienne, self.echelon_ancien)

    @property
    def situation_nouvelle(self):
        return _situation(self.categorie_nouvelle, self.echelon_nouveau)

    def __str__(self):
        return f"{self.type_carriere} - {self.agent_id} ({self.date_effet})""""
models.py - Les « modèles » Django de l'app « acces ».

Un modèle = une classe Python qui représente UNE TABLE de la base de données.
Chaque attribut de la classe = une colonne de la table.

IMPORTANT : les tables existent déjà dans SQL Server (créées avec les scripts
SQL 01 à 07). Django ne doit donc ni les créer ni les modifier : c'est le rôle
de « managed = False » dans la classe Meta de chaque modèle.
"""
from django.core.validators import MinValueValidator
from django.db import models

# Codes de la table T_TYPE_USER (les rôles) :
#   0 = Super administrateur, 1 = Administrateur, 2 = Utilisateur
ROLE_SUPER_ADMIN = "0"
ROLE_ADMIN = "1"
ROLE_UTILISATEUR = "2"
# Codes des rôles qui ont les droits d'administration (module 7).
# Le super administrateur a aussi les droits d'un administrateur.
ROLES_ADMIN = ("0", "1")


class AuditMixin(models.Model):
    """
    Les 4 colonnes d'audit présentes dans TOUTES les tables :
    qui a créé / modifié la ligne, et quand.
    « abstract = True » : cette classe ne correspond à aucune table.
    """

    date_creation = models.DateTimeField(db_column="DATE_CREATION", auto_now_add=True)
    cree_par = models.CharField(db_column="CREE_PAR", max_length=200)
    date_modification = models.DateTimeField(db_column="DATE_MODIFICATION", null=True, blank=True)
    modifie_par = models.CharField(db_column="MODIFIE_PAR", max_length=200, null=True, blank=True)

    class Meta:
        abstract = True


class Direction(AuditMixin):
    """Table T_DIRECTION : les directions de l'entreprise."""

    id_direction = models.CharField(db_column="ID_DIRECTION", max_length=2, primary_key=True)
    libelle_direction = models.CharField(db_column="LIBELLE_DIRECTION", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_DIRECTION"
        ordering = ["id_direction"]

    def __str__(self):
        return self.libelle_direction


class Fonction(AuditMixin):
    """Table T_FONCTION : les fonctions (Directeur Général, Chef de Service...)."""

    id_fonction = models.CharField(db_column="ID_FONCTION", max_length=2, primary_key=True)
    libelle_fonction = models.CharField(db_column="LIBELLE_FONCTION", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_FONCTION"
        ordering = ["id_fonction"]

    def __str__(self):
        return self.libelle_fonction


class TypeUser(AuditMixin):
    """Table T_TYPE_USER : les rôles (1 = Administrateur, 2 = Utilisateur)."""

    id_type_user = models.CharField(db_column="ID_TYPE_USER", max_length=1, primary_key=True)
    libelle_type_user = models.CharField(db_column="LIBELLE_TYPE_USER", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_TYPE_USER"
        ordering = ["id_type_user"]

    def __str__(self):
        return self.libelle_type_user


class Module(AuditMixin):
    """Table T_MODULE : les modules de l'application."""

    id_module = models.CharField(db_column="ID_MODULE", max_length=1, primary_key=True)
    libelle_module = models.CharField(db_column="LIBELLE_MODULE", max_length=100)

    class Meta:
        managed = False
        db_table = "T_MODULE"
        ordering = ["id_module"]

    def __str__(self):
        return self.libelle_module


class User(AuditMixin):
    """
    Table T_USER : un utilisateur, identifié par son matricule
    (4 chiffres, commence par 0, ex. 0080).
    """

    id_user = models.CharField(db_column="ID_USER", max_length=4, primary_key=True)
    direction = models.ForeignKey(
        Direction, db_column="ID_DIRECTION", on_delete=models.PROTECT, related_name="users"
    )
    type_user = models.ForeignKey(
        TypeUser, db_column="ID_TYPE_USER", on_delete=models.PROTECT, related_name="users"
    )
    fonction = models.ForeignKey(
        Fonction, db_column="ID_FONCTION", on_delete=models.PROTECT, related_name="users"
    )
    nom_user = models.CharField(db_column="NOM_USER", max_length=100)
    pren_user = models.CharField(db_column="PREN_USER", max_length=100)
    # Vrai (1) : l'utilisateur peut se connecter ; Faux (0) : compte désactivé (script SQL 12)
    actif = models.BooleanField(db_column="ACTIF", default=True)

    class Meta:
        managed = False
        db_table = "T_USER"
        ordering = ["id_user"]

    @property
    def est_admin(self):
        """Vrai si le rôle de l'utilisateur fait partie de ROLES_ADMIN."""
        return self.type_user_id in ROLES_ADMIN

    @property
    def est_super_admin(self):
        """Vrai pour le super administrateur (celui qui crée les administrateurs et les utilisateurs)."""
        return self.type_user_id == ROLE_SUPER_ADMIN

    @property
    def role(self):
        """Libellé du rôle, tel qu'il est dans T_TYPE_USER."""
        return self.type_user.libelle_type_user

    def __str__(self):
        return f"{self.id_user} - {self.nom_user} {self.pren_user}"


class Acces(AuditMixin):
    """
    Table T_ACCES : l'accès d'un utilisateur à un module.
    autorise = True (1) : accès autorisé ; False (0) : accès refusé.
    Clé primaire composée de (ID_USER, ID_MODULE).
    """

    pk = models.CompositePrimaryKey("user", "module")
    user = models.ForeignKey(
        User, db_column="ID_USER", on_delete=models.CASCADE, related_name="acces"
    )
    module = models.ForeignKey(
        Module, db_column="ID_MODULE", on_delete=models.CASCADE, related_name="acces"
    )
    autorise = models.BooleanField(db_column="AUTORISE", default=False)

    class Meta:
        managed = False
        db_table = "T_ACCES"

    def __str__(self):
        return f"{self.user_id}.{self.module_id} = {int(self.autorise)}"


# ===========================================================================
# MODULE 1 : AGENTS ET FAMILLES
# Ces 4 modèles correspondent aux tables créées par le script SQL 08.
# Comme pour les autres : managed = False (Django ne touche pas à la structure).
# ===========================================================================

# Choix possibles pour la colonne SEXE (la base stocke « M » ou « F »).
# Format : (valeur stockée, texte affiché dans la liste déroulante).
SEXES = [("M", "Masculin"), ("F", "Féminin")]


class SituationFamiliale(AuditMixin):
    """Table T_SITUATION_FAMILIALE : Célibataire, Marié(e), Divorcé(e), Veuf(ve)."""

    id_situation_familiale = models.CharField(
        db_column="ID_SITUATION_FAMILIALE", max_length=1, primary_key=True
    )
    libelle_situation_familiale = models.CharField(
        db_column="LIBELLE_SITUATION_FAMILIALE", max_length=100, unique=True
    )

    class Meta:
        managed = False
        db_table = "T_SITUATION_FAMILIALE"
        ordering = ["id_situation_familiale"]

    def __str__(self):
        return self.libelle_situation_familiale


class LienParente(AuditMixin):
    """Table T_LIEN_PARENTE : Conjoint, Enfant, Père, Mère."""

    id_lien_parente = models.CharField(db_column="ID_LIEN_PARENTE", max_length=2, primary_key=True)
    libelle_lien_parente = models.CharField(
        db_column="LIBELLE_LIEN_PARENTE", max_length=100, unique=True
    )

    class Meta:
        managed = False
        db_table = "T_LIEN_PARENTE"
        ordering = ["id_lien_parente"]

    def __str__(self):
        return self.libelle_lien_parente


class Agent(AuditMixin):
    """Table T_AGENT : la fiche d'un agent, identifié par son matricule."""

    id_agent = models.CharField(db_column="ID_AGENT", max_length=4, primary_key=True)
    nom_agent = models.CharField(db_column="NOM_AGENT", max_length=100)
    pren_agent = models.CharField(db_column="PREN_AGENT", max_length=100)
    # choices=SEXES : le formulaire propose une liste déroulante au lieu d'un champ libre
    sexe = models.CharField(db_column="SEXE", max_length=1, choices=SEXES)
    date_naissance = models.DateField(db_column="DATE_NAISSANCE")
    # null=True / blank=True : colonnes facultatives (NULL en base, vides autorisées au formulaire)
    lieu_naissance = models.CharField(db_column="LIEU_NAISSANCE", max_length=100, null=True, blank=True)
    nationalite = models.CharField(db_column="NATIONALITE", max_length=100, null=True, blank=True)
    # Clés étrangères : on retrouve directement l'objet lié (agent.direction.libelle_direction)
    situation_familiale = models.ForeignKey(
        SituationFamiliale, db_column="ID_SITUATION_FAMILIALE",
        on_delete=models.PROTECT, related_name="agents",
    )
    direction = models.ForeignKey(
        Direction, db_column="ID_DIRECTION", on_delete=models.PROTECT, related_name="agents"
    )
    fonction = models.ForeignKey(
        Fonction, db_column="ID_FONCTION", on_delete=models.PROTECT, related_name="agents"
    )
    date_entree = models.DateField(db_column="DATE_ENTREE")
    telephone = models.CharField(db_column="TELEPHONE", max_length=30, null=True, blank=True)
    # EmailField : même stockage qu'un texte, mais le formulaire vérifie le format (a@b.cd)
    email = models.EmailField(db_column="EMAIL", max_length=200, null=True, blank=True)
    adresse = models.CharField(db_column="ADRESSE", max_length=300, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_AGENT"
        ordering = ["id_agent"]

    def __str__(self):
        return f"{self.id_agent} - {self.nom_agent} {self.pren_agent}"


class MembreFamille(AuditMixin):
    """Table T_MEMBRE_FAMILLE : conjoint, enfants, parents d'un agent."""

    # AutoField : numéro attribué automatiquement par SQL Server (colonne IDENTITY)
    id_membre_famille = models.AutoField(db_column="ID_MEMBRE_FAMILLE", primary_key=True)
    # related_name="membres" : agent.membres.all() donne tous les membres de sa famille
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.CASCADE, related_name="membres"
    )
    lien_parente = models.ForeignKey(
        LienParente, db_column="ID_LIEN_PARENTE", on_delete=models.PROTECT, related_name="membres"
    )
    nom_membre = models.CharField(db_column="NOM_MEMBRE", max_length=100)
    pren_membre = models.CharField(db_column="PREN_MEMBRE", max_length=100)
    sexe = models.CharField(db_column="SEXE", max_length=1, choices=SEXES)
    date_naissance = models.DateField(db_column="DATE_NAISSANCE")
    a_charge = models.BooleanField(db_column="A_CHARGE", default=False)

    class Meta:
        managed = False
        db_table = "T_MEMBRE_FAMILLE"
        ordering = ["date_naissance"]  # du plus âgé au plus jeune

    def __str__(self):
        return f"{self.nom_membre} {self.pren_membre} ({self.lien_parente})"


# ===========================================================================
# COMPTE : mot de passe d'un utilisateur (table T_COMPTE, script SQL 09)
# ===========================================================================

class Compte(AuditMixin):
    """
    Table T_COMPTE : le mot de passe (haché) d'un utilisateur.
    OneToOneField + primary_key : un matricule ne peut avoir qu'UN SEUL compte.
    """

    user = models.OneToOneField(
        User, db_column="ID_USER", primary_key=True, on_delete=models.CASCADE, related_name="compte"
    )
    mot_de_passe = models.CharField(db_column="MOT_DE_PASSE", max_length=255)

    class Meta:
        managed = False
        db_table = "T_COMPTE"

    def __str__(self):
        return f"Compte {self.user_id}"


# ===========================================================================
# MODULE 2 : GESTION DU PERSONNEL  (tables créées par le script SQL 10)
# À COLLER À LA FIN de models.py
# ===========================================================================

class TypeMouvement(AuditMixin):
    """Table T_TYPE_MOUVEMENT : les 12 types (congés, détachements, mutations...)."""

    id_type_mouvement = models.CharField(db_column="ID_TYPE_MOUVEMENT", max_length=2, primary_key=True)
    libelle_type_mouvement = models.CharField(
        db_column="LIBELLE_TYPE_MOUVEMENT", max_length=100, unique=True
    )

    class Meta:
        managed = False
        db_table = "T_TYPE_MOUVEMENT"
        ordering = ["id_type_mouvement"]

    def __str__(self):
        return self.libelle_type_mouvement


class Mouvement(AuditMixin):
    """Table T_MOUVEMENT : un événement de la carrière d'un agent (un type, une période, une décision)."""

    id_mouvement = models.AutoField(db_column="ID_MOUVEMENT", primary_key=True)
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.PROTECT, related_name="mouvements"
    )
    type_mouvement = models.ForeignKey(
        TypeMouvement, db_column="ID_TYPE_MOUVEMENT", on_delete=models.PROTECT, related_name="mouvements"
    )
    date_debut = models.DateField(db_column="DATE_DEBUT")
    date_fin = models.DateField(db_column="DATE_FIN", null=True, blank=True)
    num_decision = models.CharField(db_column="NUM_DECISION", max_length=50, null=True, blank=True)
    date_decision = models.DateField(db_column="DATE_DECISION", null=True, blank=True)
    motif = models.CharField(db_column="MOTIF", max_length=300, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)
    # Colonnes propres à certains types : mutations (directions), nominations (fonction)
    direction_origine = models.ForeignKey(
        Direction, db_column="ID_DIRECTION_ORIGINE", on_delete=models.PROTECT,
        null=True, blank=True, related_name="mutations_origine",
    )
    direction_destination = models.ForeignKey(
        Direction, db_column="ID_DIRECTION_DESTINATION", on_delete=models.PROTECT,
        null=True, blank=True, related_name="mutations_destination",
    )
    fonction_nouvelle = models.ForeignKey(
        Fonction, db_column="ID_FONCTION_NOUVELLE", on_delete=models.PROTECT,
        null=True, blank=True, related_name="nominations",
    )

    class Meta:
        managed = False
        db_table = "T_MOUVEMENT"
        ordering = ["-date_debut", "-id_mouvement"]  # le plus récent d'abord

    def __str__(self):
        return f"{self.type_mouvement} - {self.agent_id} ({self.date_debut})"


# ===========================================================================
# MODULE 3 : ACTION SOCIALE  (tables créées par le script SQL 13)
# ===========================================================================

# Bénéficiaire d'une action sociale : un code d'une lettre stocké dans la base.
BENEFICIAIRES = [("A", "Agent"), ("C", "Conjoint"), ("E", "Enfant"), ("P", "Père"), ("M", "Mère")]

# Quels bénéficiaires pour quel type (d'après le cahier des charges) :
# décès (01) : agent, conjoint, enfant, père, mère ; les trois autres : agent, conjoint, enfant.
TYPES_ACTION_BENEFICIAIRES = {
    "01": ("A", "C", "E", "P", "M"),
    "02": ("A", "C", "E"),
    "03": ("A", "C", "E"),
    "04": ("A", "C", "E"),
}


class TypeActionSociale(AuditMixin):
    """Table T_TYPE_ACTION_SOCIALE : Décès, Hospitalisations, Frais pharmaceutiques, Soins médicaux."""

    id_type_action = models.CharField(db_column="ID_TYPE_ACTION", max_length=2, primary_key=True)
    libelle_type_action = models.CharField(db_column="LIBELLE_TYPE_ACTION", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_TYPE_ACTION_SOCIALE"
        ordering = ["id_type_action"]

    def __str__(self):
        return self.libelle_type_action


class ActionSociale(AuditMixin):
    """Table T_ACTION_SOCIALE : un événement (décès, hospitalisation, frais, soins) d'un agent ou de sa famille."""

    id_action = models.AutoField(db_column="ID_ACTION", primary_key=True)
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.PROTECT, related_name="actions_sociales"
    )
    type_action = models.ForeignKey(
        TypeActionSociale, db_column="ID_TYPE_ACTION", on_delete=models.PROTECT, related_name="actions"
    )
    # A = l'agent lui-même ; C / E / P / M = un membre de sa famille (colonne « membre »)
    beneficiaire = models.CharField(db_column="BENEFICIAIRE", max_length=1, choices=BENEFICIAIRES)
    membre = models.ForeignKey(
        MembreFamille, db_column="ID_MEMBRE_FAMILLE", on_delete=models.PROTECT,
        null=True, blank=True, related_name="actions_sociales",
    )
    date_evenement = models.DateField(db_column="DATE_EVENEMENT")
    date_fin = models.DateField(db_column="DATE_FIN", null=True, blank=True)  # sortie d'hospitalisation
    etablissement = models.CharField(db_column="ETABLISSEMENT", max_length=150, null=True, blank=True)
    motif = models.CharField(db_column="MOTIF", max_length=300, null=True, blank=True)
    montant = models.DecimalField(
        db_column="MONTANT", max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    reference = models.CharField(db_column="REFERENCE", max_length=50, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_ACTION_SOCIALE"
        ordering = ["-date_evenement", "-id_action"]  # le plus récent d'abord

    def __str__(self):
        return f"{self.type_action} - {self.agent_id} ({self.date_evenement})"


# ===========================================================================
# MODULE 4 : GESTION DES FORMATIONS  (tables créées par le script SQL 14)
# ===========================================================================

class Formation(AuditMixin):
    """Table T_FORMATION : une formation professionnelle suivie par un agent."""

    id_formation = models.AutoField(db_column="ID_FORMATION", primary_key=True)
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.PROTECT, related_name="formations"
    )
    intitule = models.CharField(db_column="INTITULE", max_length=200)
    organisme = models.CharField(db_column="ORGANISME", max_length=150, null=True, blank=True)
    lieu = models.CharField(db_column="LIEU", max_length=150, null=True, blank=True)
    date_debut = models.DateField(db_column="DATE_DEBUT")
    date_fin = models.DateField(db_column="DATE_FIN", null=True, blank=True)
    cout = models.DecimalField(
        db_column="COUT", max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    diplome = models.CharField(db_column="DIPLOME", max_length=150, null=True, blank=True)
    reference = models.CharField(db_column="REFERENCE", max_length=50, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_FORMATION"
        ordering = ["-date_debut", "-id_formation"]  # le plus récent d'abord

    def __str__(self):
        return f"{self.intitule} - {self.agent_id} ({self.date_debut})"


class Stage(AuditMixin):
    """
    Table T_STAGE : un stage d'étudiant. Le stagiaire n'est pas un agent : son identité
    est enregistrée dans la ligne du stage. Le tuteur (facultatif) est un agent de l'entreprise.
    """

    id_stage = models.AutoField(db_column="ID_STAGE", primary_key=True)
    nom_stagiaire = models.CharField(db_column="NOM_STAGIAIRE", max_length=100)
    pren_stagiaire = models.CharField(db_column="PREN_STAGIAIRE", max_length=100)
    sexe = models.CharField(db_column="SEXE", max_length=1, choices=SEXES, null=True, blank=True)
    telephone = models.CharField(db_column="TELEPHONE", max_length=30, null=True, blank=True)
    email = models.EmailField(db_column="EMAIL", max_length=200, null=True, blank=True)
    etablissement = models.CharField(db_column="ETABLISSEMENT", max_length=150)
    filiere = models.CharField(db_column="FILIERE", max_length=150, null=True, blank=True)
    niveau = models.CharField(db_column="NIVEAU", max_length=50, null=True, blank=True)
    direction = models.ForeignKey(
        Direction, db_column="ID_DIRECTION", on_delete=models.PROTECT, related_name="stages"
    )
    tuteur = models.ForeignKey(
        Agent, db_column="ID_AGENT_TUTEUR", on_delete=models.PROTECT,
        null=True, blank=True, related_name="stages_encadres",
    )
    date_debut = models.DateField(db_column="DATE_DEBUT")
    date_fin = models.DateField(db_column="DATE_FIN")
    theme = models.CharField(db_column="THEME", max_length=300, null=True, blank=True)
    gratification = models.DecimalField(
        db_column="GRATIFICATION", max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    reference = models.CharField(db_column="REFERENCE", max_length=50, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_STAGE"
        ordering = ["-date_debut", "-id_stage"]

    def __str__(self):
        return f"{self.nom_stagiaire} {self.pren_stagiaire} ({self.etablissement})"


# ===========================================================================
# MODULE 5 : GESTION DES CARRIÈRES  (tables créées par le script SQL 15)
# ===========================================================================

def _situation(categorie, echelon):
    """Texte court d'une situation : « Catégorie B, éch. 3 » (ou « - » si rien n'est renseigné)."""
    parts = []
    if categorie:
        parts.append(categorie)
    if echelon:
        parts.append(f"éch. {echelon}")
    return ", ".join(parts) or "-"


class TypeCarriere(AuditMixin):
    """Table T_TYPE_CARRIERE : avancements automatiques, bonifications, reclassements, reconstitutions."""

    id_type_carriere = models.CharField(db_column="ID_TYPE_CARRIERE", max_length=2, primary_key=True)
    libelle_type_carriere = models.CharField(db_column="LIBELLE_TYPE_CARRIERE", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_TYPE_CARRIERE"
        ordering = ["id_type_carriere"]

    def __str__(self):
        return self.libelle_type_carriere


class Carriere(AuditMixin):
    """Table T_CARRIERE : un événement de la carrière d'un agent (un type, une date d'effet, une décision)."""

    id_carriere = models.AutoField(db_column="ID_CARRIERE", primary_key=True)
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.PROTECT, related_name="carrieres"
    )
    type_carriere = models.ForeignKey(
        TypeCarriere, db_column="ID_TYPE_CARRIERE", on_delete=models.PROTECT, related_name="carrieres"
    )
    date_effet = models.DateField(db_column="DATE_EFFET")
    # Situation avant / après : catégorie (ou grade) et échelon, en texte libre
    categorie_ancienne = models.CharField(db_column="CATEGORIE_ANCIENNE", max_length=50, null=True, blank=True)
    echelon_ancien = models.CharField(db_column="ECHELON_ANCIEN", max_length=20, null=True, blank=True)
    categorie_nouvelle = models.CharField(db_column="CATEGORIE_NOUVELLE", max_length=50, null=True, blank=True)
    echelon_nouveau = models.CharField(db_column="ECHELON_NOUVEAU", max_length=20, null=True, blank=True)
    # Propre aux bonifications : durée en mois
    duree_bonification = models.IntegerField(
        db_column="DUREE_BONIFICATION", null=True, blank=True, validators=[MinValueValidator(1)]
    )
    # Propre aux reconstitutions de carrière : la période reconstituée
    periode_debut = models.DateField(db_column="DATE_DEBUT_PERIODE", null=True, blank=True)
    periode_fin = models.DateField(db_column="DATE_FIN_PERIODE", null=True, blank=True)
    num_decision = models.CharField(db_column="NUM_DECISION", max_length=50, null=True, blank=True)
    date_decision = models.DateField(db_column="DATE_DECISION", null=True, blank=True)
    motif = models.CharField(db_column="MOTIF", max_length=300, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_CARRIERE"
        ordering = ["-date_effet", "-id_carriere"]  # le plus récent d'abord

    @property
    def situation_ancienne(self):
        return _situation(self.categorie_ancienne, self.echelon_ancien)

    @property
    def situation_nouvelle(self):
        return _situation(self.categorie_nouvelle, self.echelon_nouveau)

    def __str__(self):
        return f"{self.type_carriere} - {self.agent_id} ({self.date_effet})""""
models.py - Les « modèles » Django de l'app « acces ».

Un modèle = une classe Python qui représente UNE TABLE de la base de données.
Chaque attribut de la classe = une colonne de la table.

IMPORTANT : les tables existent déjà dans SQL Server (créées avec les scripts
SQL 01 à 07). Django ne doit donc ni les créer ni les modifier : c'est le rôle
de « managed = False » dans la classe Meta de chaque modèle.
"""
from django.core.validators import MinValueValidator
from django.db import models

# Codes de la table T_TYPE_USER (les rôles) :
#   0 = Super administrateur, 1 = Administrateur, 2 = Utilisateur
ROLE_SUPER_ADMIN = "0"
ROLE_ADMIN = "1"
ROLE_UTILISATEUR = "2"
# Codes des rôles qui ont les droits d'administration (module 7).
# Le super administrateur a aussi les droits d'un administrateur.
ROLES_ADMIN = ("0", "1")


class AuditMixin(models.Model):
    """
    Les 4 colonnes d'audit présentes dans TOUTES les tables :
    qui a créé / modifié la ligne, et quand.
    « abstract = True » : cette classe ne correspond à aucune table.
    """

    date_creation = models.DateTimeField(db_column="DATE_CREATION", auto_now_add=True)
    cree_par = models.CharField(db_column="CREE_PAR", max_length=200)
    date_modification = models.DateTimeField(db_column="DATE_MODIFICATION", null=True, blank=True)
    modifie_par = models.CharField(db_column="MODIFIE_PAR", max_length=200, null=True, blank=True)

    class Meta:
        abstract = True


class Direction(AuditMixin):
    """Table T_DIRECTION : les directions de l'entreprise."""

    id_direction = models.CharField(db_column="ID_DIRECTION", max_length=2, primary_key=True)
    libelle_direction = models.CharField(db_column="LIBELLE_DIRECTION", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_DIRECTION"
        ordering = ["id_direction"]

    def __str__(self):
        return self.libelle_direction


class Fonction(AuditMixin):
    """Table T_FONCTION : les fonctions (Directeur Général, Chef de Service...)."""

    id_fonction = models.CharField(db_column="ID_FONCTION", max_length=2, primary_key=True)
    libelle_fonction = models.CharField(db_column="LIBELLE_FONCTION", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_FONCTION"
        ordering = ["id_fonction"]

    def __str__(self):
        return self.libelle_fonction


class TypeUser(AuditMixin):
    """Table T_TYPE_USER : les rôles (1 = Administrateur, 2 = Utilisateur)."""

    id_type_user = models.CharField(db_column="ID_TYPE_USER", max_length=1, primary_key=True)
    libelle_type_user = models.CharField(db_column="LIBELLE_TYPE_USER", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_TYPE_USER"
        ordering = ["id_type_user"]

    def __str__(self):
        return self.libelle_type_user


class Module(AuditMixin):
    """Table T_MODULE : les modules de l'application."""

    id_module = models.CharField(db_column="ID_MODULE", max_length=1, primary_key=True)
    libelle_module = models.CharField(db_column="LIBELLE_MODULE", max_length=100)

    class Meta:
        managed = False
        db_table = "T_MODULE"
        ordering = ["id_module"]

    def __str__(self):
        return self.libelle_module


class User(AuditMixin):
    """
    Table T_USER : un utilisateur, identifié par son matricule
    (4 chiffres, commence par 0, ex. 0080).
    """

    id_user = models.CharField(db_column="ID_USER", max_length=4, primary_key=True)
    direction = models.ForeignKey(
        Direction, db_column="ID_DIRECTION", on_delete=models.PROTECT, related_name="users"
    )
    type_user = models.ForeignKey(
        TypeUser, db_column="ID_TYPE_USER", on_delete=models.PROTECT, related_name="users"
    )
    fonction = models.ForeignKey(
        Fonction, db_column="ID_FONCTION", on_delete=models.PROTECT, related_name="users"
    )
    nom_user = models.CharField(db_column="NOM_USER", max_length=100)
    pren_user = models.CharField(db_column="PREN_USER", max_length=100)
    # Vrai (1) : l'utilisateur peut se connecter ; Faux (0) : compte désactivé (script SQL 12)
    actif = models.BooleanField(db_column="ACTIF", default=True)

    class Meta:
        managed = False
        db_table = "T_USER"
        ordering = ["id_user"]

    @property
    def est_admin(self):
        """Vrai si le rôle de l'utilisateur fait partie de ROLES_ADMIN."""
        return self.type_user_id in ROLES_ADMIN

    @property
    def est_super_admin(self):
        """Vrai pour le super administrateur (celui qui crée les administrateurs et les utilisateurs)."""
        return self.type_user_id == ROLE_SUPER_ADMIN

    @property
    def role(self):
        """Libellé du rôle, tel qu'il est dans T_TYPE_USER."""
        return self.type_user.libelle_type_user

    def __str__(self):
        return f"{self.id_user} - {self.nom_user} {self.pren_user}"


class Acces(AuditMixin):
    """
    Table T_ACCES : l'accès d'un utilisateur à un module.
    autorise = True (1) : accès autorisé ; False (0) : accès refusé.
    Clé primaire composée de (ID_USER, ID_MODULE).
    """

    pk = models.CompositePrimaryKey("user", "module")
    user = models.ForeignKey(
        User, db_column="ID_USER", on_delete=models.CASCADE, related_name="acces"
    )
    module = models.ForeignKey(
        Module, db_column="ID_MODULE", on_delete=models.CASCADE, related_name="acces"
    )
    autorise = models.BooleanField(db_column="AUTORISE", default=False)

    class Meta:
        managed = False
        db_table = "T_ACCES"

    def __str__(self):
        return f"{self.user_id}.{self.module_id} = {int(self.autorise)}"


# ===========================================================================
# MODULE 1 : AGENTS ET FAMILLES
# Ces 4 modèles correspondent aux tables créées par le script SQL 08.
# Comme pour les autres : managed = False (Django ne touche pas à la structure).
# ===========================================================================

# Choix possibles pour la colonne SEXE (la base stocke « M » ou « F »).
# Format : (valeur stockée, texte affiché dans la liste déroulante).
SEXES = [("M", "Masculin"), ("F", "Féminin")]


class SituationFamiliale(AuditMixin):
    """Table T_SITUATION_FAMILIALE : Célibataire, Marié(e), Divorcé(e), Veuf(ve)."""

    id_situation_familiale = models.CharField(
        db_column="ID_SITUATION_FAMILIALE", max_length=1, primary_key=True
    )
    libelle_situation_familiale = models.CharField(
        db_column="LIBELLE_SITUATION_FAMILIALE", max_length=100, unique=True
    )

    class Meta:
        managed = False
        db_table = "T_SITUATION_FAMILIALE"
        ordering = ["id_situation_familiale"]

    def __str__(self):
        return self.libelle_situation_familiale


class LienParente(AuditMixin):
    """Table T_LIEN_PARENTE : Conjoint, Enfant, Père, Mère."""

    id_lien_parente = models.CharField(db_column="ID_LIEN_PARENTE", max_length=2, primary_key=True)
    libelle_lien_parente = models.CharField(
        db_column="LIBELLE_LIEN_PARENTE", max_length=100, unique=True
    )

    class Meta:
        managed = False
        db_table = "T_LIEN_PARENTE"
        ordering = ["id_lien_parente"]

    def __str__(self):
        return self.libelle_lien_parente


class Agent(AuditMixin):
    """Table T_AGENT : la fiche d'un agent, identifié par son matricule."""

    id_agent = models.CharField(db_column="ID_AGENT", max_length=4, primary_key=True)
    nom_agent = models.CharField(db_column="NOM_AGENT", max_length=100)
    pren_agent = models.CharField(db_column="PREN_AGENT", max_length=100)
    # choices=SEXES : le formulaire propose une liste déroulante au lieu d'un champ libre
    sexe = models.CharField(db_column="SEXE", max_length=1, choices=SEXES)
    date_naissance = models.DateField(db_column="DATE_NAISSANCE")
    # null=True / blank=True : colonnes facultatives (NULL en base, vides autorisées au formulaire)
    lieu_naissance = models.CharField(db_column="LIEU_NAISSANCE", max_length=100, null=True, blank=True)
    nationalite = models.CharField(db_column="NATIONALITE", max_length=100, null=True, blank=True)
    # Clés étrangères : on retrouve directement l'objet lié (agent.direction.libelle_direction)
    situation_familiale = models.ForeignKey(
        SituationFamiliale, db_column="ID_SITUATION_FAMILIALE",
        on_delete=models.PROTECT, related_name="agents",
    )
    direction = models.ForeignKey(
        Direction, db_column="ID_DIRECTION", on_delete=models.PROTECT, related_name="agents"
    )
    fonction = models.ForeignKey(
        Fonction, db_column="ID_FONCTION", on_delete=models.PROTECT, related_name="agents"
    )
    date_entree = models.DateField(db_column="DATE_ENTREE")
    telephone = models.CharField(db_column="TELEPHONE", max_length=30, null=True, blank=True)
    # EmailField : même stockage qu'un texte, mais le formulaire vérifie le format (a@b.cd)
    email = models.EmailField(db_column="EMAIL", max_length=200, null=True, blank=True)
    adresse = models.CharField(db_column="ADRESSE", max_length=300, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_AGENT"
        ordering = ["id_agent"]

    def __str__(self):
        return f"{self.id_agent} - {self.nom_agent} {self.pren_agent}"


class MembreFamille(AuditMixin):
    """Table T_MEMBRE_FAMILLE : conjoint, enfants, parents d'un agent."""

    # AutoField : numéro attribué automatiquement par SQL Server (colonne IDENTITY)
    id_membre_famille = models.AutoField(db_column="ID_MEMBRE_FAMILLE", primary_key=True)
    # related_name="membres" : agent.membres.all() donne tous les membres de sa famille
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.CASCADE, related_name="membres"
    )
    lien_parente = models.ForeignKey(
        LienParente, db_column="ID_LIEN_PARENTE", on_delete=models.PROTECT, related_name="membres"
    )
    nom_membre = models.CharField(db_column="NOM_MEMBRE", max_length=100)
    pren_membre = models.CharField(db_column="PREN_MEMBRE", max_length=100)
    sexe = models.CharField(db_column="SEXE", max_length=1, choices=SEXES)
    date_naissance = models.DateField(db_column="DATE_NAISSANCE")
    a_charge = models.BooleanField(db_column="A_CHARGE", default=False)

    class Meta:
        managed = False
        db_table = "T_MEMBRE_FAMILLE"
        ordering = ["date_naissance"]  # du plus âgé au plus jeune

    def __str__(self):
        return f"{self.nom_membre} {self.pren_membre} ({self.lien_parente})"


# ===========================================================================
# COMPTE : mot de passe d'un utilisateur (table T_COMPTE, script SQL 09)
# ===========================================================================

class Compte(AuditMixin):
    """
    Table T_COMPTE : le mot de passe (haché) d'un utilisateur.
    OneToOneField + primary_key : un matricule ne peut avoir qu'UN SEUL compte.
    """

    user = models.OneToOneField(
        User, db_column="ID_USER", primary_key=True, on_delete=models.CASCADE, related_name="compte"
    )
    mot_de_passe = models.CharField(db_column="MOT_DE_PASSE", max_length=255)

    class Meta:
        managed = False
        db_table = "T_COMPTE"

    def __str__(self):
        return f"Compte {self.user_id}"


# ===========================================================================
# MODULE 2 : GESTION DU PERSONNEL  (tables créées par le script SQL 10)
# À COLLER À LA FIN de models.py
# ===========================================================================

class TypeMouvement(AuditMixin):
    """Table T_TYPE_MOUVEMENT : les 12 types (congés, détachements, mutations...)."""

    id_type_mouvement = models.CharField(db_column="ID_TYPE_MOUVEMENT", max_length=2, primary_key=True)
    libelle_type_mouvement = models.CharField(
        db_column="LIBELLE_TYPE_MOUVEMENT", max_length=100, unique=True
    )

    class Meta:
        managed = False
        db_table = "T_TYPE_MOUVEMENT"
        ordering = ["id_type_mouvement"]

    def __str__(self):
        return self.libelle_type_mouvement


class Mouvement(AuditMixin):
    """Table T_MOUVEMENT : un événement de la carrière d'un agent (un type, une période, une décision)."""

    id_mouvement = models.AutoField(db_column="ID_MOUVEMENT", primary_key=True)
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.PROTECT, related_name="mouvements"
    )
    type_mouvement = models.ForeignKey(
        TypeMouvement, db_column="ID_TYPE_MOUVEMENT", on_delete=models.PROTECT, related_name="mouvements"
    )
    date_debut = models.DateField(db_column="DATE_DEBUT")
    date_fin = models.DateField(db_column="DATE_FIN", null=True, blank=True)
    num_decision = models.CharField(db_column="NUM_DECISION", max_length=50, null=True, blank=True)
    date_decision = models.DateField(db_column="DATE_DECISION", null=True, blank=True)
    motif = models.CharField(db_column="MOTIF", max_length=300, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)
    # Colonnes propres à certains types : mutations (directions), nominations (fonction)
    direction_origine = models.ForeignKey(
        Direction, db_column="ID_DIRECTION_ORIGINE", on_delete=models.PROTECT,
        null=True, blank=True, related_name="mutations_origine",
    )
    direction_destination = models.ForeignKey(
        Direction, db_column="ID_DIRECTION_DESTINATION", on_delete=models.PROTECT,
        null=True, blank=True, related_name="mutations_destination",
    )
    fonction_nouvelle = models.ForeignKey(
        Fonction, db_column="ID_FONCTION_NOUVELLE", on_delete=models.PROTECT,
        null=True, blank=True, related_name="nominations",
    )

    class Meta:
        managed = False
        db_table = "T_MOUVEMENT"
        ordering = ["-date_debut", "-id_mouvement"]  # le plus récent d'abord

    def __str__(self):
        return f"{self.type_mouvement} - {self.agent_id} ({self.date_debut})"


# ===========================================================================
# MODULE 3 : ACTION SOCIALE  (tables créées par le script SQL 13)
# ===========================================================================

# Bénéficiaire d'une action sociale : un code d'une lettre stocké dans la base.
BENEFICIAIRES = [("A", "Agent"), ("C", "Conjoint"), ("E", "Enfant"), ("P", "Père"), ("M", "Mère")]

# Quels bénéficiaires pour quel type (d'après le cahier des charges) :
# décès (01) : agent, conjoint, enfant, père, mère ; les trois autres : agent, conjoint, enfant.
TYPES_ACTION_BENEFICIAIRES = {
    "01": ("A", "C", "E", "P", "M"),
    "02": ("A", "C", "E"),
    "03": ("A", "C", "E"),
    "04": ("A", "C", "E"),
}


class TypeActionSociale(AuditMixin):
    """Table T_TYPE_ACTION_SOCIALE : Décès, Hospitalisations, Frais pharmaceutiques, Soins médicaux."""

    id_type_action = models.CharField(db_column="ID_TYPE_ACTION", max_length=2, primary_key=True)
    libelle_type_action = models.CharField(db_column="LIBELLE_TYPE_ACTION", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_TYPE_ACTION_SOCIALE"
        ordering = ["id_type_action"]

    def __str__(self):
        return self.libelle_type_action


class ActionSociale(AuditMixin):
    """Table T_ACTION_SOCIALE : un événement (décès, hospitalisation, frais, soins) d'un agent ou de sa famille."""

    id_action = models.AutoField(db_column="ID_ACTION", primary_key=True)
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.PROTECT, related_name="actions_sociales"
    )
    type_action = models.ForeignKey(
        TypeActionSociale, db_column="ID_TYPE_ACTION", on_delete=models.PROTECT, related_name="actions"
    )
    # A = l'agent lui-même ; C / E / P / M = un membre de sa famille (colonne « membre »)
    beneficiaire = models.CharField(db_column="BENEFICIAIRE", max_length=1, choices=BENEFICIAIRES)
    membre = models.ForeignKey(
        MembreFamille, db_column="ID_MEMBRE_FAMILLE", on_delete=models.PROTECT,
        null=True, blank=True, related_name="actions_sociales",
    )
    date_evenement = models.DateField(db_column="DATE_EVENEMENT")
    date_fin = models.DateField(db_column="DATE_FIN", null=True, blank=True)  # sortie d'hospitalisation
    etablissement = models.CharField(db_column="ETABLISSEMENT", max_length=150, null=True, blank=True)
    motif = models.CharField(db_column="MOTIF", max_length=300, null=True, blank=True)
    montant = models.DecimalField(
        db_column="MONTANT", max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    reference = models.CharField(db_column="REFERENCE", max_length=50, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_ACTION_SOCIALE"
        ordering = ["-date_evenement", "-id_action"]  # le plus récent d'abord

    def __str__(self):
        return f"{self.type_action} - {self.agent_id} ({self.date_evenement})"


# ===========================================================================
# MODULE 4 : GESTION DES FORMATIONS  (tables créées par le script SQL 14)
# ===========================================================================

class Formation(AuditMixin):
    """Table T_FORMATION : une formation professionnelle suivie par un agent."""

    id_formation = models.AutoField(db_column="ID_FORMATION", primary_key=True)
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.PROTECT, related_name="formations"
    )
    intitule = models.CharField(db_column="INTITULE", max_length=200)
    organisme = models.CharField(db_column="ORGANISME", max_length=150, null=True, blank=True)
    lieu = models.CharField(db_column="LIEU", max_length=150, null=True, blank=True)
    date_debut = models.DateField(db_column="DATE_DEBUT")
    date_fin = models.DateField(db_column="DATE_FIN", null=True, blank=True)
    cout = models.DecimalField(
        db_column="COUT", max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    diplome = models.CharField(db_column="DIPLOME", max_length=150, null=True, blank=True)
    reference = models.CharField(db_column="REFERENCE", max_length=50, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_FORMATION"
        ordering = ["-date_debut", "-id_formation"]  # le plus récent d'abord

    def __str__(self):
        return f"{self.intitule} - {self.agent_id} ({self.date_debut})"


class Stage(AuditMixin):
    """
    Table T_STAGE : un stage d'étudiant. Le stagiaire n'est pas un agent : son identité
    est enregistrée dans la ligne du stage. Le tuteur (facultatif) est un agent de l'entreprise.
    """

    id_stage = models.AutoField(db_column="ID_STAGE", primary_key=True)
    nom_stagiaire = models.CharField(db_column="NOM_STAGIAIRE", max_length=100)
    pren_stagiaire = models.CharField(db_column="PREN_STAGIAIRE", max_length=100)
    sexe = models.CharField(db_column="SEXE", max_length=1, choices=SEXES, null=True, blank=True)
    telephone = models.CharField(db_column="TELEPHONE", max_length=30, null=True, blank=True)
    email = models.EmailField(db_column="EMAIL", max_length=200, null=True, blank=True)
    etablissement = models.CharField(db_column="ETABLISSEMENT", max_length=150)
    filiere = models.CharField(db_column="FILIERE", max_length=150, null=True, blank=True)
    niveau = models.CharField(db_column="NIVEAU", max_length=50, null=True, blank=True)
    direction = models.ForeignKey(
        Direction, db_column="ID_DIRECTION", on_delete=models.PROTECT, related_name="stages"
    )
    tuteur = models.ForeignKey(
        Agent, db_column="ID_AGENT_TUTEUR", on_delete=models.PROTECT,
        null=True, blank=True, related_name="stages_encadres",
    )
    date_debut = models.DateField(db_column="DATE_DEBUT")
    date_fin = models.DateField(db_column="DATE_FIN")
    theme = models.CharField(db_column="THEME", max_length=300, null=True, blank=True)
    gratification = models.DecimalField(
        db_column="GRATIFICATION", max_digits=14, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0)],
    )
    reference = models.CharField(db_column="REFERENCE", max_length=50, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_STAGE"
        ordering = ["-date_debut", "-id_stage"]

    def __str__(self):
        return f"{self.nom_stagiaire} {self.pren_stagiaire} ({self.etablissement})"


# ===========================================================================
# MODULE 5 : GESTION DES CARRIÈRES  (tables créées par le script SQL 15)
# ===========================================================================

def _situation(categorie, echelon):
    """Texte court d'une situation : « Catégorie B, éch. 3 » (ou « - » si rien n'est renseigné)."""
    parts = []
    if categorie:
        parts.append(categorie)
    if echelon:
        parts.append(f"éch. {echelon}")
    return ", ".join(parts) or "-"


class TypeCarriere(AuditMixin):
    """Table T_TYPE_CARRIERE : avancements automatiques, bonifications, reclassements, reconstitutions."""

    id_type_carriere = models.CharField(db_column="ID_TYPE_CARRIERE", max_length=2, primary_key=True)
    libelle_type_carriere = models.CharField(db_column="LIBELLE_TYPE_CARRIERE", max_length=100, unique=True)

    class Meta:
        managed = False
        db_table = "T_TYPE_CARRIERE"
        ordering = ["id_type_carriere"]

    def __str__(self):
        return self.libelle_type_carriere


class Carriere(AuditMixin):
    """Table T_CARRIERE : un événement de la carrière d'un agent (un type, une date d'effet, une décision)."""

    id_carriere = models.AutoField(db_column="ID_CARRIERE", primary_key=True)
    agent = models.ForeignKey(
        Agent, db_column="ID_AGENT", on_delete=models.PROTECT, related_name="carrieres"
    )
    type_carriere = models.ForeignKey(
        TypeCarriere, db_column="ID_TYPE_CARRIERE", on_delete=models.PROTECT, related_name="carrieres"
    )
    date_effet = models.DateField(db_column="DATE_EFFET")
    # Situation avant / après : catégorie (ou grade) et échelon, en texte libre
    categorie_ancienne = models.CharField(db_column="CATEGORIE_ANCIENNE", max_length=50, null=True, blank=True)
    echelon_ancien = models.CharField(db_column="ECHELON_ANCIEN", max_length=20, null=True, blank=True)
    categorie_nouvelle = models.CharField(db_column="CATEGORIE_NOUVELLE", max_length=50, null=True, blank=True)
    echelon_nouveau = models.CharField(db_column="ECHELON_NOUVEAU", max_length=20, null=True, blank=True)
    # Propre aux bonifications : durée en mois
    duree_bonification = models.IntegerField(
        db_column="DUREE_BONIFICATION", null=True, blank=True, validators=[MinValueValidator(1)]
    )
    # Propre aux reconstitutions de carrière : la période reconstituée
    periode_debut = models.DateField(db_column="DATE_DEBUT_PERIODE", null=True, blank=True)
    periode_fin = models.DateField(db_column="DATE_FIN_PERIODE", null=True, blank=True)
    num_decision = models.CharField(db_column="NUM_DECISION", max_length=50, null=True, blank=True)
    date_decision = models.DateField(db_column="DATE_DECISION", null=True, blank=True)
    motif = models.CharField(db_column="MOTIF", max_length=300, null=True, blank=True)
    observations = models.CharField(db_column="OBSERVATIONS", max_length=1000, null=True, blank=True)

    class Meta:
        managed = False
        db_table = "T_CARRIERE"
        ordering = ["-date_effet", "-id_carriere"]  # le plus récent d'abord

    @property
    def situation_ancienne(self):
        return _situation(self.categorie_ancienne, self.echelon_ancien)

    @property
    def situation_nouvelle(self):
        return _situation(self.categorie_nouvelle, self.echelon_nouveau)

    def __str__(self):
        return f"{self.type_carriere} - {self.agent_id} ({self.date_effet})"