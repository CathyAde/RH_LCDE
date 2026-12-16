"""
modeles_documents.py - Les textes types des documents du MODULE 6.

À l'ouverture d'un nouveau document, le texte est pré-rempli avec les informations du dossier de l'agent
(nom, matricule, fonction, dates...). La personne peut ensuite le modifier librement avant d'enregistrer.
Ce fichier ne touche pas à la base : il fabrique seulement du texte. Pour changer une formule,
modifie simplement les phrases ci-dessous.
"""

TYPE_ATTESTATION = "01"
TYPE_DECISION = "02"
TYPE_NOTE = "03"
TYPE_NAISSANCE = "04"
TYPE_DECES = "05"

LIEU_DEFAUT = "Brazzaville"  # modifiable dans le formulaire

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]

POINTS = "........"  # à compléter à la main quand l'information n'est pas dans le dossier


def date_fr(d):
    """15 décembre 2026 (ou des points si la date est inconnue)."""
    return f"{d.day} {MOIS[d.month - 1]} {d.year}" if d else POINTS


def _civilite(sexe):
    return "Madame" if sexe == "F" else "Monsieur"


def _ne(sexe):
    return "née" if sexe == "F" else "né"


def _e(sexe):
    """« e » de l'accord au féminin : employé / employée, décédé / décédée."""
    return "e" if sexe == "F" else ""


def suggestion_numero(nb_existants, annee):
    """Numéro proposé : 001/LCDE/2026 (modifiable)."""
    return f"{nb_existants + 1:03d}/LCDE/{annee}"


def objet_defaut(type_id):
    return {
        TYPE_ATTESTATION: "Attestation de travail",
        TYPE_DECISION: "",
        TYPE_NOTE: "",
        TYPE_NAISSANCE: "Acte de naissance",
        TYPE_DECES: "Acte de décès",
    }.get(type_id, "")


def contenu_defaut(type_id, agent=None, membre=None, date_deces=None, lieu_deces=None):
    """Le texte pré-rempli d'un document, selon son type."""
    if type_id == TYPE_ATTESTATION and agent:
        return (
            f"La Direction de La Congolaise Des Eaux (LCDE) atteste que {_civilite(agent.sexe)} "
            f"{agent.nom_agent} {agent.pren_agent}, matricule {agent.id_agent}, {_ne(agent.sexe)} "
            f"le {date_fr(agent.date_naissance)} à {agent.lieu_naissance or POINTS}, "
            f"de nationalité {agent.nationalite or POINTS}, "
            f"est employé{_e(agent.sexe)} à LCDE depuis le {date_fr(agent.date_entree)}, en qualité de {agent.fonction}, "
            f"à la {agent.direction}.\n\n"
            "En foi de quoi, la présente attestation lui est délivrée pour servir et valoir ce que de droit."
        )

    if type_id == TYPE_DECISION:
        concerne = (
            f"{_civilite(agent.sexe)} {agent.nom_agent} {agent.pren_agent}, matricule {agent.id_agent}, "
            f"{agent.fonction}, {agent.direction}, est {POINTS}."
            if agent else f"{POINTS}."
        )
        return (
            "Vu les textes en vigueur ;\n"
            f"Vu {POINTS} ;\n"
            f"Considérant {POINTS} ;\n\n"
            "DÉCIDE :\n\n"
            f"Article 1er : {concerne}\n\n"
            "Article 2 : La présente décision prend effet à compter de sa date de signature.\n\n"
            "Article 3 : Le Directeur des Ressources Humaines est chargé de l'exécution de la présente décision, "
            "qui sera enregistrée et communiquée partout où besoin sera."
        )

    if type_id == TYPE_NOTE:
        return (
            f"À : {POINTS}\n\n"
            f"{POINTS}\n\n"
            "La présente note prend effet à compter de ce jour."
        )

    if type_id in (TYPE_NAISSANCE, TYPE_DECES):
        # La personne concernée : un membre de la famille, ou l'agent lui-même
        if membre is not None:
            nom, prenoms, sexe, naissance, lieu_naiss = membre.nom_membre, membre.pren_membre, membre.sexe, membre.date_naissance, None
            lien = f"{membre.lien_parente} de {agent.nom_agent} {agent.pren_agent} (matricule {agent.id_agent})"
        else:
            nom, prenoms, sexe, naissance, lieu_naiss = agent.nom_agent, agent.pren_agent, agent.sexe, agent.date_naissance, agent.lieu_naissance
            lien = f"Agent de LCDE (matricule {agent.id_agent})"
        lignes = [
            f"Nom : {nom}",
            f"Prénoms : {prenoms}",
            f"Sexe : {'Féminin' if sexe == 'F' else 'Masculin'}",
            f"{_ne(sexe).capitalize()} le : {date_fr(naissance)} à {lieu_naiss or POINTS}",
        ]
        if type_id == TYPE_DECES:
            lignes.append(f"Décédé{_e(sexe)} le : {date_fr(date_deces)} à {lieu_deces or POINTS}")
        lignes.append(f"Lien avec LCDE : {lien}")
        return (
            "\n".join(lignes) + "\n\n"
            "Cette fiche est établie à partir des informations du dossier du personnel de LCDE. "
            "Elle ne remplace pas l'acte délivré par l'officier d'état civil."
        )
    return ""