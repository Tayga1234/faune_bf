from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
import json
from rest_framework.response import Response
from rest_framework import status
from .neoj4_driver import get_driver
import logging
import requests
logger = logging.getLogger(__name__)
from django.http import JsonResponse, Http404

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

@method_decorator(csrf_exempt, name='dispatch')
class ClassesAPI(View):
    """
    API REST pour récupérer les classes/labels de la base Neo4j
    """
    def get(self, request):
        try:
            # Récupérer les classes (labels) de la base Neo4j
            query = """
                CALL db.labels() YIELD label
                RETURN label
            """
            
            with get_driver().session() as session:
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

@method_decorator(csrf_exempt, name='dispatch')
class FamiliesAPI(View):
    """
    API REST pour récupérer les familles (individus de la classe Famille)
    """
    def get(self, request):
        try:
            # Récupérer les familles avec leurs propriétés
            query = """
                MATCH (f:Famille)
                RETURN DISTINCT f
                ORDER BY f.nom
            """
            
            with get_driver().session() as session:
                result = session.run(query)
                
                # Préparer les données
                families = []
                for record in result:
                    # Extraire les propriétés du noeud
                    properties = record['f'].items()
                    # Créer un dictionnaire des propriétés
                    props_dict = dict(properties)
                    
                    # Extraire le nom après "fauneBF.owx."
                    name = props_dict.get('nom')  
                    if name and isinstance(name, str) and name.startswith('fauneBF.owx.'):
                        clean_name = name[len('fauneBF.owx.'):]  
                        families.append({
                            'name': clean_name
                        })
                
                return JsonResponse({
                    'success': True,
                    'data': families,
                    'count': len(families)
                })
                
        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)


@method_decorator(csrf_exempt, name='dispatch')
class AnimalsAPI(View):
    def get(self, request):
        try:
            query = """
                MATCH (a:Amphibien|Oiseau|Reptile|Mammifere|Insecte|Poisson)
                OPTIONAL MATCH (a)-[:appartientAFamille]->(f:Famille)
                WHERE a.type IN ['Amphibien', 'Oiseau', 'Reptile', 'Mammifere', 'Insecte', 'Poisson']
                RETURN DISTINCT 
                    a,
                    labels(a) as labels,
                    f
                ORDER BY a.nom
            """

            with get_driver().session() as session:
                result = session.run(query)

                animals = []
                for record in result:
                    properties = record['a'].items()
                    props_dict = dict(properties)

                    name = props_dict.get('nom')
                    if name and isinstance(name, str) and name.startswith('fauneBF.owx.'):
                        clean_name = name[len('fauneBF.owx.'):]
                        
                        labels = record['labels']
                        type_animal = next((label for label in labels if label != 'Animal'), None)
                        
                        famille_name = ''
                        if record['f']:
                            famille_props = dict(record['f'].items())
                            famille_name = famille_props.get('nom', '')
                            if isinstance(famille_name, str) and famille_name.startswith('fauneBF.owx.'):
                                famille_name = famille_name[len('fauneBF.owx.'):]
                        
                        animals.append({
                            'name': clean_name,
                            'type': type_animal,
                            'family': famille_name if famille_name else None,
                            'properties': props_dict
                        })

                return JsonResponse({
                    'success': True,
                    'data': animals,
                    'count': len(animals)
                })

        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)


