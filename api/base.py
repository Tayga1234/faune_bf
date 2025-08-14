from neo4j import GraphDatabase
from owlready2 import get_ontology, onto_path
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

def create_constraints():
    """Crée les contraintes nécessaires dans Neo4j"""
    try:
        with get_driver().session() as session:
            # Créer les contraintes pour chaque label
            labels = ['Animal', 'Type', 'Famille', 'RegimeAlimentaire', 
                     'Habitat', 'StatutConservation', 'LocaliteGeo']
            
            for label in labels:
                session.run(f"""
                    CREATE CONSTRAINT IF NOT EXISTS 
                    FOR (n:{label}) REQUIRE n.name IS UNIQUE
                """)
            
            print("Contraintes créées avec succès")
    except Exception as e:
        print(f"Erreur lors de la création des contraintes: {e}")

def import_classes_and_subclasses(onto):
    """Importe les classes et leurs sous-classes"""
    try:
        with get_driver().session() as session:
            # Créer la classe de base Animal si elle n'existe pas déjà
            session.run("""
                MERGE (a:Type {
                    name: 'Animal',
                    label: 'Animal',
                    description: 'Classe de base pour tous les animaux'
                })
            """)
            
            # Créer la classe Famille si elle n'existe pas déjà
            session.run("""
                MERGE (f:Famille {
                    name: 'Famille',
                    label: 'Famille',
                    description: 'Classe de base pour les familles'
                })
            """)
            
            # Créer les autres classes et leurs sous-classes
            print("Importation des classes et sous-classes...")
            
            # Dictionnaire pour stocker les classes déjà créées
            created_classes = {}
            
            # Fonction récursive pour créer les classes et leurs sous-classes
            def create_class_hierarchy(cls, parent_name=None):
                if cls.name in created_classes:
                    return
                
                class_name = cls.name.replace(' ', '_').replace('-', '_')
                
                # Vérifier si la classe existe déjà
                result = session.run("""
                    MATCH (t:Type {name: $name})
                    RETURN t
                """, {'name': class_name})
                
                if not result.single():
                    properties = {
                        'name': class_name,
                        'label': cls.label.first() if cls.label else class_name,
                        'description': cls.comment.first() if cls.comment else ''
                    }
                    
                    # Créer la classe
                    session.run("""
                        MERGE (t:Type {
                            name: $name,
                            label: $label,
                            description: $description
                        })
                    """, properties)
                    print(f"Classe créée: {class_name}")
                else:
                    print(f"Classe existante: {class_name}")
                
                created_classes[cls.name] = class_name
                
                # Créer la relation IS_A avec le parent si existant
                if parent_name:
                    session.run("""
                        MATCH (parent:Type {name: $parent_name})
                        MATCH (child:Type {name: $child_name})
                        MERGE (child)-[:IS_A]->(parent)
                    """, {
                        'parent_name': parent_name,
                        'child_name': class_name
                    })
                
                # Créer les sous-classes récursivement
                for subcls in cls.subclasses():
                    create_class_hierarchy(subcls, class_name)
            
            # Commencer avec la classe de base Animal
            create_class_hierarchy(onto.Animal)
            
            # Créer les familles uniquement à partir de l'ontologie
            print("Création des familles à partir de l'ontologie...")
            families = set()  # Pour éviter les doublons
            
            # Parcourir toutes les classes de l'ontologie
            for cls in onto.classes():
                # Vérifier si la classe représente une famille
                if cls.name.endswith('Famille'):
                    family_name = cls.name.replace(' ', '_').replace('-', '_')
                    
                    # Vérifier si la famille existe déjà
                    if family_name in families:
                        print(f"Famille déjà existante: {family_name}")
                        continue
                    
                    families.add(family_name)
                    
                    result = session.run("""
                        MATCH (f:Famille {name: $name})
                        RETURN f
                    """, {'name': family_name})
                    
                    if not result.single():
                        properties = {
                            'name': family_name,
                            'label': cls.label.first() if cls.label else cls.name,
                            'description': cls.comment.first() if cls.comment else f'Famille {cls.name}'
                        }
                        
                        # Créer la famille comme un nœud Famille
                        session.run("""
                            MERGE (f:Famille {
                                name: $name,
                                label: $label,
                                description: $description
                            })
                        """, properties)
                        print(f"Famille créée à partir de l'ontologie: {family_name}")
                        
                        # Créer la relation avec la classe parente (Animal)
                        session.run("""
                            MATCH (t:Type {name: 'Animal'})
                            MATCH (f:Famille {name: $famille_name})
                            MERGE (t)-[:APPARTIENT_A]->(f)
                        """, {
                            'famille_name': family_name
                        })
            
            print("Classes et sous-classes créées avec succès")
            
    except Exception as e:
        print(f"Erreur lors de l'importation des classes: {e}")
        raise
    
    
