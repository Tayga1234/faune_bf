from django.shortcuts import render

# Create your views here.
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from SPARQLWrapper import SPARQLWrapper, JSON
from django.http import JsonResponse
from .neoj4_driver import get_driver
from django.shortcuts import render
from django.http import JsonResponse
from .neoj4_driver import get_driver
from rest_framework import status
import logging
logger = logging.getLogger(__name__)

def home(request):
    """
    Vue principale qui affiche l'interface utilisateur.
    """
    return render(request, 'index.html')

def animals(request):
    """
    Vue qui affiche la liste des animaux avec filtrage et recherche.
    Ajoute plus d'informations et une meilleure organisation des données.
    """
    try:
        with get_driver().session() as session:
            # Vérifier d'abord si des animaux existent
            test_result = session.run("""
                MATCH (a:Animal)
                RETURN 
                    a.nom AS nom,
                    a.nomScientifique AS nom_scientifique,
                    a.description AS description,
                    a.taille AS taille,
                    a.poids AS poids,
                    labels(a) AS labels,
                    keys(a) AS properties
                ORDER BY a.nom
            """)
            
            # Afficher les résultats du test dans les logs
            logger.info("Résultats du test d'import des animaux:")
            for record in test_result:
                logger.info(f"Animal: {record['nom']}")
                logger.info(f"  Labels: {record['labels']}")
                logger.info(f"  Propriétés: {record['properties']}")
                logger.info(f"  Nom scientifique: {record['nom_scientifique']}")
                logger.info(f"  Description: {record['description']}")
                logger.info(f"  Taille: {record['taille']}")
                logger.info(f"  Poids: {record['poids']}")
                logger.info("---")
            
            # Si aucun animal n'est trouvé, afficher un message d'erreur
            if not test_result.single():
                return render(request, 'animaux.html', {
                    'error': "Aucun animal n'a été trouvé dans la base de données. Vérifiez l'importation des données."
                })

            # Récupérer tous les animaux avec leurs détails
            animals_result = session.run("""
                MATCH (a:Animal)
                OPTIONAL MATCH (a)-[:IS_A]->(t:Type)
                OPTIONAL MATCH (a)-[:APPARTIENT_A]->(f:Famille)
                OPTIONAL MATCH (a)-[:VIT_DANS]->(h:Habitat)
                OPTIONAL MATCH (a)-[:SE_TROUVE_DANS]->(z:ZoneEcologique)
                OPTIONAL MATCH (a)-[:A_REGIME]->(r:RegimeAlimentaire)
                RETURN 
                    a.nom AS nom,
                    a.nomScientifique AS nom_scientifique,
                    a.description AS description,
                    a.taille AS taille,
                    a.poids AS poids,
                    collect(DISTINCT t.name) AS types,
                    collect(DISTINCT f.name) AS familles,
                    collect(DISTINCT h.name) AS habitats,
                    collect(DISTINCT z.name) AS zones_ecologiques,
                    collect(DISTINCT r.name) AS regimes_alimentaires
                ORDER BY a.nom
            """)
            
            # Récupérer tous les types
            types_result = session.run("""
                MATCH (t:Type)
                RETURN t.name AS name, t.label AS label
                ORDER BY t.name
            """)
            
            # Récupérer toutes les familles
            families_result = session.run("""
                MATCH (f:Famille)
                RETURN f.name AS name, f.label AS label
                ORDER BY f.name
            """)
            
            # Préparer les données pour le template
            animals_data = []
            for record in animals_result:
                # Prendre le premier type et famille si existent
                main_type = record['types'][0] if record['types'] and len(record['types']) > 0 else None
                main_family = record['familles'][0] if record['familles'] and len(record['familles']) > 0 else None
                
                animal = {
                    'nom': record['nom'],
                    'nom_scientifique': record['nom_scientifique'],
                    'description': record['description'] or 'Non spécifiée',
                    'taille': record['taille'] or 'Non spécifiée',
                    'poids': record['poids'] or 'Non spécifiée',
                    'types': record['types'] if record['types'] and len(record['types']) > 0 else ['Non spécifié'],
                    'famille': main_family,
                    'famille_label': main_family if main_family else 'Non spécifiée',
                    'habitats': record['habitats'] if record['habitats'] and len(record['habitats']) > 0 else ['Non spécifié'],
                    'zones_ecologiques': record['zones_ecologiques'] if record['zones_ecologiques'] and len(record['zones_ecologiques']) > 0 else ['Non spécifié'],
                    'regimes_alimentaires': record['regimes_alimentaires'] if record['regimes_alimentaires'] and len(record['regimes_alimentaires']) > 0 else ['Non spécifié']
                }
                animals_data.append(animal)
            
            types_data = [{"name": r["name"], "label": r["label"]} for r in types_result]
            families_data = [{"name": r["name"], "label": r["label"]} for r in families_result]
            
            return render(request, 'animaux.html', {
                'animals': animals_data,
                'types': types_data,
                'families': families_data
            })
    except Exception as e:
        logger.error(f"Erreur lors de la récupération des données: {str(e)}")
        return render(request, 'animaux.html', {
            'error': str(e)
        })

