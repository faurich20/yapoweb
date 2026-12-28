// Manejo de Tabs
const tabContacts = document.getElementById('tab-contacts');
const tabPending = document.getElementById('tab-pending');
const searchSection = document.getElementById('search-section');
const contentContacts = document.getElementById('content-contacts');
const contentPending = document.getElementById('content-pending');

// Nuevos elementos para búsqueda
const searchInput = document.getElementById('search-input');
const newContactOption = document.getElementById('new-contact-option');
const noResultsMsg = document.getElementById('no-results-msg');
const newNumberDisplay = document.getElementById('new-number-display');
const modalErrorMsg = document.getElementById('modal-error-msg');

// Variables para edición
let editingContactId = null;
let isEditMode = false;
const modalTitle = document.querySelector('.modal-content h3');

// --- GESTIÓN SEGURA DE QR PENDIENTE (solo válido si viene del flujo actual de /qr-scanner) ---
const PENDING_QR_STORAGE_KEY = 'pending_qr_data';
const ACTIVE_QR_TOKEN = new URLSearchParams(window.location.search).get('qr_token');

function getPendingQRPayload() {
    if (!ACTIVE_QR_TOKEN) return null;
    try {
        const raw = sessionStorage.getItem(PENDING_QR_STORAGE_KEY);
        if (!raw) return null;
        const parsed = JSON.parse(raw);
        if (parsed && parsed.token === ACTIVE_QR_TOKEN && parsed.payload) {
            return parsed.payload;
        }
    } catch (e) {
        console.error('Error leyendo QR pendiente:', e);
    }
    return null;
}

function clearPendingQRPayload() {
    sessionStorage.removeItem(PENDING_QR_STORAGE_KEY);
    localStorage.removeItem('pending_qr_payload');
    if (window.location.search.includes('qr_token=')) {
        const url = new URL(window.location.href);
        url.searchParams.delete('qr_token');
        window.history.replaceState({}, '', url.pathname + url.search);
    }
}

// Al entrar a /yapear sin un qr_token válido (ej. flujo normal), descartar cualquier QR residual
if (!getPendingQRPayload()) {
    sessionStorage.removeItem(PENDING_QR_STORAGE_KEY);
    localStorage.removeItem('pending_qr_payload');
}

function switchTab(tabName) {
    if (tabName === 'contacts') {
        tabContacts.classList.add('active');
        tabPending.classList.remove('active');
        searchSection.style.display = 'block';
        contentContacts.style.display = 'block';
        contentPending.style.display = 'none';
        filtrarContactos();
    } else {
        tabContacts.classList.remove('active');
        tabPending.classList.add('active');
        searchSection.style.display = 'none';
        contentContacts.style.display = 'none';
        newContactOption.style.display = 'none';
        noResultsMsg.style.display = 'none';
        contentPending.style.display = 'flex';
    }
}

searchInput.addEventListener('input', filtrarContactos);

function filtrarContactos() {
    if (!tabContacts.classList.contains('active')) return;

    const query = searchInput.value.trim().toLowerCase();
    const cleanQuery = query.replace(/\s+/g, '');
    const isNineDigits = /^\d{9}$/.test(cleanQuery);

    const contactItems = document.querySelectorAll('.contact-item');
    let visibleCount = 0;
    let exactMatchFound = false;

    contactItems.forEach(item => {
        const nameEl = item.querySelector('.contact-name');
        const phoneEl = item.querySelector('.contact-phone');

        if (nameEl && phoneEl) {
            const name = nameEl.textContent.toLowerCase();
            const phone = phoneEl.textContent.replace(/\s+/g, '');

            if (name.includes(query) || phone.includes(cleanQuery)) {
                item.style.display = 'flex';
                visibleCount++;
                if (phone === cleanQuery) exactMatchFound = true;
            } else {
                item.style.display = 'none';
            }
        }
    });

    if (isNineDigits && !exactMatchFound) {
        newContactOption.style.display = 'block';
        const formattedNumber = cleanQuery.replace(/(\d{3})(\d{3})(\d{3})/, '$1 $2 $3');
        newNumberDisplay.textContent = formattedNumber;
    } else {
        newContactOption.style.display = 'none';
    }

    if (visibleCount === 0 && newContactOption.style.display === 'none' && query !== '') {
        noResultsMsg.style.display = 'block';
    } else {
        noResultsMsg.style.display = 'none';
    }
}