def create_famille_type_relations(session, ontology):
    """Créer les relations entre familles et types"""
    try:
        # Créer les relations entre les types et leurs familles
        for class_ in ontology.classes():
            if hasattr(class_, "famille"):
                for famille in class_.famille:
                    print(f"Création de la relation entre {class_.name} et {famille.name}")
                    
                    # Créer la relation entre le type et la famille
                    session.run("""
                        MATCH (t:Type {name: $type_name})
                        MATCH (f:Famille {name: $famille_name})
                        CREATE (t)-[:APPARTIENT_A]->(f)
                    """, {
                        "type_name": str(class_),
                        "famille_name": str(famille)
                    })
                    
                    # Créer la relation pour tous les individus de ce type
                    session.run("""
                        MATCH (a:Animal)-[:IS_A]->(t:Type {name: $type_name})
                        MATCH (f:Famille {name: $famille_name})
                        CREATE (a)-[:APPARTIENT_A]->(f)
                    """, {
                        "type_name": str(class_),
                        "famille_name": str(famille)
                    })
    except Exception as e:
        print(f"Erreur lors de la création des relations famille: {e}")
        raise
    
def import_object_properties(onto):
    """Importe les propriétés objet et leurs relations"""
    try:
        with get_driver().session() as session:
            print("Importation des propriétés objet...")
            
            for prop in onto.properties():
                if prop.is_a[0].name == 'ObjectProperty':
                    prop_name = prop.name.replace(' ', '_').replace('-', '_')
                    
                    # Créer la propriété
                    session.run("""
                        MERGE (p:ObjectProperty {
                            name: $name,
                            label: $label,
                            description: $description
                        })
                    """, {
                        'name': prop_name,
                        'label': prop.label.first() if prop.label else prop_name,
                        'description': prop.comment.first() if prop.comment else ''
                    })
                    
                    # Créer les relations entre les propriétés et leurs domaines/ranges
                    if hasattr(prop, 'domain'):
                        for domain in prop.domain:
                            if domain.name != 'Thing':
                                session.run("""
                                    MATCH (p:ObjectProperty {name: $prop_name})
                                    MATCH (d:Type {name: $domain_name})
                                    MERGE (p)-[:HAS_DOMAIN]->(d)
                                """, {
                                    'prop_name': prop_name,
                                    'domain_name': domain.name.replace(' ', '_').replace('-', '_')
                                })
                    
                    if hasattr(prop, 'range'):
                        for range_ in prop.range:
                            if range_.name != 'Thing':
                                session.run("""
                                    MATCH (p:ObjectProperty {name: $prop_name})
                                    MATCH (r:Type {name: $range_name})
                                    MERGE (p)-[:HAS_RANGE]->(r)
                                """, {
                                    'prop_name': prop_name,
                                    'range_name': range_.name.replace(' ', '_').replace('-', '_')
                                })
                    
                    print(f"Propriété objet créée: {prop_name}")
            
            print("Propriétés objet importées avec succès")
            
    except Exception as e:
        print(f"Erreur lors de l'importation des propriétés objet: {e}")
        raise

