function displayAnimals(animals) {
    const container = document.getElementById('resultsContainer');
    container.innerHTML = `
        <h4 class="mb-4">Résultats</h4>
        <div class="row">
            ${animals.map(animal => `
                <div class="col-md-6 mb-4">
                    <div class="card animal-card">
                        <div class="card-body">
                            <h5 class="card-title">${animal.nom}</h5>
                            <div class="mb-3">
                                ${animal.types.map(type => `
                                    <span class="badge bg-secondary">${type}</span>
                                `).join(' ')}
                            </div>
                            <button class="btn btn-primary btn-sm" onclick="showRelations('${animal.nom}')">
                                <i class="fas fa-link"></i> Relations
                            </button>
                        </div>
                    </div>
                </div>
            `).join('')}
        </div>
    `;
}

function showRelations(animalName) {
    fetch(`/api/animal/${animalName}/relations/`)
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                const relations = data.data;
                const modal = new bootstrap.Modal(document.getElementById('relationsModal'));
                
                // Mettre à jour le contenu de la modal
                document.getElementById('relationsModalTitle').textContent = `Relations de ${animalName}`;
                document.getElementById('relationsModalBody').innerHTML = `
                    <div class="relations-list">
                        ${relations.map(relation => `
                            <div class="relation-item">
                                <div class="d-flex justify-content-between align-items-center">
                                    <div>
                                        <i class="fas fa-arrow-right text-primary"></i>
                                        <span class="relation-type text-primary">${relation.relation}</span>
                                    </div>
                                    <div>
                                        <span class="badge bg-info">${relation.target}</span>
                                    </div>
                                </div>
                            </div>
                        `).join('')}
                    </div>
                `;
                
                // Afficher la modal
                modal.show();
            }
        })
        .catch(error => console.error('Error:', error));
}

// Ajouter le HTML de la modal
document.body.innerHTML += `
    <div class="modal fade" id="relationsModal" tabindex="-1">
        <div class="modal-dialog">
            <div class="modal-content">
                <div class="modal-header">
                    <h5 class="modal-title" id="relationsModalTitle"></h5>
                    <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                </div>
                <div class="modal-body" id="relationsModalBody">
                    <!-- Chargé dynamiquement -->
                </div>
            </div>
        </div>
    </div>
`;

function initSearch() {
    const searchInput = document.getElementById('searchInput');
    searchInput.addEventListener('input', function(e) {
        const searchTerm = e.target.value.toLowerCase();
        updateAnimalsList(null, searchTerm);
    });
}

function initFilters() {
    // Gérer le clic sur les boutons de type
    const typeButtons = document.querySelectorAll('.type-filter');
    typeButtons.forEach(button => {
        button.addEventListener('click', function() {
            // Désactiver le bouton actif précédent
            const activeButton = document.querySelector('.type-filter.active');
            if (activeButton) {
                activeButton.classList.remove('active');
            }
            
            // Activer le nouveau bouton
            this.classList.add('active');
            
            // Mettre à jour la liste des animaux
            updateAnimalsList(this.dataset.type);
        });
    });
}

function updateAnimalsList(type = null, search = '') {
    const params = new URLSearchParams();
    if (type) params.append('type', type);
    if (search) params.append('search', search);
    
    fetch(`/api/filtered-animals/?${params.toString()}`)
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                const animalsList = document.getElementById('animalsList');
                animalsList.innerHTML = data.data.map(animal => `
                    <div class="animal-item">
                        <div class="animal-name">${animal.nom}</div>
                        <div class="animal-types">
                            ${animal.types.map(type => `
                                <span class="badge bg-secondary">${type}</span>
                            `).join(' ')}
                        </div>
                        <button class="btn btn-sm btn-primary mt-2" 
                                onclick="showAnimalDetails('${animal.nom}')">
                            <i class="fas fa-info-circle"></i> Détails
                        </button>
                    </div>
                `).join('');
            }
        })
        .catch(error => {
            showError('Une erreur est survenue lors du chargement des animaux.');
        });
}

function showAnimalDetails(animalName) {
    const modal = new bootstrap.Modal(document.getElementById('animalDetailsModal'));
    const modalTitle = document.getElementById('animalDetailsTitle');
    const modalBody = document.getElementById('animalDetailsBody');
    
    modalTitle.textContent = animalName;
    
    // Charger les détails de l'animal
    fetch(`/api/animal/${animalName}/details/`)
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                const animal = data.data;
                modalBody.innerHTML = `
                    <div class="relations-container">
                        <h6 class="mb-3">Types</h6>
                        <div class="mb-4">
                            ${animal.types.map(type => `
                                <span class="badge bg-secondary">${type}</span>
                            `).join(' ')}
                        </div>
                        
                        <h6 class="mb-3">Relations</h6>
                        <div>
                            ${animal.relations.map(relation => `
                                <div class="relation">
                                    <span class="relation-type">${relation.type}</span>
                                    <span class="relation-target">${relation.target}</span>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                `;
                modal.show();
            }
        })
        .catch(error => {
            showError('Une erreur est survenue lors du chargement des détails.');
        });
}

function showError(message) {
    const errorDiv = document.getElementById('errorDiv');
    if (!errorDiv) {
        const container = document.querySelector('.container');
        const errorDiv = document.createElement('div');
        errorDiv.id = 'errorDiv';
        errorDiv.className = 'error-message';
        container.insertBefore(errorDiv, container.firstChild);
    }
    errorDiv.textContent = message;
}

function showSuccess(message) {
    const successDiv = document.getElementById('successDiv');
    if (!successDiv) {
        const container = document.querySelector('.container');
        const successDiv = document.createElement('div');
        successDiv.id = 'successDiv';
        successDiv.className = 'success-message';
        container.insertBefore(successDiv, container.firstChild);
    }
    successDiv.textContent = message;
    setTimeout(() => {
        successDiv.remove();
    }, 3000);
}

// Ajouter le HTML de la modal
document.body.innerHTML += `
    <div class="modal fade" id="animalDetailsModal" tabindex="-1">
        <div class="modal-dialog modal-lg">
            <div class="modal-content">
                <div class="modal-header">
                    <h5 class="modal-title" id="animalDetailsTitle"></h5>
                    <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                </div>
                <div class="modal-body" id="animalDetailsBody">
                    <!-- Chargé dynamiquement -->
                </div>
            </div>
        </div>
    </div>
`;