function seleccionarNuevoNumero() {
    const number = newNumberDisplay.textContent.replace(/\s+/g, '');
    alert(`Funcionalidad para yapear al nuevo número ${number} en desarrollo.`);
}

// --- MODAL LOGIC & DESTINOS ---
const modalGuardar = document.getElementById('modal-guardar');
const inputModalNombre = document.getElementById('modal-nombre');
const inputModalCelular = document.getElementById('modal-celular');
const inputModalDestino = document.getElementById('modal-destino');

function cargarDestinosGuardados() {
    if (!inputModalDestino) return;
    
    let customDestinos = [];
    let deletedDestinos = [];
    try {
        customDestinos = JSON.parse(localStorage.getItem('custom_destinos')) || [];
        deletedDestinos = JSON.parse(localStorage.getItem('deleted_destinos')) || [];
    } catch (e) {
        customDestinos = [];
        deletedDestinos = [];
    }

    // Eliminar del select cualquier destino que haya sido eliminado previamente
    Array.from(inputModalDestino.options).forEach(opt => {
        if (deletedDestinos.includes(opt.value)) {
            opt.remove();
        }
    });

    const existingValues = Array.from(inputModalDestino.options).map(opt => opt.value);
    const optionNuevo = inputModalDestino.querySelector('option[value="+nuevo"]');

    customDestinos.forEach(dest => {
        if (dest && !existingValues.includes(dest) && !deletedDestinos.includes(dest)) {
            const opt = document.createElement('option');
            opt.value = dest;
            opt.textContent = dest;
            if (optionNuevo) {
                inputModalDestino.insertBefore(opt, optionNuevo);
            } else {
                inputModalDestino.appendChild(opt);
            }
        }
    });

    toggleDestinoButtons(inputModalDestino.value);
}

function toggleDestinoButtons(val) {
    const btnEdit = document.getElementById('btn-edit-destino');
    const btnDelete = document.getElementById('btn-delete-destino');
    if (val === '+nuevo') {
        if (btnEdit) btnEdit.style.display = 'none';
        if (btnDelete) btnDelete.style.display = 'none';
    } else {
        if (btnEdit) btnEdit.style.display = 'inline-block';
        if (btnDelete) btnDelete.style.display = 'inline-block';
    }
}

function checkNuevoDestino(val) {
    const containerNuevo = document.getElementById('nuevo-destino-container');
    const containerEdit = document.getElementById('editar-destino-container');
    const inputNuevo = document.getElementById('nuevo-destino-input');
    
    toggleDestinoButtons(val);

    if (val === '+nuevo') {
        if (containerEdit) containerEdit.style.display = 'none';
        if (containerNuevo) containerNuevo.style.display = 'flex';
        if (inputNuevo) {
            inputNuevo.value = '';
            inputNuevo.focus();
        }
    } else {
        if (containerNuevo) containerNuevo.style.display = 'none';
        if (containerEdit) containerEdit.style.display = 'none';
    }
}

function abrirEditarDestino() {
    if (!inputModalDestino) return;
    const currentVal = inputModalDestino.value;
    if (!currentVal || currentVal === '+nuevo') return;

    const containerNuevo = document.getElementById('nuevo-destino-container');
    const containerEdit = document.getElementById('editar-destino-container');
    const inputEdit = document.getElementById('editar-destino-input');

    if (containerNuevo) containerNuevo.style.display = 'none';
    if (containerEdit) containerEdit.style.display = 'flex';
    if (inputEdit) {
        inputEdit.value = currentVal;
        inputEdit.focus();
    }
}

function cancelarEditarDestino() {
    const containerEdit = document.getElementById('editar-destino-container');
    if (containerEdit) containerEdit.style.display = 'none';
}