@method_decorator(csrf_exempt, name='dispatch')
class AnimalDetailAPI(View):
    def get(self, request, animal_name):
        try:
            # Préparer le nom avec le préfixe fauneBF.owx.
            full_name = f"fauneBF.owx.{animal_name}"
            
            # Requête Cypher pour récupérer toutes les relations et leurs propriétés
            query = """
                MATCH (a:Amphibien|Oiseau|Reptile|Mammifere|Insecte|Poisson {nom: $full_name})
                // Récupérer toutes les relations d'objet
                OPTIONAL MATCH (a)-[r1:appartientAFamille]->(f:Famille)
                OPTIONAL MATCH (a)-[r2:setrouveA]->(l:LocaliteGeo)
                OPTIONAL MATCH (a)-[r3:vitDans]->(h:Habitat)
                OPTIONAL MATCH (a)-[r4:aRegime]->(r:RegimeAlimentaire)
                OPTIONAL MATCH (h)-[r5:contient]->(z:ZoneEcologique)
                OPTIONAL MATCH (z)-[r6:seTrouveDans]->(ap:AireProtegee)
                // Récupérer les propriétés de chaque relation
                WITH DISTINCT a, f, l, h, r, z, ap, r1, r2, r3, r4, r5, r6
                RETURN DISTINCT 
                    a,
                    labels(a) as labels,
                    collect(DISTINCT {
                        relation: {
                            type: 'appartientAFamille',
                            properties: keys(r1)
                        },
                        target: {
                            id: f.nom,
                            labels: labels(f),
                            properties: {
                                nom: f.nom,
                                nom_scientifique: f.nom_scientifique,
                                nom_commun: f.nom_commun,
                                nom_local: f.nom_local,
                                taille: f.taille,
                                poids: f.poids,
                                description: f.description
                            }
                        }
                    }) as famille_relations,
                    collect(DISTINCT {
                        relation: {
                            type: 'setrouveA',
                            properties: keys(r2)
                        },
                        target: {
                            id: l.nom,
                            labels: labels(l),
                            properties: {
                                nom: l.nom,
                                nom_scientifique: l.nom_scientifique,
                                nom_commun: l.nom_commun,
                                nom_local: l.nom_local,
                                taille: l.taille,
                                poids: l.poids,
                                description: l.description
                            }
                        }
                    }) as localite_relations,
                    collect(DISTINCT {
                        relation: {
                            type: 'vitDans',
                            properties: keys(r3)
                        },
                        target: {
                            id: h.nom,
                            labels: labels(h),
                            properties: {
                                nom: h.nom,
                                nom_scientifique: h.nom_scientifique,
                                nom_commun: h.nom_commun,
                                nom_local: h.nom_local,
                                taille: h.taille,
                                poids: h.poids,
                                description: h.description
                            }
                        }
                    }) as habitat_relations,
                    collect(DISTINCT {
                        relation: {
                            type: 'aRegime',
                            properties: keys(r4)
                        },
                        target: {
                            id: r.nom,
                            labels: labels(r),
                            properties: {
                                nom: r.nom,
                                nom_scientifique: r.nom_scientifique,
                                nom_commun: r.nom_commun,
                                nom_local: r.nom_local,
                                taille: r.taille,
                                poids: r.poids,
                                description: r.description
                            }
                        }
                    }) as regime_relations,
                    collect(DISTINCT {
                        relation: {
                            type: 'contient',
                            properties: keys(r5)
                        },
                        target: {
                            id: z.nom,
                            labels: labels(z),
                            properties: {
                                nom: z.nom,
                                nom_scientifique: z.nom_scientifique,
                                nom_commun: z.nom_commun,
                                nom_local: z.nom_local,
                                taille: z.taille,
                                poids: z.poids,
                                description: z.description
                            }
                        }
                    }) as zone_relations,
                    collect(DISTINCT {
                        relation: {
                            type: 'seTrouveDans',
                            properties: keys(r6)
                        },
                        target: {
                            id: ap.nom,
                            labels: labels(ap),
                            properties: {
                                nom: ap.nom,
                                nom_scientifique: ap.nom_scientifique,
                                nom_commun: ap.nom_commun,
                                nom_local: ap.nom_local,
                                taille: ap.taille,
                                poids: ap.poids,
                                description: ap.description
                            }
                        }
                    }) as aire_relations,
                    keys(a) as properties
            """

            with get_driver().session() as session:
                result = session.run(query, {"full_name": full_name})
                record = result.single()
                
                if not record:
                    return JsonResponse({
                        'success': False,
                        'error': 'Animal non trouvé dans la base de données'
                    }, status=404)
                
                # Récupérer toutes les propriétés de l'animal
                properties = record['a'].items()
                props_dict = dict(properties)
                
                # Nettoyer le nom
                name = props_dict.get('nom')
                if name and isinstance(name, str) and name.startswith('fauneBF.owx.'):
                    clean_name = name[len('fauneBF.owx.'):]
                
                # Extraire le type
                labels = record['labels']
                type_animal = next((label for label in labels if label != 'Animal'), None)
                
                # Construire la réponse avec toutes les relations et propriétés
                animal = {
                    'id': name,
                    'name': clean_name,
                    'type': type_animal,
                    'properties': {},
                    'relations': {
                        'famille': record['famille_relations'],
                        'localite': record['localite_relations'],
                        'habitat': record['habitat_relations'],
                        'regime': record['regime_relations'],
                        'zone': record['zone_relations'],
                        'aire': record['aire_relations']
                    }
                }
                
                # Ajouter toutes les propriétés
                for key, value in props_dict.items():
                    if isinstance(value, str) and value.startswith('[') and value.endswith(']'):
                        try:
                            import ast
                            prop_list = ast.literal_eval(value)
                            animal['properties'][key] = prop_list[0] if isinstance(prop_list, list) and prop_list else value
                        except:
                            animal['properties'][key] = value
                    else:
                        animal['properties'][key] = value
                
                # return JsonResponse({
                #     'success': True,
                #     'data': animal
                # })
                return render(request, 'animal_details.html', {
                    'animal': animal,
                    'error': None
                })

        except Exception as e:
            logger.error(f"Erreur dans AnimalDetailAPI: {str(e)}")
            return JsonResponse({
                'success': False,
                'error': str(e)
            }, status=500)