def get_filtered_animals(request):
    """
    Recherche filtrée des animaux avec amélioration des performances et de la précision
    """
    query = request.GET.get('query', '').lower()
    type_filter = request.GET.get('type', '')
    family_filter = request.GET.get('family', '')
    
    try:
        with get_driver().session() as session:
            # Construire la requête dynamiquement selon les filtres
            query_parts = ["""
                MATCH (a:Animal)-[:IS_A]->(t:Type)
                OPTIONAL MATCH (t)-[:APPARTIENT_A]->(f:Famille)
                WHERE"""]
            params = {}
            
            conditions = []
            
            # Ajouter la condition de recherche textuelle
            if query:
                conditions.append("""
                    toLower(a.nom) CONTAINS $query OR
                    toLower(a.nomScientifique) CONTAINS $query OR
                    toLower(a.description) CONTAINS $query OR
                    toLower(a.nom_commun) CONTAINS $query OR
                    toLower(f.name) CONTAINS $query OR
                    ANY(type IN collect(DISTINCT t.name) WHERE toLower(type) CONTAINS $query)
                """)
                params['query'] = query
            
            # Ajouter le filtre de type
            if type_filter:
                conditions.append("t.name = $type")
                params['type'] = type_filter
            
            # Ajouter le filtre de famille
            if family_filter:
                conditions.append("f.name = $family")
                params['family'] = family_filter
            
            # Ajouter les conditions à la requête
            if conditions:
                query_parts.append(" AND ".join(conditions))
            
            # Ajouter la partie de retour des données
            query_parts.append("""
                RETURN DISTINCT 
                    a.nom as nom,
                    a.nomScientifique as nom_scientifique,
                    a.description as description,
                    a.taille as taille,
                    a.poids as poids,
                    a.nom_commun as nom_commun,
                    collect(DISTINCT t.name) as types,
                    f.name as famille,
                    f.label as famille_label,
                    a.habitat as habitat,
                    a.alimentation as alimentation,
                    a.espece as espece
                ORDER BY a.nom
            """)
            
            # Exécuter la requête
            animals = session.run("\n".join(query_parts), params)
            
            animals_list = []
            for record in animals:
                animal = {
                    'nom': record['nom'],
                    'nom_scientifique': record['nom_scientifique'],
                    'description': record['description'] or 'Non spécifiée',
                    'taille': record['taille'] or 'Non spécifiée',
                    'poids': record['poids'] or 'Non spécifiée',
                    'nom_commun': record['nom_commun'] or 'Non spécifié',
                    'types': record['types'] if record['types'] else ['Non spécifié'],
                    'famille': record['famille'],
                    'famille_label': record['famille_label'] or record['famille'] or 'Non spécifiée',
                    'habitat': record['habitat'] or 'Non spécifié',
                    'alimentation': record['alimentation'] or 'Non spécifiée',
                    'espece': record['espece'] or 'Non spécifiée'
                }
                animals_list.append(animal)
            
            return JsonResponse({
                'status': 'success',
                'data': animals_list
            })
            
    except Exception as e:
        logger.error(f"Erreur lors de la recherche filtrée: {str(e)}")
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