function guardarEditarDestino() {
    if (!inputModalDestino) return;
    const oldDestino = inputModalDestino.value;
    const inputEdit = document.getElementById('editar-destino-input');
    const newDestino = inputEdit ? inputEdit.value.trim() : '';

    if (!newDestino) {
        mostrarError("Por favor ingresa un nombre para el destino");
        return;
    }
    if (newDestino === '+nuevo') {
        mostrarError("Nombre de destino no válido");
        return;
    }
    if (newDestino === oldDestino) {
        cancelarEditarDestino();
        return;
    }

    // Actualizar option en el select
    const selectedOpt = Array.from(inputModalDestino.options).find(opt => opt.value === oldDestino);
    if (selectedOpt) {
        selectedOpt.value = newDestino;
        selectedOpt.textContent = newDestino;
    }

    // Actualizar localStorage
    try {
        let customDestinos = JSON.parse(localStorage.getItem('custom_destinos')) || [];
        const index = customDestinos.indexOf(oldDestino);
        if (index !== -1) {
            customDestinos[index] = newDestino;
        } else {
            customDestinos.push(newDestino);
        }
        localStorage.setItem('custom_destinos', JSON.stringify(customDestinos));
    } catch (e) {
        console.error(e);
    }

    // Actualizar en backend (contactos asignados)
    fetch('/api/destinos/editar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ old_destino: oldDestino, new_destino: newDestino })
    })
    .then(res => res.json())
    .then(data => {
        if (!data.success) {
            console.error("Error al actualizar contactos en backend:", data.message);
        }
    })
    .catch(err => console.error(err));

    inputModalDestino.value = newDestino;
    cancelarEditarDestino();
    toggleDestinoButtons(newDestino);
}

function eliminarDestinoSeleccionado() {
    if (!inputModalDestino) return;
    const targetDestino = inputModalDestino.value;
    if (!targetDestino || targetDestino === '+nuevo') return;

    if (!confirm(`¿Estás seguro de eliminar el destino "${targetDestino}"? Los contactos con este destino pasarán a "Yape".`)) {
        return;
    }

    // Eliminar option del select
    const selectedOpt = Array.from(inputModalDestino.options).find(opt => opt.value === targetDestino);
    if (selectedOpt) {
        selectedOpt.remove();
    }

    // Actualizar localStorage
    try {
        let customDestinos = JSON.parse(localStorage.getItem('custom_destinos')) || [];
        customDestinos = customDestinos.filter(d => d !== targetDestino);
        localStorage.setItem('custom_destinos', JSON.stringify(customDestinos));

        let deletedDestinos = JSON.parse(localStorage.getItem('deleted_destinos')) || [];
        if (!deletedDestinos.includes(targetDestino)) {
            deletedDestinos.push(targetDestino);
            localStorage.setItem('deleted_destinos', JSON.stringify(deletedDestinos));
        }
    } catch (e) {
        console.error(e);
    }

    // Notificar al backend
    fetch('/api/destinos/eliminar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ destino: targetDestino })
    })
    .then(res => res.json())
    .then(data => {
        if (!data.success) {
            console.error("Error al eliminar destino en backend:", data.message);
        }
    })
    .catch(err => console.error(err));

    inputModalDestino.value = 'Yape';
    checkNuevoDestino('Yape');
}

function guardarNuevoDestino() {
    const input = document.getElementById('nuevo-destino-input');
    const container = document.getElementById('nuevo-destino-container');
    if (!input || !inputModalDestino) return;

    let nuevoNombre = input.value.trim();
    if (!nuevoNombre) {
        mostrarError("Por favor ingresa el nombre del nuevo destino");
        input.focus();
        return;
    }

    if (nuevoNombre === '+nuevo') {
        mostrarError("Nombre de destino no válido");
        return;
    }

    // Ocultar mensaje de error anterior
    if (modalErrorMsg) {
        modalErrorMsg.style.display = 'none';
        modalErrorMsg.textContent = '';
    }

    // Verificar si ya existe en las opciones
    let existingOpt = Array.from(inputModalDestino.options).find(
        opt => opt.value.toLowerCase() === nuevoNombre.toLowerCase()
    );

    if (existingOpt) {
        nuevoNombre = existingOpt.value;
    } else {
        const newOpt = document.createElement('option');
        newOpt.value = nuevoNombre;
        newOpt.textContent = nuevoNombre;

        const optionNuevo = inputModalDestino.querySelector('option[value="+nuevo"]');
        if (optionNuevo) {
            inputModalDestino.insertBefore(newOpt, optionNuevo);
        } else {
            inputModalDestino.appendChild(newOpt);
        }

        // Guardar en localStorage
        try {
            let customDestinos = JSON.parse(localStorage.getItem('custom_destinos')) || [];
            if (!customDestinos.includes(nuevoNombre)) {
                customDestinos.push(nuevoNombre);
                localStorage.setItem('custom_destinos', JSON.stringify(customDestinos));
            }
            // Si estuvo marcado como eliminado anteriormente, quitarlo de deleted_destinos
            let deletedDestinos = JSON.parse(localStorage.getItem('deleted_destinos')) || [];
            deletedDestinos = deletedDestinos.filter(d => d !== nuevoNombre);
            localStorage.setItem('deleted_destinos', JSON.stringify(deletedDestinos));
        } catch (e) {
            console.error(e);
        }
    }

    // Seleccionar automáticamente el nuevo destino ingresado
    inputModalDestino.value = nuevoNombre;
    if (container) container.style.display = 'none';
    input.value = '';
    toggleDestinoButtons(nuevoNombre);
}

