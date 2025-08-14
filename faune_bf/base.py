from neo4j import GraphDatabase
from owlready2 import *
import os

def get_driver():
    """Obtient une connexion à Neo4j"""
    return GraphDatabase.driver(
        "bolt://localhost:7687",
        auth=("neo4j", "ontology_faune_bf_new")
    )

def clear_database():
    """Supprime toutes les données existantes"""
    try:
        with get_driver().session() as session:
            session.run("MATCH (n) DETACH DELETE n")
        print("Base de données vidée avec succès")
    except Exception as e:
        print(f"Erreur lors du nettoyage de la base: {e}")
def add_animal_orders():
    try:
        with get_driver().session() as session:
            # Créer les ordres d'animaux
            orders = [
                {
                    'name': 'Primates',
                    'label': 'Primates',
                    'description': 'Ordre des primates',
                    'families': [
                        'Cercopithecidae',  # Cercopithèques
                        'Galagidae'        # Galagos
                    ]
                },
                {
                    'name': 'Carnivores',
                    'label': 'Carnivores',
                    'description': 'Ordre des carnivores',
                    'families': [
                        'Canidae',  # Chiens
                        'Felidae'   # Félins
                    ]
                },
                {
                    'name': 'Artiodactyles',
                    'label': 'Artiodactyles',
                    'description': 'Ordre des artiodactyles',
                    'families': [
                        'Bovidae',  # Bovidés
                        'Suidae'    # Porcins
                    ]
                },
                {
                    'name': 'Rodents',
                    'label': 'Rongeurs',
                    'description': 'Ordre des rongeurs',
                    'families': [
                        'Hystricidae',  # Porcs-épics
                        'Muridae'       # Souris
                    ]
                }
            ]
            
            # Créer les ordres
            for order in orders:
                # Créer l'ordre
                session.run("""
                    MERGE (o:Type {
                        name: $name,
                        label: $label,
                        description: $description
                    })
                """, order)
                
                # Créer la relation IS_A avec Animal
                session.run("""
                    MATCH (o:Type {name: $name})
                    MATCH (a:Type {name: 'Animal'})
                    MERGE (o)-[:IS_A]->(a)
                """, {'name': order['name']})
                
                # Créer les relations avec les familles
                for family in order['families']:
                    session.run("""
                        MATCH (o:Type {name: $order_name})
                        MATCH (f:Type {name: $family_name})
                        MERGE (f)-[:BELONGS_TO]->(o)
                    """, {
                        'order_name': order['name'],
                        'family_name': family
                    })
                
                print(f"Ordre créé: {order['name']}")
            
            print("Ordres d'animaux créés avec succès")
            
    except Exception as e:
        print(f"Erreur lors de la création des ordres: {str(e)}")
        raise
    
def create_constraints():
    """Crée les contraintes nécessaires dans Neo4j"""
    try:
        with get_driver().session() as session:
            # Créer les contraintes une par une pour Neo4j 5.x
            session.run("""
                CREATE CONSTRAINT IF NOT EXISTS FOR (a:Animal) REQUIRE a.nom IS UNIQUE
            """)
            session.run("""
                CREATE CONSTRAINT IF NOT EXISTS FOR (t:Type) REQUIRE t.name IS UNIQUE
            """)
            session.run("""
                CREATE CONSTRAINT IF NOT EXISTS FOR (f:Famille) REQUIRE f.name IS UNIQUE
            """)
            session.run("""
                CREATE CONSTRAINT IF NOT EXISTS FOR (r:RegimeAlimentaire) REQUIRE r.name IS UNIQUE
            """)
            session.run("""
                CREATE CONSTRAINT IF NOT EXISTS FOR (h:Habitat) REQUIRE h.name IS UNIQUE
            """)
            session.run("""
                CREATE CONSTRAINT IF NOT EXISTS FOR (s:StatutConservation) REQUIRE s.name IS UNIQUE
            """)
            session.run("""
                CREATE CONSTRAINT IF NOT EXISTS FOR (l:LocaliteGeo) REQUIRE l.name IS UNIQUE
            """)
            print("Contraintes créées avec succès")
    except Exception as e:
        print(f"Erreur lors de la création des contraintes: {e}")