def detail(request, animal_name):
    try:
        # Préparer le nom avec le préfixe fauneBF.owx.
        full_name = f"fauneBF.owx.{animal_name}"
        
        # Requête Cypher pour récupérer toutes les relations et leurs propriétés
        query = """
            MATCH (a:Amphibien|Oiseau|Reptile|Mammifere|Insecte|Poisson {nom: $full_name})
            // Récupérer toutes les relations d'objet
            OPTIONAL MATCH (a)-[r1:appartientAFamille]->(f:Famille)
            OPTIONAL MATCH (a)-[r2:setrouveA]->(l:LocaliteGeo)
            OPTIONAL MATCH (a)-[r3:vitDans]->(h:Habitat)
            OPTIONAL MATCH (a)-[r4:aRegime]->(r:RegimeAlimentaire)
            OPTIONAL MATCH (h)-[r5:contient]->(z:ZoneEcologique)
            OPTIONAL MATCH (z)-[r6:seTrouveDans]->(ap:AireProtegee)
            // Récupérer les propriétés de chaque relation
            WITH DISTINCT a, f, l, h, r, z, ap, r1, r2, r3, r4, r5, r6
            RETURN DISTINCT 
                a,
                labels(a) as labels,
                collect(DISTINCT {
                    relation: {
                        type: 'appartientAFamille',
                        properties: keys(r1)
                    },
                    target: {
                        id: f.nom,
                        labels: labels(f),
                        properties: {
                            nom: f.nom,
                            nom_scientifique: f.nom_scientifique,
                            nom_commun: f.nom_commun,
                            nom_local: f.nom_local,
                            taille: f.taille,
                            poids: f.poids,
                            description: f.description
                        }
                    }
                }) as famille_relations,
                collect(DISTINCT {
                    relation: {
                        type: 'setrouveA',
                        properties: keys(r2)
                    },
                    target: {
                        id: l.nom,
                        labels: labels(l),
                        properties: {
                            nom: l.nom,
                            nom_scientifique: l.nom_scientifique,
                            nom_commun: l.nom_commun,
                            nom_local: l.nom_local,
                            taille: l.taille,
                            poids: l.poids,
                            description: l.description
                        }
                    }
                }) as localite_relations,
                collect(DISTINCT {
                    relation: {
                        type: 'vitDans',
                        properties: keys(r3)
                    },
                    target: {
                        id: h.nom,
                        labels: labels(h),
                        properties: {
                            nom: h.nom,
                            nom_scientifique: h.nom_scientifique,
                            nom_commun: h.nom_commun,
                            nom_local: h.nom_local,
                            taille: h.taille,
                            poids: h.poids,
                            description: h.description
                        }
                    }
                }) as habitat_relations,
                collect(DISTINCT {
                    relation: {
                        type: 'aRegime',
                        properties: keys(r4)
                    },
                    target: {
                        id: r.nom,
                        labels: labels(r),
                        properties: {
                            nom: r.nom,
                            nom_scientifique: r.nom_scientifique,
                            nom_commun: r.nom_commun,
                            nom_local: r.nom_local,
                            taille: r.taille,
                            poids: r.poids,
                            description: r.description
                        }
                    }
                }) as regime_relations,
                collect(DISTINCT {
                    relation: {
                        type: 'contient',
                        properties: keys(r5)
                    },
                    target: {
                        id: z.nom,
                        labels: labels(z),
                        properties: {
                            nom: z.nom,
                            nom_scientifique: z.nom_scientifique,
                            nom_commun: z.nom_commun,
                            nom_local: z.nom_local,
                            taille: z.taille,
                            poids: z.poids,
                            description: z.description
                        }
                    }
                }) as zone_relations,
                collect(DISTINCT {
                    relation: {
                        type: 'seTrouveDans',
                        properties: keys(r6)
                    },
                    target: {
                        id: ap.nom,
                        labels: labels(ap),
                        properties: {
                            nom: ap.nom,
                            nom_scientifique: ap.nom_scientifique,
                            nom_commun: ap.nom_commun,
                            nom_local: ap.nom_local,
                            taille: ap.taille,
                            poids: ap.poids,
                            description: ap.description
                        }
                    }
                }) as aire_relations,
                keys(a) as properties
        """

        with get_driver().session() as session:
            result = session.run(query, {"full_name": full_name})
            record = result.single()
            
            if not record:
                return JsonResponse({
                    'success': False,
                    'error': 'Animal non trouvé dans la base de données'
                }, status=404)
            
            # Récupérer toutes les propriétés de l'animal
            properties = record['a'].items()
            props_dict = dict(properties)
            
            # Nettoyer le nom
            name = props_dict.get('nom')
            if name and isinstance(name, str) and name.startswith('fauneBF.owx.'):
                clean_name = name[len('fauneBF.owx.'):]
            
            # Extraire le type
            labels = record['labels']
            type_animal = next((label for label in labels if label != 'Animal'), None)
            
            # Construire la réponse avec toutes les relations et propriétés
            animal = {
                'id': name,
                'name': clean_name,
                'type': type_animal,
                'properties': {},
                'relations': {
                    'famille': record['famille_relations'],
                    'localite': record['localite_relations'],
                    'habitat': record['habitat_relations'],
                    'regime': record['regime_relations'],
                    'zone': record['zone_relations'],
                    'aire': record['aire_relations']
                }
            }
            
            # Ajouter toutes les propriétés
            for key, value in props_dict.items():
                if isinstance(value, str) and value.startswith('[') and value.endswith(']'):
                    try:
                        import ast
                        prop_list = ast.literal_eval(value)
                        animal['properties'][key] = prop_list[0] if isinstance(prop_list, list) and prop_list else value
                    except:
                        animal['properties'][key] = value
                else:
                    animal['properties'][key] = value
            
            return render(request, 'animal_details.html',{
                'success': True,
                'animal': animal,
                'error': str(e)
            })

    except Exception as e:
        logger.error(f"Erreur dans animal_details: {str(e)}")
        return render(request, 'animal_details.html', {
            'animal': None,
            'error': str(e)
        })




