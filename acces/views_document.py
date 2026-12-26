"""
views_document.py - Les vues du MODULE 6 « Gestion des documents administratifs ».

Les 5 types (attestations, décisions, notes de service, actes de naissance, actes de décès) utilisent
les mêmes vues : le type est dans l'adresse (/documents/02/ = décisions). Un document est pré-rempli
à partir du dossier de l'agent, modifiable, enregistré dans un registre, puis imprimable (ou en PDF
avec la fonction « Imprimer » du navigateur).
"""
from datetime import date
from functools import wraps

from django.contrib import messages
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from . import modeles_documents as modeles
from .forms_actionsociale import ChoixAgentForm
from .forms_document import TYPES_AGENT_REQUIS, ChoixPersonneForm, DocumentForm, ImportForm
from .models import Acces, ActionSociale, Agent, Document, DocumentImporte, MembreFamille, TypeDocument
from .views import connecte_requis
# On réutilise l'enregistrement avec colonnes d'audit déjà écrit pour le module 1
from .views_agents import _enregistrer

ID_MODULE = "6"  # code du module « Gestion des documents administratifs » dans T_MODULE / T_ACCES


def module6_requis(vue):
    """
    DÉCORATEUR : réserve la vue aux personnes connectées ET autorisées sur le module 6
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


def _numero_suggere(type_document, annee):
    """Premier numéro libre de l'année : 001/LCDE/2026, 002/LCDE/2026..."""
    n = Document.objects.filter(type_document=type_document, date_document__year=annee).count()
    numero = modeles.suggestion_numero(n, annee)
    while Document.objects.filter(type_document=type_document, numero__iexact=numero).exists():
        n += 1
        numero = modeles.suggestion_numero(n, annee)
    return numero


# ---------------------------------------------------------------------------
# ÉCRAN D'ENTRÉE ET LISTE
# ---------------------------------------------------------------------------

@module6_requis
def documents_accueil(request, utilisateur):
    """Les 5 types de documents, avec le nombre de documents de chacun."""
    types = TypeDocument.objects.annotate(nb=Count("documents"))
    cartes = [{"id": t.id_type_document, "libelle": t.libelle_type_document, "nb": t.nb} for t in types]
    return render(request, "acces/documents_accueil.html", {"utilisateur": utilisateur, "cartes": cartes})


@module6_requis
def documents_liste(request, utilisateur, id_type):
    """Registre des documents d'un type ; la recherche filtre sur le numéro, l'objet ou l'agent."""
    type_document = get_object_or_404(TypeDocument, pk=id_type)
    q = request.GET.get("q", "").strip()
    documents = Document.objects.filter(type_document=type_document).select_related("agent", "membre")
    if q:
        documents = documents.filter(
            Q(numero__icontains=q) | Q(objet__icontains=q) | Q(agent__id_agent__icontains=q)
            | Q(agent__nom_agent__icontains=q) | Q(agent__pren_agent__icontains=q)
        )
    imports = DocumentImporte.objects.filter(type_document=type_document).select_related("agent")
    if q:
        imports = imports.filter(
            Q(titre__icontains=q) | Q(nom_fichier__icontains=q) | Q(agent__id_agent__icontains=q)
            | Q(agent__nom_agent__icontains=q) | Q(agent__pren_agent__icontains=q)
        )
    return render(
        request,
        "acces/documents_liste.html",
        {"utilisateur": utilisateur, "type_document": type_document, "documents": documents, "imports": imports, "q": q},
    )


# ---------------------------------------------------------------------------
# CRÉER / MODIFIER / VOIR / SUPPRIMER
# ---------------------------------------------------------------------------