def import_individuals_and_relations(onto):
    """Importe les individus et leurs relations avec les propriétés de données"""
    try:
        with get_driver().session() as session:
            print("Importation des individus et relations...")
            
            # Dictionnaire pour stocker les individus créés
            created_individuals = {}
            
            def create_individual(indiv):
                if indiv.name in created_individuals:
                    return
                
                indiv_name = indiv.name.replace(' ', '_').replace('-', '_')
                indiv_type = 'Animal' if isinstance(indiv, onto.Animal) else 'Type'
                
                # Vérifier si l'individu existe déjà
                result = session.run("""
                    MATCH (i:Type {name: $name})
                    RETURN i
                """, {'name': indiv_name})
                
                if result.single():
                    print(f"Individu déjà existant: {indiv_name}")
                    return
                
                # Récupérer les propriétés de données
                data_properties = {}
                for prop in onto.properties():
                    if prop.is_a[0].name == 'DatatypeProperty':
                        prop_name = prop.name
                        value = getattr(indiv, prop.name, None)
                        if value is not None:
                            data_properties[prop_name] = value
                
                properties = {
                    'name': indiv_name,
                    'label': indiv.label.first() if indiv.label else indiv_name,
                    'description': indiv.comment.first() if indiv.comment else '',
                    **data_properties
                }
                
                # Construire la liste des propriétés à inclure
                properties_str = []
                for key in properties:
                    if key not in ['name', 'label', 'description']:
                        properties_str.append(f"{key}: ${key}")
                properties_str = ', '.join(properties_str)
                
                # Créer l'individu
                session.run(f"""
                    MERGE (i:{indiv_type} {{
                        name: $name,
                        label: $label,
                        description: $description,
                        {properties_str}
                    }})
                """, properties)
                
                # Créer les relations IS_A
                for parent in indiv.is_a:
                    if type(parent) == type(onto.Animal):
                        parent_name = parent.name.replace(' ', '_').replace('-', '_')
                        session.run("""
                            MATCH (parent:Type {name: $parent_name})
                            MATCH (child:Type {name: $child_name})
                            MERGE (child)-[:IS_A]->(parent)
                        """, {
                            'parent_name': parent_name,
                            'child_name': indiv_name
                        })
                
                # Créer les relations objet
                for obj_prop in onto.properties():
                    if obj_prop.is_a[0].name == 'ObjectProperty':
                        prop_name = obj_prop.name
                        for target in getattr(indiv, prop_name, []):
                            if target:
                                target_name = target.name.replace(' ', '_').replace('-', '_')
                                query = f"""
                                    MATCH (source:Type {{name: $source_name}})
                                    MATCH (target:Type {{name: $target_name}})
                                    MERGE (source)-[:{prop_name}]->(target)
                                """
                                
                                session.run(query, {
                                    'source_name': indiv_name,
                                    'target_name': target_name
                                })
                
                # Créer les relations avec les familles
                for type_ in indiv.is_a:
                    if str(type_).endswith("Famille"):
                        print(f"Création de la relation avec la famille: {type_.name}")
                        
                        # Créer la relation entre l'individu et sa famille
                        session.run("""
                            MATCH (a:Animal {name: $animal_name})
                            MATCH (f:Famille {name: $famille_name})
                            MERGE (a)-[:appartientAFamille]->(f)
                        """, {
                            'animal_name': indiv_name,
                            'famille_name': str(type_)
                        })
                
                created_individuals[indiv.name] = indiv_name
                print(f"Individu créé: {indiv_name}")
                
                # Créer les relations de type IS_A
                for parent in indiv.is_a:
                    if parent.name != 'Thing':
                        parent_name = parent.name.replace(' ', '_').replace('-', '_')
                        
                        query = f"""
                            MATCH (i:{indiv_type} {{name: $indiv_name}})
                            MATCH (p:Type {{name: $parent_name}})
                            MERGE (i)-[:IS_A]->(p)
                        """
                        
                        session.run(query, {
                            'indiv_name': indiv_name,
                            'parent_name': parent_name
                        })
                
                print(f"Relations créées pour: {indiv_name}")
            
            # Importer tous les individus
            print("Importation des individus...")
            for indiv in onto.individuals():
                create_individual(indiv)
            
            print("Importation des individus terminée avec succès")
            
    except Exception as e:
        print(f"Erreur lors de l'importation des individus: {e}")
        raise

def main():
    """Fonction principale pour l'importation"""
    try:
        # Supprimer les données existantes
        clear_database()
        
        # Créer les contraintes
        create_constraints()
        
        # Obtenir le chemin du fichier OWL
        current_dir = os.path.dirname(os.path.abspath(__file__))
        onto_path = os.path.join(current_dir, 'nouveau.owx')
        
        # Charger l'ontologie
        onto = get_ontology(f"file://{onto_path}").load()
        
        # Importer les classes et sous-classes
        import_classes_and_subclasses(onto)
        
        # Importer les propriétés objet
        import_object_properties(onto)
        
        # Importer les individus et leurs relations
        import_individuals_and_relations(onto)
        
        print("Importation complète terminée avec succès")
        
    except Exception as e:
        print(f"Erreur lors de l'importation: {e}")
        raise

if __name__ == "__main__":
    main()