def import_ontology():
    """Importe l'ontologie dans Neo4j"""
    try:
        # Obtenir le chemin absolu du fichier
        current_dir = os.path.dirname(os.path.abspath(__file__))
        onto_path = os.path.join(current_dir, 'nouveau.owx')
        
        # Charger l'ontologie
        onto = get_ontology(f"file://{onto_path}").load()
        
        # Créer les contraintes
        create_constraints()
        
        with get_driver().session() as session:
            # Importer les types (classes)
            print("Importation des types...")
            for cls in onto.classes():
                if cls.name != 'Thing':
                    class_name = cls.name.replace(' ', '_').replace('-', '_')
                    properties = {
                        'name': class_name,
                        'label': cls.label.first() if cls.label else class_name,
                        'description': cls.comment.first() if cls.comment else ''
                    }
                    
                    # Déterminer le type de nœud en fonction de la classe parente
                    if any(p.name in ['Animal', 'Mammifere', 'Oiseau', 'Reptile', 'Insecte', 'Poisson', 'Amphibien'] 
                           for p in cls.is_a):
                        node_type = 'Animal'
                    elif any(p.name in ['Habitat', 'MilieuAquatique', 'MilieuTerrestre'] for p in cls.is_a):
                        node_type = 'Habitat'
                    elif any(p.name == 'LocaliteGeo' for p in cls.is_a):
                        node_type = 'LocaliteGeo'
                    else:
                        node_type = 'Type'
                    
                    session.run(f"""
                        MERGE (t:{node_type} {{
                            name: $name,
                            label: $label,
                            description: $description
                        }})
                    """, properties)
                    print(f"Type importé: {class_name}")
            
            # Créer les relations IS_A entre les types
            print("Création des relations IS_A...")
            for cls in onto.classes():
                if cls.name != 'Thing':
                    class_name = cls.name.replace(' ', '_').replace('-', '_')
                    for parent in cls.is_a:
                        if parent.name != 'Thing':
                            parent_name = parent.name.replace(' ', '_').replace('-', '_')
                            session.run("""
                                MATCH (parent:Type {name: $parent_name})
                                MATCH (child:Type {name: $child_name})
                                MERGE (child)-[:IS_A]->(parent)
                            """, {
                                'parent_name': parent_name,
                                'child_name': class_name
                            })
                            print(f"Relation IS_A créée: {class_name} -> {parent_name}")
            
            # Importer les régimes alimentaires
            print("Importation des régimes alimentaires...")
            for regime in onto.RegimeAlimentaire.instances():
                regime_name = regime.name.replace(' ', '_').replace('-', '_')
                session.run("""
                    MERGE (r:RegimeAlimentaire {
                        name: $name,
                        label: $label,
                        description: $description
                    })
                """, {
                    'name': regime_name,
                    'label': regime.label.first() if regime.label else regime_name,
                    'description': regime.comment.first() if regime.comment else ''
                })
                print(f"Régime importé: {regime_name}")
            
            # Importer les familles
            print("Importation des familles...")
            for family in onto.Famille.instances():
                family_name = family.name.replace(' ', '_').replace('-', '_')
                session.run("""
                    MERGE (f:Famille {
                        name: $name,
                        label: $label,
                        description: $description
                    })
                """, {
                    'name': family_name,
                    'label': family.label.first() if family.label else family_name,
                    'description': family.comment.first() if family.comment else ''
                })
                print(f"Famille importée: {family_name}")
            
            # Importer les habitats
            print("Importation des habitats...")
            for habitat in onto.Habitat.instances():
                habitat_name = habitat.name.replace(' ', '_').replace('-', '_')
                session.run("""
                    MERGE (h:Habitat {
                        name: $name,
                        label: $label,
                        description: $description
                    })
                """, {
                    'name': habitat_name,
                    'label': habitat.label.first() if habitat.label else habitat_name,
                    'description': habitat.comment.first() if habitat.comment else ''
                })
                print(f"Habitat importé: {habitat_name}")
            
            add_animal_orders()
            
            # Importer les statuts de conservation
            print("Importation des statuts de conservation...")
            for statut in onto.StatutConservation.instances():
                statut_name = statut.name.replace(' ', '_').replace('-', '_')
                session.run("""
                    MERGE (s:StatutConservation {
                        name: $name,
                        label: $label,
                        description: $description
                    })
                """, {
                    'name': statut_name,
                    'label': statut.label.first() if statut.label else statut_name,
                    'description': statut.comment.first() if statut.comment else ''
                })
                print(f"Statut importé: {statut_name}")
            
            # Importer les localités géographiques
            print("Importation des localités géographiques...")
            for localite in onto.LocaliteGeo.instances():
                localite_name = localite.name.replace(' ', '_').replace('-', '_')
                session.run("""
                    MERGE (l:LocaliteGeo {
                        name: $name,
                        label: $label,
                        latitude: $latitude,
                        longitude: $longitude,
                        description: $description
                    })
                """, {
                    'name': localite_name,
                    'label': localite.label.first() if localite.label else localite_name,
                    'latitude': getattr(localite, 'latitude', ''),
                    'longitude': getattr(localite, 'longitude', ''),
                    'description': localite.comment.first() if localite.comment else ''
                })
                print(f"Localité importée: {localite_name}")
                            # Importer les animaux
            print("Importation des animaux...")
            for animal in onto.Animal.instances():
                animal_name = animal.name.replace(' ', '_').replace('-', '_')
                
                # Récupérer toutes les propriétés de l'animal
                properties = {
                    'nom': animal_name,
                    'nom_commun': getattr(animal, 'nom_commun', '') or '',
                    'nom_scientifique': getattr(animal, 'nomScientifique', '') or '',
                    'nom_local': getattr(animal, 'nomLocal', '') or '',
                    'taille': getattr(animal, 'taille', '') or '',
                    'poids': getattr(animal, 'poids', '') or '',
                    'description': animal.comment.first() if animal.comment else ''
                }
                
                # Créer l'animal
                session.run("""
                    MERGE (a:Animal {
                        nom: $nom,
                        nom_commun: $nom_commun,
                        nom_scientifique: $nom_scientifique,
                        nom_local: $nom_local,
                        taille: $taille,
                        poids: $poids,
                        description: $description
                    })
                """, properties)
                
                # Créer les relations
                # Type de l'animal
                for type_ in animal.is_a:
                    if type_.name not in ['Thing', 'Animal']:
                        type_name = type_.name.replace(' ', '_').replace('-', '_')
                        session.run("""
                            MATCH (a:Animal {nom: $animal_name})
                            MATCH (t:Type {name: $type_name})
                            MERGE (a)-[:BELONGS_TO]->(t)
                        """, {
                            'animal_name': animal_name,
                            'type_name': type_name
                        })
                
                # Famille
                if hasattr(animal, 'appartientAFamille'):
                    for famille in animal.appartientAFamille:
                        session.run("""
                            MATCH (a:Animal {nom: $animal_name})
                            MATCH (f:Famille {name: $famille})
                            MERGE (a)-[:appartientAFamille]->(f)
                        """, {'animal_name': animal_name, 'famille': famille.name})
                
                # Régime alimentaire
                if hasattr(animal, 'aRegime'):
                    for regime in animal.aRegime:
                        session.run("""
                            MATCH (a:Animal {nom: $animal_name})
                            MATCH (r:RegimeAlimentaire {name: $regime})
                            MERGE (a)-[:aRegime]->(r)
                        """, {'animal_name': animal_name, 'regime': regime.name})
                
                # Habitat
                if hasattr(animal, 'vitDans'):
                    for habitat in animal.vitDans:
                        session.run("""
                            MATCH (a:Animal {nom: $animal_name})
                            MATCH (h:Habitat {name: $habitat})
                            MERGE (a)-[:vitDans]->(h)
                        """, {'animal_name': animal_name, 'habitat': habitat.name})
                
                # Statut de conservation
                if hasattr(animal, 'aStatutConservation'):
                    for statut in animal.aStatutConservation:
                        session.run("""
                            MATCH (a:Animal {nom: $animal_name})
                            MATCH (s:StatutConservation {name: $statut})
                            MERGE (a)-[:aStatutConservation]->(s)
                        """, {'animal_name': animal_name, 'statut': statut.name})
                
                # Localisation
                if hasattr(animal, 'setrouveA'):
                    for localite in animal.setrouveA:
                        session.run("""
                            MATCH (a:Animal {nom: $animal_name})
                            MATCH (l:LocaliteGeo {name: $localite})
                            MERGE (a)-[:setrouveA]->(l)
                        """, {'animal_name': animal_name, 'localite': localite.name})
                
                # Affichage des propriétés
                print(f"Animal créé: {animal_name}")
                if properties['nom_commun']:
                    print(f"  - Nom commun: {properties['nom_commun']}")
                if properties['nom_scientifique']:
                    print(f"  - Nom scientifique: {properties['nom_scientifique']}")
                if properties['nom_local']:
                    print(f"  - Nom local: {properties['nom_local']}")
                if properties['taille']:
                    print(f"  - Taille: {properties['taille']}")
                if properties['poids']:
                    print(f"  - Poids: {properties['poids']}")
                if properties['description']:
                    print(f"  - Description: {properties['description']}")
                print("Importation terminée avec succès")

    except Exception as e:
        print(f"Erreur lors de l'importation: {e}")
        raise

if __name__ == "__main__":
    # Supprimer les données existantes
    clear_database()
    
    # Créer les contraintes
    create_constraints()
    
    # Importer les données
    import_ontology()