@module6_requis
def document_creer(request, utilisateur, id_type):
    """
    Création d'un document. Attestations, actes de naissance et de décès : on choisit d'abord l'agent
    (et, pour les actes, la personne concernée), puis le texte pré-rempli s'affiche, modifiable.
    Décisions et notes de service : le formulaire s'ouvre directement (agent facultatif).
    """
    type_document = get_object_or_404(TypeDocument, pk=id_type)
    page_liste = reverse_liste(id_type)

    agent, membre = None, None
    if id_type in TYPES_AGENT_REQUIS:
        # Étape 1 : choisir l'agent (son matricule est ensuite gardé dans l'adresse : ?agent=0080)
        agent = Agent.objects.select_related("direction", "fonction").filter(
            pk=request.GET.get("agent", "").strip()
        ).first()
        if agent is None:
            choix = ChoixAgentForm(request.POST or None)
            if request.method == "POST" and choix.is_valid():
                return redirect(f"{request.path}?agent={choix.cleaned_data['agent'].pk}")
            return _page_etape(request, f"Nouveau - {type_document.libelle_type_document} : choisir l'agent", choix, page_liste)

        # Étape 2 (actes) : l'agent lui-même ou un membre de sa famille
        if id_type in ("04", "05"):
            membres = list(agent.membres.select_related("lien_parente"))
            personnes = [("A", f"{agent.nom_agent} {agent.pren_agent} (l'agent)")] + [
                (str(m.pk), f"{m.nom_membre} {m.pren_membre} ({m.lien_parente})") for m in membres
            ]
            concerne = request.GET.get("concerne", "")
            if concerne not in dict(personnes):
                choix = ChoixPersonneForm(request.POST or None, personnes=personnes)
                if request.method == "POST" and choix.is_valid():
                    return redirect(f"{request.path}?agent={agent.pk}&concerne={choix.cleaned_data['concerne']}")
                return _page_etape(request, f"Nouveau - {type_document.libelle_type_document} : personne concernée", choix, page_liste)
            membre = next((m for m in membres if str(m.pk) == concerne), None)  # None = l'agent lui-même
    else:
        agent = Agent.objects.select_related("direction", "fonction").filter(
            pk=request.GET.get("agent", "").strip()
        ).first()

    # Pour un acte de décès : la date et le lieu viennent du module 3 (action sociale) s'ils y sont déjà
    date_deces, lieu_deces = None, None
    if id_type == modeles.TYPE_DECES and agent is not None:
        deces = ActionSociale.objects.filter(
            type_action_id="01", agent=agent, membre=membre
        ).order_by("-date_evenement").first()
        if deces:
            date_deces, lieu_deces = deces.date_evenement, deces.etablissement

    aujourdhui = date.today()  # la date du jour (fonctionne que USE_TZ soit activé ou non)
    formulaire = DocumentForm(
        request.POST or None,
        # Le type, l'agent et la personne concernée viennent de l'adresse : on les met dans l'objet dès le départ
        instance=Document(type_document=type_document, membre=membre),
        type_document=type_document,
        initial={
            "agent": agent.pk if agent else "",
            "numero": _numero_suggere(type_document, aujourdhui.year),
            "date_document": aujourdhui,
            "lieu": modeles.LIEU_DEFAUT,
            "objet": modeles.objet_defaut(id_type),
            "contenu": modeles.contenu_defaut(id_type, agent, membre, date_deces, lieu_deces),
        },
    )
    if request.method == "POST" and formulaire.is_valid():
        if id_type in TYPES_AGENT_REQUIS:
            formulaire.instance.agent = agent  # l'agent vient de l'adresse, jamais du formulaire
        document = _enregistrer(formulaire, utilisateur)
        messages.success(request, "Document enregistré. Vous pouvez l'imprimer.")
        return redirect("document_voir", id_type=id_type, id_document=document.pk)
    return render(
        request,
        "acces/formulaire.html",
        {"titre": f"Nouveau - {type_document.libelle_type_document}", "form": formulaire,
         "retour": "documents_liste", "retour_args": [id_type]},
    )


def reverse_liste(id_type):
    return reverse("documents_liste", args=[id_type])


def _page_etape(request, titre, formulaire, page_liste):
    return render(
        request, "acces/formulaire.html",
        {"titre": titre, "form": formulaire, "retour_url": page_liste},
    )


@module6_requis
def document_modifier(request, utilisateur, id_type, id_document):
    """Modification d'un document (le type et l'agent ne changent pas)."""
    document = get_object_or_404(
        Document.objects.select_related("type_document", "agent"), pk=id_document, type_document_id=id_type
    )
    formulaire = DocumentForm(request.POST or None, instance=document, type_document=document.type_document)
    if request.method == "POST" and formulaire.is_valid():
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Document modifié.")
        return redirect("document_voir", id_type=id_type, id_document=document.pk)
    return render(
        request,
        "acces/formulaire.html",
        {"titre": f"Modifier - {document.type_document.libelle_type_document}", "form": formulaire,
         "retour": "documents_liste", "retour_args": [id_type]},
    )


@module6_requis
def document_voir(request, utilisateur, id_type, id_document):
    """Page du document prête à imprimer (ou à enregistrer en PDF avec « Imprimer » du navigateur)."""
    document = get_object_or_404(
        Document.objects.select_related("type_document", "agent", "membre"),
        pk=id_document, type_document_id=id_type,
    )
    return render(request, "acces/document_imprimer.html", {"document": document})


@require_POST  # une suppression ne doit jamais se faire par un simple lien (GET)
@module6_requis
def document_supprimer(request, utilisateur, id_type, id_document):
    get_object_or_404(Document, pk=id_document, type_document_id=id_type).delete()
    messages.success(request, "Document supprimé.")
    return redirect("documents_liste", id_type=id_type)


# ---------------------------------------------------------------------------
# DOCUMENTS IMPORTÉS
# ---------------------------------------------------------------------------

@module6_requis
def document_importer(request, utilisateur, id_type):
    type_document = get_object_or_404(TypeDocument, pk=id_type)
    formulaire = ImportForm(
        request.POST or None, request.FILES or None,
        instance=DocumentImporte(type_document=type_document),
        initial={"date_document": date.today()},
    )
    if request.method == "POST" and formulaire.is_valid():
        formulaire.instance.nom_fichier = formulaire.cleaned_data["fichier"].name
        _enregistrer(formulaire, utilisateur)
        messages.success(request, "Document importé.")
        return redirect("documents_liste", id_type=id_type)
    return render(
        request,
        "acces/formulaire.html",
        {"titre": f"Importer - {type_document.libelle_type_document}", "form": formulaire,
         "retour": "documents_liste", "retour_args": [id_type]},
    )


@module6_requis
def import_telecharger(request, utilisateur, id_type, id_import):
    """Le fichier passe par cette vue : il n'a pas d'adresse publique."""
    doc = get_object_or_404(DocumentImporte, pk=id_import, type_document_id=id_type)
    try:
        contenu = doc.fichier.open("rb")
    except FileNotFoundError:
        raise Http404("Fichier introuvable sur le serveur.")
    return FileResponse(contenu, as_attachment=True, filename=doc.nom_fichier)


@require_POST
@module6_requis
def import_supprimer(request, utilisateur, id_type, id_import):
    doc = get_object_or_404(DocumentImporte, pk=id_import, type_document_id=id_type)
    doc.delete()
    doc.fichier.delete(save=False)  # efface aussi le fichier du disque
    messages.success(request, "Document importé supprimé.")
    return redirect("documents_liste", id_type=id_type)