from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger

def animals(request):
    try:
        # Récupérer les animaux via l'API REST
        response = requests.get('http://localhost:8000/api/animals/')
        response.raise_for_status()
        data = response.json()
        
        # Extraire et transformer les données
        animals_data = []
        for animal in data.get('data', []):
            animals_data.append({
                'nom': animal['name'],
                'nom_scientifique': animal['properties'].get('nom_scientifique', ''),
                'types': [animal['type']],
                'famille': animal['properties'].get('famille', ''),
                'famille_label': animal['properties'].get('famille_label', '')
            })
        
        # Pagination
        paginator = Paginator(animals_data, 10)  # 10 animaux par page
        page = request.GET.get('page', 1)
        
        try:
            animals = paginator.page(page)
        except PageNotAnInteger:
            animals = paginator.page(1)
        except EmptyPage:
            animals = paginator.page(paginator.num_pages)
        
        # Préparer les données pour le template
        context = {
            'animals': animals,
            'animal_types': set(animal['type'] for animal in data.get('data', []) if animal.get('type')),
            'animal_family': set(animal['famille_label'] for animal in data.get('data', []) if animal.get('famille_label'))
        }
        
        return render(request, 'animaux.html', context)
        
    except requests.RequestException as e:
        context = {
            'error': f"Erreur lors de la récupération des données : {str(e)}"
        }
        return render(request, 'animaux.html', context)


