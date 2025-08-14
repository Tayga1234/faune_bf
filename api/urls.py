from django.urls import path
from .views import *

urlpatterns = [
    path('', home, name='home'),
    path('animaux/', animals, name='animaux'),
    path('about/', about, name='about'),
    path('detail/<str:animal_name>/', AnimalDetailAPI.as_view(), name='detail'),
    
    
    # API endpoints
    
    
    # path('api/animals/', AnimalsWithFamiliesAPIView.as_view(), name='api_animals'),
    # path('api/families/', FamiliesAPIView.as_view(), name='api_families'),
    # path('api/types/', TypesAPIView.as_view(), name='api_types'),
    
    #path('mammiferes/', MammiferesAPIView.as_view()),
    #path('test-neo4j/', TestNeo4jConnection.as_view()),
    # path('animals/', AnimalsAPIView.as_view(), name='animals'),
    # path('animal-classe/', AnimalTypesAPIView.as_view(), name='animal-types'),
    # path('animal/<str:nom>/relations/', AnimalRelationsAPIView.as_view(), name='animal-relations'),
    path('relations-graph/', relations_graph, name='relations-graph'),
    
    # Nouveaux endpoints
    #path('api/animals-rest/', AnimalsRestAPI.as_view(), name='animals_rest'),
    path('api/classes/', ClassesAPI.as_view(), name='classes'),
    path('api/families/', FamiliesAPI.as_view(), name='families'),
    path('api/animals/', AnimalsAPI.as_view(), name='animals'),
   

    #path('api/animal/<str:animal_name>/relations/', get_animal_relations, name='animal_relations'),

    path('api/animal/<str:animal_name>/', AnimalDetailAPI.as_view(), name='animal_detail_api'),
    
]