def get_animal_types(request):
    """
    API pour récupérer tous les types d'animaux.
    """
    try:
        with get_driver().session() as session:
            result = session.run("""
                MATCH (t:Type)
                RETURN t.name AS name, t.label AS label
                ORDER BY t.name
            """)
            data = [{"name": r["name"], "label": r["label"]} for r in result]
            return JsonResponse({
                "status": "success",
                "data": data
            })
    except Exception as e:
        return JsonResponse({
            "status": "error",
            "message": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

def get_animal_details(request, animal_name):
    """
    API pour récupérer les détails d'un animal.
    """
    try:
        with get_driver().session() as session:
            # Récupérer les types de l'animal
            types_result = session.run("""
                MATCH (a:Animal {nom: $name})-[:IS_A]->(t:Type)
                RETURN t.name AS type
            """, name=animal_name)
            
            # Récupérer les relations de l'animal
            relations_result = session.run("""
                MATCH (a:Animal {nom: $name})-[r:RELATION]->(b:Animal)
                RETURN type(r) AS type, b.nom AS target
            """, name=animal_name)
            
            types = [r["type"] for r in types_result]
            relations = [{"type": r["type"], "target": r["target"]} for r in relations_result]
            
            return JsonResponse({
                "status": "success",
                "data": {
                    "types": types,
                    "relations": relations
                }
            })
    except Exception as e:
        return JsonResponse({
            "status": "error",
            "message": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        
def animal_details(request, animal_name):
    """
    Vue qui affiche les détails d'un animal spécifique.
    Inclut toutes les informations disponibles de l'ontologie.
    """
    try:
        with get_driver().session() as session:
            # Récupérer les informations détaillées de l'animal
            animal_result = session.run("""
                MATCH (a:Animal {nom: $animal_name})
                OPTIONAL MATCH (a)-[:IS_A]->(t:Type)
                OPTIONAL MATCH (a)-[:APPARTIENT_A]->(f:Famille)
                OPTIONAL MATCH (a)-[:VIT_DANS]->(h:Habitat)
                OPTIONAL MATCH (a)-[:SE_TROUVE_DANS]->(z:ZoneEcologique)
                OPTIONAL MATCH (a)-[:A_REGIME]->(r:RegimeAlimentaire)
                OPTIONAL MATCH (a)-[rel]->(other:Animal)
                RETURN 
                    a.nom AS nom,
                    a.nomScientifique AS nom_scientifique,
                    a.description AS description,
                    a.taille AS taille,
                    a.poids AS poids,
                    collect(DISTINCT t.name) AS types,
                    collect(DISTINCT f.name) AS familles,
                    collect(DISTINCT h.name) AS habitats,
                    collect(DISTINCT z.name) AS zones_ecologiques,
                    collect(DISTINCT r.name) AS regimes_alimentaires,
                    collect(DISTINCT {
                        type: type(rel),
                        target: other.nom,
                        target_scientific: other.nomScientifique
                    }) AS relations
                ORDER BY a.nom
            """, animal_name=animal_name)
            
            animal_data = animal_result.single()
            if not animal_data:
                return render(request, 'animal_detail.html', {
                    'error': f"Animal '{animal_name}' non trouvé"
                })
            
            animal = {
                'nom': animal_data['nom'],
                'nom_scientifique': animal_data['nom_scientifique'],
                'description': animal_data['description'],
                'taille': animal_data['taille'],
                'poids': animal_data['poids'],
                'types': animal_data['types'] if animal_data['types'] else ['Non spécifié'],
                'famille': animal_data['familles'][0] if animal_data['familles'] else None,
                'famille_label': animal_data['familles'][0] if animal_data['familles'] else 'Non spécifiée',
                'habitats': animal_data['habitats'] if animal_data['habitats'] else ['Non spécifié'],
                'zones_ecologiques': animal_data['zones_ecologiques'] if animal_data['zones_ecologiques'] else ['Non spécifié'],
                'regimes_alimentaires': animal_data['regimes_alimentaires'] if animal_data['regimes_alimentaires'] else ['Non spécifié'],
                'relations': animal_data['relations'] if animal_data['relations'] else []
            }
            
            return render(request, 'animal_detail.html', {
                'animal': animal
            })
            
    except Exception as e:
        logger.error(f"Erreur lors de la récupération des détails de l'animal: {str(e)}")
        return render(request, 'animal_detail.html', {
            'error': str(e)
        })
        
        

def relations_graph(request):
    """
    Vue pour afficher la visualisation de l'ontologie.
    """
    try:
        with get_driver().session() as session:
            # Récupérer la hiérarchie des types
            types_result = session.run("""
                MATCH (t:Type)-[:IS_A]->(s:Type)
                RETURN t.name AS type, t.label AS label, s.name AS superType
            """)
            
            # Récupérer les relations entre types
            relations_result = session.run("""
                MATCH (t1:Type)-[r:RELATION]->(t2:Type)
                RETURN t1.name AS source, type(r) AS type, t2.name AS target
            """)
            
            # Récupérer les animaux par type
            animals_result = session.run("""
                MATCH (a:Animal)-[:IS_A]->(t:Type)
                RETURN a.nom AS nom, t.name AS type
            """)
            
            # Préparer les données pour Sigma.js
            nodes = []
            edges = []
            
            # Ajouter les types
            for record in types_result:
                nodes.append({
                    "id": record["type"],
                    "label": f"{record['type']} ({record['label']})",
                    "type": "type",
                    "superType": record["superType"],
                    "color": "#4CAF50"
                })
                edges.append({
                    "id": f"{record['type']}-{record['superType']}",
                    "source": record["type"],
                    "target": record["superType"],
                    "type": "IS_A",
                    "color": "#4CAF50"
                })
            
            # Ajouter les relations entre types
            for record in relations_result:
                edges.append({
                    "id": f"{record['source']}-{record['target']}",
                    "source": record["source"],
                    "target": record["target"],
                    "type": record["type"],
                    "color": "#2196F3"
                })
            
            # Ajouter les animaux
            for record in animals_result:
                nodes.append({
                    "id": f"animal_{record['nom']}",
                    "label": record['nom'],
                    "type": "animal",
                    "color": "#FF9800"
                })
                edges.append({
                    "id": f"{record['nom']}-{record['type']}",
                    "source": f"animal_{record['nom']}",
                    "target": record["type"],
                    "type": "IS_A",
                    "color": "#FF9800"
                })
            
            return render(request, 'relations_graph.html', {
                'nodes': nodes,
                'edges': edges
            })
    except Exception as e:
        return render(request, 'relations_graph.html', {
            'error': str(e)
        })
        
from django.http import JsonResponse
from .neoj4_driver import get_driver
from rest_framework import status

def list_animals(request):
    with get_driver().session() as session:
        result = session.run("MATCH (a:Animal) RETURN a.nom AS nom, a.nomScientifique AS sci")
        data = [{"nom": r["nom"], "nomScientifique": r["sci"]} for r in result]
    return JsonResponse(data, safe=False)


class AnimalsAPIView(APIView):
    def get(self, request):
        try:
            with get_driver().session() as session:
                result = session.run("MATCH (a:Animal) RETURN a.nom AS nom, a.nomScientifique AS sci")
                data = [{"nom": r["nom"], "nomScientifique": r["sci"]} for r in result]
                return Response({
                    "status": "success",
                    "message": "Successfully retrieved animals",
                    "data": data
                })
        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            
            
from rest_framework.views import APIView
from rest_framework.response import Response
from django.http import JsonResponse
from .neoj4_driver import get_driver
from rest_framework import status

def list_animals(request):
    with get_driver().session() as session:
        result = session.run("MATCH (a:Animal) RETURN a.nom AS nom, a.nomScientifique AS sci")
        data = [{"nom": r["nom"], "nomScientifique": r["sci"]} for r in result]
    return JsonResponse(data, safe=False)

class TestNeo4jConnection(APIView):
    def get(self, request):
        try:
            with get_driver().session() as session:
                result = session.run("RETURN 'Connected to Neo4j!' AS message")
                return Response({
                    "status": "success",
                    "message": result.single()['message']
                })
        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
from rest_framework.views import APIView
from rest_framework.response import Response
from django.http import JsonResponse
from .neoj4_driver import get_driver
from rest_framework import status

# Vue pour lister tous les animaux
def list_animals(request):
    """
    Vue de base pour lister tous les animaux avec leurs noms scientifiques.
    Utilise une requête simple Neo4j pour récupérer les informations.
    """
    with get_driver().session() as session:
        result = session.run("MATCH (a:Animal) RETURN a.nom AS nom, a.nomScientifique AS sci")
        data = [{"nom": r["nom"], "nomScientifique": r["sci"]} for r in result]
    return JsonResponse(data, safe=False)

# Vue API pour lister tous les animaux avec leurs types
class AnimalsAPIView(APIView):
    """
    API pour lister tous les animaux avec leurs types associés.
    Retourne une liste d'animaux avec leurs noms et types.
    """
    def get(self, request):
        try:
            with get_driver().session() as session:
                # Requête Neo4j pour récupérer tous les animaux
                result = session.run("""
                    MATCH (a:Animal)
                    RETURN a.nom AS nom, a.types AS types
                    ORDER BY a.nom
                """)
                data = [{"nom": r["nom"], "types": r["types"]} for r in result]
                return Response({
                    "status": "success",
                    "data": data
                })
        except Exception as e:
            # Gestion des erreurs
            return Response({
                "status": "error",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# Vue API pour lister tous les types d'animaux
class AnimalTypesAPIView(APIView):
    """
    API pour lister tous les types d'animaux disponibles.
    Chaque type inclut son nom et sa description (label).
    """
    def get(self, request):
        try:
            with get_driver().session() as session:
                # Requête pour récupérer tous les types
                result = session.run("""
                    MATCH (t:Type)
                    RETURN t.name AS name, t.label AS label
                    ORDER BY t.name
                """)
                data = [{"name": r["name"], "label": r["label"]} for r in result]
                return Response({
                    "status": "success",
                    "data": data
                })
        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# Vue API pour récupérer les relations d'un animal spécifique
class AnimalRelationsAPIView(APIView):
    """
    API pour récupérer les relations d'un animal spécifique.
    Affiche les autres animaux liés et le type de relation.
    """
    def get(self, request, nom):
        try:
            with get_driver().session() as session:
                # Requête pour trouver toutes les relations de l'animal
                result = session.run("""
                    MATCH (a:Animal {nom: $nom})-[r:RELATION]->(b:Animal)
                    RETURN b.nom AS target, r.relation_type AS relation_type
                """, nom=nom)
                data = [{"target": r["target"], "relation": r["relation_type"]} for r in result]
                return Response({
                    "status": "success",
                    "data": data
                })
        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            
def get_stats(request):
    """
    API pour récupérer les statistiques de l'ontologie.
    """
    try:
        with get_driver().session() as session:
            # Nombre d'animaux
            animals_count = session.run("MATCH (a:Animal) RETURN count(DISTINCT a)").single()[0]
            
            # Nombre de types
            types_count = session.run("MATCH (t:Type) RETURN count(DISTINCT t)").single()[0]
            
            # Nombre de relations
            relations_count = session.run("""
                MATCH (a:Animal)-[r:RELATION]->(b:Animal)
                RETURN count(DISTINCT r)
            """).single()[0]
            
            return JsonResponse({
                "status": "success",
                "data": {
                    "animals": animals_count,
                    "types": types_count,
                    "relations": relations_count
                }
            })
    except Exception as e:
        return JsonResponse({
            "status": "error",
            "message": str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
def about(request):
    """
    Vue pour la page À propos
    """
    context = {
        'title': 'À propos'
    }
    return render(request, 'about.html', context)


def get_animals(request):
    """Récupère la liste des animaux avec leurs propriétés"""
    try:
        with get_driver().session() as session:
            # Récupérer tous les animaux avec leurs propriétés
            animals = session.run("""
                MATCH (a:Animal)-[:BELONGS_TO]->(t:Type)-[:APPARTIENT_A]->(f:Famille)
                RETURN DISTINCT a.nom as nom,
                       a.description as description,
                       a.taille as taille,
                       a.poids as poids,
                       a.couleur as couleur,
                       a.habitat as habitat,
                       a.alimentation as alimentation,
                       a.espece as espece,
                       f.name as famille,
                       collect(DISTINCT t.name) as types
                ORDER BY a.nom
            """)
            
            animals_list = []
            for record in animals:
                animals_list.append({
                    'nom': record['nom'],
                    'description': record['description'],
                    'taille': record['taille'],
                    'poids': record['poids'],
                    'couleur': record['couleur'],
                    'habitat': record['habitat'],
                    'alimentation': record['alimentation'],
                    'espece': record['espece'],
                    'famille': record['famille'],
                    'types': record['types']
                })
            
            return JsonResponse({
                'status': 'success',
                'data': animals_list
            })
            
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

def get_filtered_animals(request):
    """Recherche filtrée des animaux"""
    query = request.GET.get('query', '').lower()
    try:
        with get_driver().session() as session:
            animals = session.run("""
                MATCH (a:Animal)-[:BELONGS_TO]->(t:Type)-[:APPARTIENT_A]->(f:Famille)
                WHERE toLower(a.nom) CONTAINS $query
                   OR toLower(a.description) CONTAINS $query
                   OR toLower(a.espece) CONTAINS $query
                   OR toLower(f.name) CONTAINS $query
                   OR ANY(type IN collect(DISTINCT t.name) WHERE toLower(type) CONTAINS $query)
                RETURN DISTINCT a.nom as nom,
                       a.description as description,
                       a.taille as taille,
                       a.poids as poids,
                       a.couleur as couleur,
                       a.habitat as habitat,
                       a.alimentation as alimentation,
                       a.espece as espece,
                       f.name as famille,
                       collect(DISTINCT t.name) as types
                ORDER BY a.nom
            """, {'query': query})
            
            animals_list = []
            for record in animals:
                animals_list.append({
                    'nom': record['nom'],
                    'description': record['description'],
                    'taille': record['taille'],
                    'poids': record['poids'],
                    'couleur': record['couleur'],
                    'habitat': record['habitat'],
                    'alimentation': record['alimentation'],
                    'espece': record['espece'],
                    'famille': record['famille'],
                    'types': record['types']
                })
            
            return JsonResponse({
                'status': 'success',
                'data': animals_list
            })
            
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

# api/views.py

def get_families(request):
    """Récupère la liste des familles"""
    try:
        with get_driver().session() as session:
            families = session.run("""
                MATCH (f:Famille)
                RETURN DISTINCT 
                    f.name as name,
                    f.label as label,
                    f.description as description
                ORDER BY f.name
            """)
            
            families_list = []
            for record in families:
                families_list.append({
                    'name': record['name'],
                    'label': record['label'] or record['name'],
                    'description': record['description']
                })
            
            return JsonResponse({
                'status': 'success',
                'data': families_list
            })
            
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

def get_types(request):
    """Récupère la liste des types avec leurs propriétés"""
    try:
        with get_driver().session() as session:
            # Vérifier la structure des types
            types = session.run("""
                MATCH (t:Type)
                RETURN 
                    t.name as name,
                    t.label as label,
                    t.description as description,
                    labels(t) as labels,
                    [(t)-[:IS_A]->(p:Type) | p.name] as parents
                ORDER BY t.name
            """)
            
            print("Types trouvés:")
            for record in types:
                print(f"Type: {record['name']}")
                print(f"Label: {record['label']}")
                print(f"Parents: {record['parents']}")
                print(f"Labels: {record['labels']}")
                print("-" * 40)
            
            # Récupérer les sous-classes de la classe Animal
            animal_types = session.run("""
                MATCH (t:Type)-[:IS_A]->(parent:Type)
                WHERE parent.name = 'Animal'
                RETURN DISTINCT 
                    t.name as name,
                    t.label as label,
                    t.description as description,
                    labels(t) as labels
                ORDER BY t.name
            """)
            
            print("\nSous-classes d'Animal:")
            for record in animal_types:
                print(f"Type: {record['name']}")
                print(f"Label: {record['label']}")
                print(f"Labels: {record['labels']}")
            
            # Créer la liste des types
            types_list = []
            for record in animal_types:
                types_list.append({
                    'name': record['name'],
                    'label': record['label'] or record['name'],
                    'description': record['description'],
                    'labels': record['labels']
                })
            
            return JsonResponse({
                'status': 'success',
                'data': types_list
            })
            
    except Exception as e:
        print(f"Erreur: {str(e)}")
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
           

def filter_animals(request):
    """Filtre les animaux par type et/ou famille"""
    type = request.GET.get('type', '')
    family = request.GET.get('family', '')
    query = request.GET.get('query', '')
    
    try:
        with get_driver().session() as session:
            # Construire la requête selon les filtres
            query_parts = ["MATCH (a:Animal)-[:BELONGS_TO]->(t:Type)"]
            params = {}
            
            conditions = []
            
            # Ajouter la condition de recherche textuelle
            if query:
                conditions.append("""
                    toLower(a.nom) CONTAINS $query OR
                    toLower(a.description) CONTAINS $query OR
                    toLower(a.espece) CONTAINS $query OR
                    toLower(t.name) CONTAINS $query
                """)
                params['query'] = query
            
            # Ajouter le filtre de type
            if type:
                conditions.append("t.name = $type")
                params['type'] = type
            
            # Ajouter le filtre de famille
            if family:
                conditions.append("f.name = $family")
                params['family'] = family
            
            # Ajouter les conditions à la requête
            if conditions:
                query_parts.append("WHERE " + " AND ".join(conditions))
            
            # Ajouter la partie de retour des données
            query_parts.append("""
                RETURN DISTINCT a.nom as nom,
                       a.description as description,
                       a.taille as taille,
                       a.poids as poids,
                       a.couleur as couleur,
                       a.habitat as habitat,
                       a.alimentation as alimentation,
                       a.espece as espece,
                       collect(DISTINCT t.name) as types
                ORDER BY a.nom
            """)
            
            # Exécuter la requête
            animals = session.run("\n".join(query_parts), params)
            
            animals_list = []
            for record in animals:
                animals_list.append({
                    'nom': record['nom'],
                    'description': record['description'],
                    'taille': record['taille'],
                    'poids': record['poids'],
                    'couleur': record['couleur'],
                    'habitat': record['habitat'],
                    'alimentation': record['alimentation'],
                    'espece': record['espece'],
                    'types': record['types']
                })
            
            return JsonResponse({
                'status': 'success',
                'data': animals_list
            })
            
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        

# def animals(request):
#     try:
#         with get_driver().session() as session:
#             # Récupérer les familles
#             families = session.run("""
#                 MATCH (f:Famille)
#                 RETURN DISTINCT 
#                     f.name as name,
#                     f.label as label
#                 ORDER BY f.name
#             """)
            
#             # Convertir les familles en liste Python
#             families_list = [{
#                 'name': record['name'],
#                 'label': record['label']
#             } for record in families]
            
#             # Récupérer les types (sous-classes de Animal)
#             types = session.run("""
#                 MATCH (t:Type)-[:IS_A]->(parent:Type)
#                 WHERE parent.name = 'Animal'
#                 RETURN DISTINCT 
#                     t.name as name,
#                     t.label as label
#                 ORDER BY t.name
#             """)
            
#             # Convertir les types en liste Python
#             types_list = [{
#                 'name': record['name'],
#                 'label': record['label']
#             } for record in types]
            
#             # Récupérer les animaux avec leurs types et familles
#             animals = session.run("""
#                 MATCH (a:Animal)
#                 OPTIONAL MATCH (a)-[:IS_A]->(t:Type)
#                 OPTIONAL MATCH (a)-[:appartientAFamille]->(f:Famille)
#                 WITH a, 
#                      collect(DISTINCT t.name) as types,
#                      collect(DISTINCT f.name) as families,
#                      collect(DISTINCT f.label) as family_labels
#                 ORDER BY a.name
#                 RETURN DISTINCT 
#                     a.name as nom,
#                     COALESCE(head(families), 'Non spécifiée') as famille,
#                     COALESCE(head(family_labels), 'Non spécifiée') as famille_label,
#                     types
#             """)
            
#             # Convertir les animaux en liste Python
#             animals_list = [{
#                 'nom': record['nom'],
#                 'famille': record['famille'],
#                 'famille_label': record['famille_label'],
#                 'types': record['types'] if record['types'] else []
#             } for record in animals]
            
#             # Préparer le contexte pour le template
#             context = {
#                 'animals': animals_list,
#                 'types': types_list,
#                 'families': families_list
#             }
            
#             return render(request, 'animaux.html', context)
            
#     except Exception as e:
#         logger.error(f"Erreur lors de la récupération des données: {str(e)}")
#         return render(request, 'animaux.html', {
#             'error': str(e)
#         })
        
        

def animal_details(request, animal_name):
    try:
        with get_driver().session() as session:
            # Récupérer l'animal avec ses relations
            animal_result = session.run("""
                MATCH (a:Animal {name: $name})
                OPTIONAL MATCH (a)-[:IS_A]->(t:Type)
                OPTIONAL MATCH (a)-[:appartientAFamille]->(f:Type)
                OPTIONAL MATCH (a)-[:aPourRegimeAlimentaire]->(r:Type)
                OPTIONAL MATCH (a)-[:vitDans]->(h:Type)
                OPTIONAL MATCH (a)-[:aPourStatutConservation]->(s:Type)
                OPTIONAL MATCH (a)-[:vitDans]->(l:Type)
                
                // Récupérer les propriétés de données
                WITH a, 
                     collect(DISTINCT t.name) as types,
                     collect(DISTINCT r.name) as regimes,
                     collect(DISTINCT h.name) as habitats,
                     collect(DISTINCT h.label) as habitats_labels,
                     collect(DISTINCT s.name) as statuts,
                     collect(DISTINCT l.name) as localites,
                     f,
                     a.nomCommun as nom_commun,
                     a.nomScientifique as nom_scientifique,
                     a.nomLocal as nom_local,
                     a.taille as taille,
                     a.poids as poids,
                     a.regimeAlimentaire as regime_alimentaire,
                     a.description as description
                     
                RETURN DISTINCT 
                    a.name as nom,
                    a.label as label,
                    COALESCE(f.name, 'Non spécifiée') as famille,
                    COALESCE(f.label, 'Non spécifiée') as famille_label,
                    types,
                    regimes,
                    habitats,
                    statuts,
                    localites,
                    nom_commun,
                    nom_scientifique,
                    nom_local,
                    taille,
                    poids,
                    regime_alimentaire,
                    description
            """, {"name": animal_name.replace('_', ' ')})
            
            # Convertir les résultats en dictionnaire Python
            animal_data = animal_result.single()
            if not animal_data:
                raise Http404("Animal non trouvé")
            
            # Préparer le contexte
            context = {
                'animal': {
                    'nom': animal_data['nom'],
                    'label': animal_data['label'],
                    'famille': animal_data['famille'],
                    'famille_label': animal_data['famille_label'],
                    'types': animal_data['types'],
                    'regimes': animal_data['regimes'],
                    'habitats': animal_data['habitats'],
                    'statuts': animal_data['statuts'],
                    'localites': animal_data['localites'],
                    'nom_commun': animal_data['nom_commun'],
                    'nom_scientifique': animal_data['nom_scientifique'],
                    'nom_local': animal_data['nom_local'],
                    'taille': animal_data['taille'],
                    'poids': animal_data['poids'],
                    'regime_alimentaire': animal_data['regime_alimentaire'],
                    'description': animal_data['description']
                }
            }
            
            return render(request, 'animal_details.html', context)
            
    except Exception as e:
        print(f"Erreur lors de la récupération des détails: {str(e)}")
        raise
    
    
# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
# from django.http import JsonResponse
# from .neoj4_driver import get_driver

# class AnimalsWithFamiliesAPIView(APIView):
#     """
#     API pour récupérer les animaux avec leurs familles
#     """
#     def get(self, request):
#         try:
#             with get_driver().session() as session:
#                 # Récupérer les animaux avec leurs types et familles
#                 animals = session.run("""
#                     MATCH (a:Animal)
#                     OPTIONAL MATCH (a)-[:IS_A]->(t:Type)
#                     OPTIONAL MATCH (a)-[:appartientAFamille]->(f:Famille)
#                     WITH a, 
#                          collect(DISTINCT t.name) as types,
#                          collect(DISTINCT f.name) as families,
#                          collect(DISTINCT f.label) as family_labels,
#                          collect(DISTINCT f) as family_nodes
#                     ORDER BY a.name
#                     RETURN DISTINCT 
#                         a.name as nom,
#                         COALESCE(head(families), 'Non spécifiée') as famille,
#                         COALESCE(head(family_labels), 'Non spécifiée') as famille_label,
#                         types,
#                         family_nodes
#                 """)
                
#                 # Convertir les animaux en liste Python
#                 animals_list = [{
#                     'nom': record['nom'],
#                     'famille': record['famille'],
#                     'famille_label': record['famille_label'],
#                     'types': record['types'] if record['types'] else [],
#                     'family_nodes': [{
#                         'name': f['name'],
#                         'label': f['label']
#                     } for f in record['family_nodes']] if record['family_nodes'] else []
#                 } for record in animals]
                
#                 return Response({
#                     'status': 'success',
#                     'data': animals_list
#                 }, status=status.HTTP_200_OK)
                
#         except Exception as e:
#             return Response({
#                 'status': 'error',
#                 'message': str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            
# class FamiliesAPIView(APIView):
#     """
#     API pour récupérer toutes les familles
#     """
#     def get(self, request):
#         try:
#             with get_driver().session() as session:
#                 # Récupérer toutes les familles
#                 families = session.run("""
#                     MATCH (f:Famille)
#                     WHERE f.name != 'Famille'  // Ignorer la classe de base Famille
#                     RETURN DISTINCT 
#                         f.name as name,
#                         f.label as label,
#                         f.description as description
#                     ORDER BY f.name
#                 """)
                
#                 # Convertir les familles en liste Python
#                 families_list = [{
#                     'name': record['name'],
#                     'label': record['label'],
#                     'description': record['description']
#                 } for record in families]
                
#                 return Response({
#                     'status': 'success',
#                     'data': families_list
#                 }, status=status.HTTP_200_OK)
                
#         except Exception as e:
#             return Response({
#                 'status': 'error',
#                 'message': str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
            
            
# class TypesAPIView(APIView):
#     """
#     API pour récupérer tous les types
#     """
#     def get(self, request):
#         try:
#             with get_driver().session() as session:
#                 types = session.run("""
#                     MATCH (t:Type)-[:IS_A]->(parent:Type)
#                     WHERE parent.name = 'Animal'
#                     RETURN DISTINCT 
#                         t.name as name,
#                         t.label as label
#                     ORDER BY t.name
#                 """)
                
#                 types_list = [{
#                     'name': record['name'],
#                     'label': record['label']
#                 } for record in types]
                
#                 return Response({
#                     'status': 'success',
#                     'data': types_list
#                 }, status=status.HTTP_200_OK)
                
#         except Exception as e:
#             return Response({
#                 'status': 'error',
#                 'message': str(e)
#             }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
import json
from rest_framework.response import Response
from rest_framework import status
from .neoj4_driver import get_driver

@method_decorator(csrf_exempt, name='dispatch')
class AnimalsRestAPI(View):
    """
    API REST pour récupérer les classes de la base Neo4j
    """
    def get(self, request):
        try:
            # Construire une requête simple pour récupérer les classes
            query = """
                CALL db.labels() YIELD label
                RETURN label
            """
            
            with get_driver().session() as session:
                # Exécuter la requête
                result = session.run(query)
                
                # Récupérer les résultats
                labels = []
                for record in result:
                    labels.append(record['label'])
                
                # Retourner uniquement les labels uniques
                unique_labels = list(set(labels))
                
                return JsonResponse({
                    'success': True,
                    'data': unique_labels,
                    'count': len(unique_labels)
                })
                
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)