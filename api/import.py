from neo4j import GraphDatabase
import os
import owlready2
from owlready2 import get_ontology
from typing import Dict, List
import logging

# Configuration du logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def clean_label(label):
    """Nettoie un label pour qu'il soit compatible avec Neo4j"""
    # Remplacer les points par des underscores
    label = label.replace(".", "_")
    # Supprimer les préfixes de l'ontologie
    if label.startswith("fauneBF_owx_"):
        label = label.replace("fauneBF_owx_", "")
    # Remplacer les caractères spéciaux par des underscores
    label = ''.join(c if c.isalnum() else '_' for c in label)
    return label

def create_schema(session):
    """Créer le schéma de base de données"""
    logger.info("Création du schéma de base de données...")
    
    # Supprimer toutes les données existantes
    session.run("""
        MATCH (n) DETACH DELETE n
    """)
    
    # Supprimer les contraintes existantes
    result = session.run("SHOW CONSTRAINTS")
    for record in result:
        try:
            session.run(f"DROP CONSTRAINT {record['name']}")
        except Exception as e:
            logger.error(f"Erreur lors de la suppression de la contrainte {record['name']}: {str(e)}")
    
    # Créer les contraintes pour les nœuds
    constraints = [
        "CREATE CONSTRAINT FOR (n:Animal) REQUIRE n.nomScientifique IS UNIQUE",
        "CREATE CONSTRAINT FOR (n:Famille) REQUIRE n.name IS UNIQUE",
        "CREATE CONSTRAINT FOR (n:Type) REQUIRE n.name IS UNIQUE",
        "CREATE CONSTRAINT FOR (n:Habitat) REQUIRE n.name IS UNIQUE",
        "CREATE CONSTRAINT FOR (n:ZoneEcologique) REQUIRE n.name IS UNIQUE",
        "CREATE CONSTRAINT FOR (n:AireProtegee) REQUIRE n.name IS UNIQUE",
        "CREATE CONSTRAINT FOR (n:LocaliteGeo) REQUIRE n.name IS UNIQUE",
        "CREATE CONSTRAINT FOR (n:RegimeAlimentaire) REQUIRE n.name IS UNIQUE"
    ]
    
    # Créer les contraintes
    for constraint in constraints:
        try:
            session.run(constraint)
        except Exception as e:
            logger.error(f"Erreur lors de la création de la contrainte: {str(e)}")

def import_ontology_structure(session, ontology):
    """Importer la structure de l'ontologie"""
    logger.info("Import de la structure de l'ontologie...")
    
    # Créer les classes principales
    main_classes = {
        "Animal": "Animal",
        "Famille": "Famille",
        "Type": "Type",
        "Habitat": "Habitat",
        "ZoneEcologique": "ZoneEcologique",
        "AireProtegee": "AireProtegee",
        "LocaliteGeo": "LocaliteGeo",
        "RegimeAlimentaire": "RegimeAlimentaire"
    }
    
    # Créer les classes principales
    for class_name, label in main_classes.items():
        try:
            session.run("""
                MERGE (c:Class {
                    name: $name,
                    label: $label
                })
            """, {
                "name": class_name,
                "label": label
            })
        except Exception as e:
            logger.error(f"Erreur lors de la création de la classe {class_name}: {str(e)}")
    
    # Créer la hiérarchie des classes
    for class_ in ontology.classes():
        try:
            # Créer la classe
            session.run("""
                MERGE (c:Class {
                    name: $name,
                    label: $label
                })
            """, {
                "name": str(class_),
                "label": str(class_)
            })
            
            # Créer les relations IS_A
            for parent in class_.is_a:
                if isinstance(parent, owlready2.ThingClass):
                    session.run("""
                        MATCH (parent:Class {name: $parent_name})
                        MATCH (child:Class {name: $child_name})
                        MERGE (child)-[:IS_A]->(parent)
                    """, {
                        "parent_name": str(parent),
                        "child_name": str(class_)
                    })
        except Exception as e:
            logger.error(f"Erreur lors de la création de la classe {class_}: {str(e)}")

def import_properties_and_relations(session, ontology):
    """Importer les propriétés et relations"""
    logger.info("Import des propriétés et relations...")
    
    # Propriétés de données
    data_properties = {
        "nom": ("Animal", "string"),
        "nomScientifique": ("Animal", "string"),
        "nom_commun": ("Animal", "string"),
        "taille": ("Animal", "decimal"),
        "poids": ("Animal", "decimal"),
        "description": ("Animal", "string"),
        "nomLocal": ("LocaliteGeo", "string"),
        "latitude": ("LocaliteGeo", "decimal"),
        "longitude": ("LocaliteGeo", "decimal"),
        "superficie": ("LocaliteGeo", "decimal")
    }
    
    # Créer les propriétés de données
    for prop_name, (domain, range_) in data_properties.items():
        try:
            session.run("""
                MERGE (p:DataProperty {
                    name: $name,
                    domain: $domain,
                    range: $range
                })
            """, {
                "name": prop_name,
                "domain": domain,
                "range": range_
            })
        except Exception as e:
            logger.error(f"Erreur lors de la création de la propriété {prop_name}: {str(e)}")
    
    # Propriétés d'objets (relations)
    object_properties = {
        "appartientAFamille": ("Animal", "Famille"),
        "setrouveA": ("Animal", "LocaliteGeo"),
        "vitDans": ("Animal", "Habitat"),
        "aRegime": ("Animal", "RegimeAlimentaire"),
        "contient": ("Habitat", "ZoneEcologique"),
        "seTrouveDans": ("ZoneEcologique", "AireProtegee")
    }
    
    # Créer les propriétés d'objets
    for prop_name, (domain, range_) in object_properties.items():
        try:
            session.run("""
                MERGE (p:ObjectProperty {
                    name: $name,
                    domain: $domain,
                    range: $range
                })
            """, {
                "name": prop_name,
                "domain": domain,
                "range": range_
            })
        except Exception as e:
            logger.error(f"Erreur lors de la création de la propriété d'objet {prop_name}: {str(e)}")