function abrirModalGuardar(event) {
    event.stopPropagation();

    // Modo CREAR
    isEditMode = false;
    editingContactId = null;
    if (modalTitle) modalTitle.textContent = "Guardar Contacto";

    cargarDestinosGuardados();

    const number = newNumberDisplay.textContent.replace(/\s+/g, '');
    inputModalCelular.value = number;
    inputModalCelular.readOnly = true;
    inputModalNombre.value = '';
    
    if (inputModalDestino) {
        inputModalDestino.value = 'Yape';
    }

    const container = document.getElementById('nuevo-destino-container');
    if (container) container.style.display = 'none';

    const btnDelete = document.getElementById('btn-delete-contact');
    if (btnDelete) btnDelete.style.display = 'none';

    const qrHint = document.getElementById('modal-qr-hint');
    if (qrHint) {
        qrHint.style.display = getPendingQRPayload() ? 'flex' : 'none';
    }

    if (modalErrorMsg) {
        modalErrorMsg.style.display = 'none';
        modalErrorMsg.textContent = '';
    }

    modalGuardar.style.display = 'flex';
    inputModalNombre.focus();
}

function abrirModalEditar(event, element) {
    event.stopPropagation();

    // Leer datos del dataset
    const id = element.dataset.id;
    const nombre = element.dataset.nombre;
    const celular = element.dataset.celular;
    const destino = element.dataset.destino;

    // Modo EDITAR
    isEditMode = true;
    editingContactId = id;
    if (modalTitle) modalTitle.textContent = "Editar Contacto";

    cargarDestinosGuardados();

    inputModalNombre.value = nombre;
    inputModalCelular.value = celular;
    inputModalCelular.readOnly = false; // Editable
    
    if (inputModalDestino) {
        // Asegurar que si el contacto tiene un destino custom este exista en las opciones
        if (destino) {
            const exists = Array.from(inputModalDestino.options).some(opt => opt.value === destino);
            if (!exists) {
                const opt = document.createElement('option');
                opt.value = destino;
                opt.textContent = destino;
                const optionNuevo = inputModalDestino.querySelector('option[value="+nuevo"]');
                if (optionNuevo) {
                    inputModalDestino.insertBefore(opt, optionNuevo);
                } else {
                    inputModalDestino.appendChild(opt);
                }
            }
            inputModalDestino.value = destino;
        } else {
            inputModalDestino.value = 'Yape';
        }
    }

    const container = document.getElementById('nuevo-destino-container');
    if (container) container.style.display = 'none';

    const btnDelete = document.getElementById('btn-delete-contact');
    if (btnDelete) btnDelete.style.display = 'inline-block';

    const qrHint = document.getElementById('modal-qr-hint');
    if (qrHint) qrHint.style.display = 'none';

    if (modalErrorMsg) {
        modalErrorMsg.style.display = 'none';
        modalErrorMsg.textContent = '';
    }

    modalGuardar.style.display = 'flex';
    inputModalNombre.focus();
}

