import os
import sys
import django

# Set up Django environment
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from rag.models import RAGDocument
from rag.services import get_rag_service

def main():
    # 1. Create test_files directory for the user's sample PFEs
    os.makedirs('test_files', exist_ok=True)
    print("📁 Dossier 'test_files/' créé à la racine du projet.")

    # 2. Define the reference data extracted from the images
    documents = [
        {
            "title": "Grille d'évaluation officielle PFE ESPRIT",
            "doc_type": "grading",
            "content": (
                "Critères d'évaluation officiels du rapport et de la soutenance de Projet de Fin d'Études (PFE) ESPRIT :\n"
                "- Critère 1 : Comprendre et intégrer les enjeux et la stratégie de l'entreprise.\n"
                "- Critère 2 : Analyser et/ou chercher les solutions à un problème de conception, de réalisation, "
                "d'amélioration de produit, de système ou de services au sein d'une organisation.\n"
                "- Critère 3 : Conduire un projet de création, de conception, de réalisation, d'amélioration de produit, "
                "de système ou de service.\n"
                "- Critère 4 : Mettre en œuvre sa maîtrise scientifique ou technique au sein de l'organisation.\n"
                "- Critère 5 : Organiser sa mission et manager les ressources.\n"
                "- Critère 6 : Qualité et présentation du document écrit.\n"
                "- Critère 7 : Qualité de la présentation orale.\n"
                "- Critère 8 : Qualité de l'argumentation lors de la phase des questions."
            )
        },
        {
            "title": "Directives de mise en page et de rédaction du rapport",
            "doc_type": "mistakes",
            "content": (
                "Règles et consignes générales de mise en page pour le rapport écrit :\n"
                "- Police de caractère (Font) : Times New Roman\n"
                "- Taille de l'écriture : 12\n"
                "- Titres des chapitres : Taille 16, en gras (gras / bold)\n"
                "- Sous-titres (Titre 1) : Taille 14, en gras (gras / bold)\n"
                "- Sous-titres (Titre 2) : Taille 12, en gras (gras / bold)\n"
                "- Alignement du texte : Tous les paragraphes doivent être impérativement justifiés.\n"
                "- Interligne (Line spacing) : 1,5\n"
                "- Qualité de la langue : Attention capitale portée aux fautes d'orthographe, de grammaire et de formulation."
            )
        },
        {
            "title": "Structure exigée et plan type du rapport PFE",
            "doc_type": "structure",
            "content": (
                "Structure obligatoire et plan type pour la rédaction du rapport de PFE ESPRIT :\n"
                "- Page de garde : Doit contenir le logo 'Esprit Honoris', le titre du sujet, la mention 'Réalisé par', "
                "'Encadré par' (avec encadrants universitaire et entreprise) et l'année universitaire.\n"
                "- Résumé : Un résumé doit obligatoirement être présent, accompagné de mots-clés.\n"
                "- Table des matières : Doit être générée automatiquement.\n"
                "- Liste des figures et/ou tableaux.\n"
                "- Dédicaces.\n"
                "- Remerciements (optionnel).\n"
                "- Introduction générale : Cadre général du sujet, problématique, solution proposée et objectifs, "
                "ainsi que le plan détaillé du rapport.\n"
                "- Règle absolue de chapitre : Tous les chapitres doivent obligatoirement commencer par une introduction "
                "et se terminer par une conclusion.\n"
                "\n"
                "Chapitre 1 : Cadre général du projet\n"
                "- Introduction du chapitre.\n"
                "- 1. Présentation de l'organisme d'accueil (Esprit, bureau EspritTech créé en 2010, équipe ImagIn).\n"
                "- 2. Cadre du projet : 2.1 Contexte du projet (stage d'été effectué au sein de l'école ESPRIT), "
                "2.2 Problématique, 2.3 Étude de l'existant, 2.4 Critique de l'existant, 2.5 Solution proposée, "
                "2.6 Diagramme de Gantt.\n"
                "- Conclusion du chapitre (résumé du chapitre et introduction au chapitre suivant).\n"
                "\n"
                "Chapitre 2 : Réalisation\n"
                "- Introduction du chapitre.\n"
                "- 1. Introduction.\n"
                "- 2. Outils et langages utilisés : inclure des références entre crochets [ ] lors de la description.\n"
                "- 3. Réalisation : captures d'écrans des interfaces réelles réalisées accompagnées de descriptions.\n"
                "- 4. Conclusion du chapitre.\n"
                "\n"
                "- Conclusion générale : Rappeler le contexte du projet, la problématique, la solution proposée et les "
                "objectifs; exprimer clairement ce que l'étudiant a appris sur le plan personnel et professionnel; "
                "présenter au maximum 2 perspectives futures pour le sujet.\n"
                "- Références : Bibliographie complète citant les ouvrages.\n"
                "- Nétographies : Pour les sites web cités, indiquer devant chaque référence la date de visite. "
                "Exemple : URL (date de visite sous format JJ/MM/AAAA, ex: 30/07/2023)."
            )
        }
    ]

    # 3. Save to database
    print("\n💾 Insertion des documents dans la base de données Django...")
    created_count = 0
    for doc in documents:
        obj, created = RAGDocument.objects.get_or_create(
            title=doc["title"],
            defaults={
                "doc_type": doc["doc_type"],
                "content": doc["content"],
                "chroma_indexed": False
            }
        )
        if created:
            print(f"✅ Créé : '{obj.title}'")
            created_count += 1
        else:
            print(f"ℹ️ Déjà existant : '{obj.title}'")

    # 4. Trigger Vector database (ChromaDB) indexing
    print("\n🧠 Indexation vectorielle dans ChromaDB en cours...")
    try:
        rag_service = get_rag_service()
        indexed_count = rag_service.index_from_db()
        print(f"🎉 RAG synchronisé ! {indexed_count} document(s) nouvellement indexé(s) dans ChromaDB.")
    except Exception as e:
        print(f"❌ Erreur lors de l'indexation ChromaDB: {e}")

if __name__ == '__main__':
    main()