def relations_graph(request):
    """
    Vue pour afficher une visualisation complète du graphe avec tous les nœuds et relations
    """
    try:
        with get_driver().session() as session:
            # Récupérer tous les nœuds principaux (classes, types, familles, habitats, etc.)
            nodes_query = """
                MATCH (n)
                WHERE 
                    labels(n) IN [['Animal'], ['Type'], ['Famille'], ['Habitat'], 
                               ['ZoneEcologique'], ['AireProtegee'], ['LocaliteGeo'], 
                               ['RegimeAlimentaire']]
                RETURN 
                    id(n) AS id,
                    n.nom AS nom,
                    labels(n)[0] AS type,
                    n.nom_scientifique AS nom_scientifique,
                    n.description AS description
                LIMIT 500
            """
            
            # Récupérer toutes les relations entre les nœuds
            relations_query = """
                MATCH (a)-[r]->(b)
                WHERE 
                    any(label IN labels(a) WHERE label IN ['Animal', 'Type', 'Famille', 'Habitat', 
                                                         'ZoneEcologique', 'AireProtegee', 'LocaliteGeo', 
                                                         'RegimeAlimentaire'])
                    AND any(label IN labels(b) WHERE label IN ['Animal', 'Type', 'Famille', 'Habitat',
                                                             'ZoneEcologique', 'AireProtegee', 'LocaliteGeo',
                                                             'RegimeAlimentaire'])
                RETURN 
                    id(a) AS source,
                    id(b) AS target,
                    type(r) AS relation,
                    properties(r) AS properties
                LIMIT 1000
            """
            
            nodes_result = session.run(nodes_query)
            relations_result = session.run(relations_query)
            
            # Préparer les données pour le template
            nodes = []
            node_ids = set()
            
            for record in nodes_result:
                node_id = record['id']
                if node_id not in node_ids:
                    nodes.append({
                        'id': node_id,
                        'nom': record['nom'],
                        'type': record['type'],
                        'nom_scientifique': record.get('nom_scientifique', ''),
                        'description': record.get('description', '')
                    })
                    node_ids.add(node_id)
            
            relations = []
            for record in relations_result:
                relations.append({
                    'source': record['source'],
                    'target': record['target'],
                    'relation': record['relation'],
                    'properties': record['properties']
                })
            
            context = {
                'nodes': nodes,
                'relations': relations,
                'title': 'Vue complète du graphe',
                'node_types': sorted(list(set(node['type'] for node in nodes)))
            }
            
            return render(request, 'relations_graph.html', context)
            
    except Exception as e:
        import traceback
        logger.error(f"Erreur dans relations_graph: {str(e)}\n{traceback.format_exc()}")
        return render(request, 'relations_graph.html', {
            'error': f"Erreur lors de la récupération des données : {str(e)}"
        })
    

            
   

        
def about(request):
    """
    Vue pour la page À propos
    """
    context = {
        'title': 'À propos'
    }
    return render(request, 'about.html', context)