function eliminarContacto() {
    if (!editingContactId) return;

    if (!confirm("¿Estás seguro de que deseas eliminar este contacto y todos sus yapeos asociados?")) {
        return;
    }

    fetch('/api/contactos/eliminar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: editingContactId })
    })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                alert("Contacto y yapeos eliminados correctamente.");
                cerrarModalGuardar();
                window.location.reload();
            } else {
                mostrarError(data.message || "Error al eliminar el contacto.");
            }
        })
        .catch(error => {
            console.error('Error:', error);
            mostrarError("Error de conexión");
        });
}

function cerrarModalGuardar() {
    const container = document.getElementById('nuevo-destino-container');
    if (container) container.style.display = 'none';
    const containerEdit = document.getElementById('editar-destino-container');
    if (containerEdit) containerEdit.style.display = 'none';
    modalGuardar.style.display = 'none';
}

function formatearNombreContacto(nombreRaw) {
    const raw = String(nombreRaw || '').trim();
    if (/^[A-Z][a-z]* [A-Z][a-zA-Z ]{0,2}\*$/.test(raw)) {
        return raw;
    }
    const partes = raw
        .normalize('NFD')
        .replace(/[\u0300-\u036f]/g, '')
        .split(/\s+/)
        .map(p => p.replace(/[^a-zA-Z]/g, ''))
        .filter(Boolean);
    if (partes.length === 0) return '';
    const capitalizar = (p) => p.charAt(0).toUpperCase() + p.slice(1).toLowerCase();
    const partesCap = partes.map(capitalizar);
    const nombre1 = partesCap[0];
    if (partesCap.length === 1) return nombre1;
    const resto = partesCap.slice(1).join(' ');
    return `${nombre1} ${resto.slice(0, 3)}*`;
}

function guardarContacto() {
    let nombres = inputModalNombre.value.trim();
    const celular = inputModalCelular.value.trim();
    let destino = inputModalDestino ? inputModalDestino.value : 'Yape';

    if (destino === '+nuevo') {
        const inputNuevo = document.getElementById('nuevo-destino-input');
        const valNuevo = inputNuevo ? inputNuevo.value.trim() : '';
        if (valNuevo) {
            guardarNuevoDestino();
            destino = inputModalDestino.value;
        } else {
            mostrarError("Por favor guarda el nuevo destino o selecciona uno existente");
            return;
        }
    }

    if (!nombres) {
        mostrarError("Por favor ingresa un nombre");
        return;
    }

    if (!isEditMode && destino === 'Yape') {
        nombres = formatearNombreContacto(nombres);
        if (!nombres) {
            mostrarError("Por favor ingresa un nombre válido");
            return;
        }
    }

    const url = isEditMode ? '/api/contactos/editar' : '/api/contactos/agregar';
    const body = { nombres: nombres, num_celular: celular, destino: destino };
    const pendingQR = !isEditMode ? getPendingQRPayload() : null;

    if (isEditMode) {
        body.id = editingContactId;
    } else if (pendingQR) {
        body.qr_payload = pendingQR;
    }

    fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
    })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                if (!isEditMode && pendingQR) {
                    clearPendingQRPayload();
                }
                alert(isEditMode ? "Contacto actualizado" : "Contacto guardado");
                cerrarModalGuardar();
                if (!isEditMode) {
                    window.location.href = data.id ? `/yapear/monto/${data.id}` : '/yapear/monto/';
                } else {
                    window.location.reload();
                }
            } else {
                mostrarError(data.message);
            }
        })
        .catch(error => {
            console.error('Error:', error);
            mostrarError("Error de conexión");
        });
}

function mostrarError(msg) {
    if (modalErrorMsg) {
        modalErrorMsg.textContent = msg;
        modalErrorMsg.style.display = 'block';
    } else {
        alert(msg);
    }
}

document.addEventListener('DOMContentLoaded', () => {
    cargarDestinosGuardados();
    const nuevoDestinoInput = document.getElementById('nuevo-destino-input');
    if (nuevoDestinoInput) {
        nuevoDestinoInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                guardarNuevoDestino();
            }
        });
    }
    const editarDestinoInput = document.getElementById('editar-destino-input');
    if (editarDestinoInput) {
        editarDestinoInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                e.preventDefault();
                guardarEditarDestino();
            }
        });
    }
});