def import_individuals(session, ontology):
    """Importer les individus et leurs relations"""
    logger.info("Import des individus et relations...")
    
    def serialize_property(value):
        """Sérialise une valeur pour être compatible avec Neo4j"""
        try:
            # Types de base supportés par Neo4j
            if value is None:
                return None
            elif isinstance(value, (str, int, float, bool)):
                return value
            elif isinstance(value, (list, tuple)):
                # Convertir les listes en chaînes de caractères
                # Utiliser str() pour gérer les objets OWL
                return str(value)
            elif isinstance(value, owlready2.Thing):
                return str(value)
            elif isinstance(value, (dict, set)):
                # Convertir les dictionnaires et sets en chaînes
                return str(value)
            else:
                # Pour tout autre type, essayer de convertir en chaîne
                try:
                    value_str = str(value)
                    # Nettoyer la chaîne pour éviter les problèmes
                    value_str = value_str.replace("'", "\\'")
                    value_str = value_str.replace("\n", "\\n")
                    value_str = value_str.replace("\r", "\\r")
                    value_str = value_str.replace("\t", "\\t")
                    return value_str
                except:
                    logger.error(f"Impossible de sérialiser la valeur: {str(value)}")
                    return None
        except Exception as e:
            logger.error(f"Erreur lors de la sérialisation: {str(e)}")
            return None

    def create_node_properties(properties):
        """Crée la chaîne de propriétés pour la requête Cypher en excluant les nulles"""
        props = []
        for key, value in properties.items():
            if value is not None:
                # Gérer les types de données spécifiques
                if isinstance(value, (str, list, tuple, dict, set)):
                    # Pour les chaînes et collections, utiliser des guillemets simples
                    props.append(f"{key}: '" + str(value).replace("'", "\\'") + "'")
                elif isinstance(value, bool):
                    # Pour les booléens, utiliser true/false
                    props.append(f"{key}: {'true' if value else 'false'}")
                else:
                    # Pour les nombres, utiliser directement la valeur
                    props.append(f"{key}: {value}")
        return "{" + ", ".join(props) + "}" if props else "{}"

    # Créer les individus
    for indiv in ontology.individuals():
        try:
            # Déterminer la classe de l'individu et nettoyer le label
            class_name = str(indiv.is_a[0]) if indiv.is_a else "Animal"
            class_name = clean_label(class_name)
            
            properties = {
                "nom": str(indiv),
                "nomScientifique": indiv.nomScientifique,
                "nom_commun": indiv.nom_commun,
                "taille": indiv.taille,
                "poids": indiv.poids,
                "description": indiv.description
            }
            
            # Construire la chaîne de propriétés
            props_str = create_node_properties(properties)
            
            # Créer l'individu avec uniquement les propriétés non nulles
            cypher_query = f"""
                MERGE (a:{class_name} {props_str})
            """
            session.run(cypher_query)
            
            # Créer les relations
            for prop in indiv.get_properties():
                values = prop[indiv]
                
                if all(isinstance(v, owlready2.Thing) for v in values):
                    for target in values:
                        # Nettoyer le label de la classe cible
                        target_class = str(target.is_a[0]) if target.is_a else "Animal"
                        target_class = clean_label(target_class)
                        
                        # Nettoyer le nom de la relation
                        relation = clean_label(prop.name)
                        
                        session.run(f"""
                            MATCH (a:{class_name} {{nom: $source}})
                            MATCH (t:{target_class} {{nom: $target}})
                            MERGE (a)-[:{relation}]->(t)
                        """, {
                            "source": str(indiv),
                            "target": str(target)
                        })
        except Exception as e:
            logger.error(f"Erreur lors de la création de l'individu {str(indiv)}: {str(e)}")

def import_ontology():
    """Fonction principale d'import"""
    logger.info("Début de l'import de l'ontologie...")
    
    # Configuration Neo4j
    NEO4J_URI = "bolt://localhost:7687"
    NEO4J_USER = "neo4j"
    NEO4J_PASSWORD = "ontology_faune_bf_new"
    
    try:
        # Connexion à Neo4j
        driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
        
        with driver.session() as session:
            # Créer le schéma
            create_schema(session)
            
            # Charger l'ontologie
            logger.info("Chargement de l'ontologie...")
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            owx_file = os.path.join(base_dir, "api", "fauneBF.owx")
            
            # Remplacer les \\ par / pour Neo4j
            owx_file = owx_file.replace("\\", "/")
            
            ontology = get_ontology(owx_file).load()
            
            # Importer la structure
            import_ontology_structure(session, ontology)
            
            # Importer les propriétés et relations
            import_properties_and_relations(session, ontology)
            
            # Importer les individus
            import_individuals(session, ontology)
            
            logger.info("Import terminé avec succès!")
            
    except Exception as e:
        logger.error(f"Erreur lors de l'import: {str(e)}")
    finally:
        if driver:
            driver.close()

if __name__ == "__main__":
    import_ontology()