from owlready2 import get_ontology, IRIS, onto_path
from neo4j import GraphDatabase
import os
from typing import Dict, List
import logging

# Configuration du logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class OntologyImporter:
    def __init__(self, ontology_file: str, neo4j_uri: str, neo4j_auth: tuple):
        self.ontology_file = ontology_file
        self.neo4j_uri = neo4j_uri
        self.neo4j_auth = neo4j_auth
        self.driver = None
        
    def setup_neo4j_driver(self):
        """Initialise la connexion Neo4j."""
        try:
            self.driver = GraphDatabase.driver(
                self.neo4j_uri,
                auth=self.neo4j_auth
            )
            logger.info("Connexion Neo4j établie avec succès")
        except Exception as e:
            logger.error(f"Erreur lors de la connexion Neo4j: {str(e)}")
            raise

    def create_constraints(self, session):
        """Crée les contraintes nécessaires dans Neo4j."""
        constraints = [
            "CREATE CONSTRAINT IF NOT EXISTS ON (a:Animal) ASSERT a.nom IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS ON (t:Type) ASSERT t.name IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS ON (p:Property) ASSERT p.name IS UNIQUE"
        ]
        
        for constraint in constraints:
            try:
                session.run(constraint)
            except Exception as e:
                logger.warning(f"Erreur lors de la création de la contrainte: {str(e)}")

    def import_classes(self, ontology, session):
        """Importe les classes de l'ontologie dans Neo4j."""
        logger.info("Importation des classes en cours...")
        
        for cls in ontology.classes():
            if cls.name:
                try:
                    session.run("""
                        MERGE (t:Type {name: $name})
                        ON CREATE SET 
                            t.label = $name,
                            t.iri = $iri
                    """, 
                        name=cls.name,
                        iri=str(cls.iri)
                    )
                except Exception as e:
                    logger.error(f"Erreur lors de l'importation de la classe {cls.name}: {str(e)}")

    def import_individuals(self, ontology, session):
        """Importe les individus et leurs relations dans Neo4j."""
        logger.info("Importation des individus en cours...")
        
        for indiv in ontology.individuals():
            try:
                # Créer l'individu
                session.run("""
                    MERGE (n:Animal {nom: $nom})
                    ON CREATE SET 
                        n.iri = $iri,
                        n.types = $types
                """, 
                    nom=indiv.name,
                    iri=str(indiv.iri),
                    types=[c.name for c in indiv.is_a]
                )

                # Créer les relations avec les types
                for type_name in [c.name for c in indiv.is_a]:
                    session.run("""
                        MATCH (n:Animal {nom: $nom})
                        MATCH (t:Type {name: $type})
                        MERGE (n)-[:IS_A]->(t)
                    """, nom=indiv.name, type=type_name)

                # Gérer les propriétés et relations
                for prop in indiv.get_properties():
                    values = prop[indiv]
                    
                    # Propriétés de données (littérales)
                    if all(isinstance(v, (str, int, float)) for v in values):
                        for value in values:
                            session.run("""
                                MATCH (n:Animal {nom: $nom})
                                MERGE (n)-[:HAS_PROPERTY {name: $prop_name}]->
                                (:PropertyValue {value: $value})
                            """, 
                                nom=indiv.name,
                                prop_name=prop.name,
                                value=value
                            )
                    
                    # Propriétés d'objets (relations)
                    elif all(hasattr(v, 'name') for v in values):
                        for target in values:
                            if hasattr(target, 'name'):  # Vérifie si c'est un individu
                                session.run("""
                                    MATCH (n:Animal {nom: $nom})
                                    MATCH (t:Animal {nom: $target})
                                    MERGE (n)-[:RELATION {type: $prop_name}]->(t)
                                """, 
                                    nom=indiv.name,
                                    target=target.name,
                                    prop_name=prop.name
                                )
            except Exception as e:
                logger.error(f"Erreur lors de l'importation de l'individu {indiv.name}: {str(e)}")

    def import_ontology(self):
        """Fonction principale pour l'importation de l'ontologie."""
        try:
            # Ajouter le chemin de l'ontologie
            onto_path.append(os.path.dirname(self.ontology_file))
            
            # Charger l'ontologie
            logger.info(f"Chargement de l'ontologie depuis {self.ontology_file}")
            ontology = get_ontology(self.ontology_file).load()
            
            # Initialiser la connexion Neo4j
            self.setup_neo4j_driver()
            
            with self.driver.session() as session:
                # Créer les contraintes
                self.create_constraints(session)
                
                # Importer les classes
                self.import_classes(ontology, session)
                
                # Importer les individus et leurs relations
                self.import_individuals(ontology, session)
                
            logger.info("Importation terminée avec succès")
            
        except Exception as e:
            logger.error(f"Erreur lors de l'importation: {str(e)}")
            raise
        finally:
            if self.driver:
                self.driver.close()

def main():
    # Configuration de l'importation
    NEO4J_URI = "bolt://localhost:7687"
    NEO4J_AUTH = ("neo4j", "ontology_faune_bf_new")
    ONTOLOGY_FILE = "C:/Users/korog/Desktop/TP_ontologie/faune_bf/api/nouveay.owx"  # Le chemin complet sera construit automatiquement
    
    # Créer une instance de l'importeur
    importer = OntologyImporter(
        ontology_file=ONTOLOGY_FILE,
        neo4j_uri=NEO4J_URI,
        neo4j_auth=NEO4J_AUTH
    )
    
    # Lancer l'importation
    importer.import_ontology()

if __name__ == "__main__":
    main()
