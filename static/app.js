let isRunning = false;
let volumeDone = 0;
let isEditingRate = false; 
let ignoreHardware = false; 
let presets = [];

async function chargerPresetsDuServeur() {
    try {
        const res = await fetch('/get_presets');
        presets = await res.json();
        renderPresets();
    } catch (e) { console.error(e); }
}

function renderPresets() {
    const grid = document.getElementById('presetGrid');
    grid.innerHTML = '';
    presets.forEach((p, index) => {
        const div = document.createElement('div');
        div.className = 'preset-item';
        div.onclick = () => applyPreset(p.name, p.rate, p.total);
        div.innerHTML = `
            <span class="delete-preset" onclick="deletePreset(event, ${index})">×</span>
            <span class="preset-name">${p.name}</span>
            <span class="preset-info">${p.rate}mL/h | ${p.total}mL</span>
        `;
        grid.appendChild(div);
    });
}

function togglePresetForm() {
    const f = document.getElementById('presetForm');
    f.style.display = f.style.display === 'block' ? 'none' : 'block';
}

async function saveNewPreset() {
    const name = document.getElementById('newName').value;
    const rate = document.getElementById('newRate').value;
    const total = document.getElementById('newVol').value;

    if (name && rate && total) {
        presets.push({ name, rate: parseInt(rate), total: parseInt(total) });
        try {
            const res = await fetch('/save_presets', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(presets)
            });
            if (res.ok) {
                renderPresets();
                togglePresetForm();
            }
        } catch (e) {}

        document.getElementById('newName').value = '';
        document.getElementById('newRate').value = '';
        document.getElementById('newVol').value = '';
    }
}

function applyPreset(name, rate, total) {
    document.getElementById('rateInput').value = rate;
    document.getElementById('totalInput').value = total;
    isEditingRate = false; 
    updateUI(total);
}

async function publierDebit(donnees) {
    try {
        await fetch("/publier_debit", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(donnees)
        });
    } catch (e) {}
}

async function lireDebit() {
    try {
        const res = await fetch("/debit");
        const data = await res.json();
        
        const debitReel = Number(data.valeur) || 0; 
        const total = parseFloat(document.getElementById('totalInput').value) || 500;

        // 1. AFFICHER LE KEYPAD
        if (data.volumeCible && data.volumeCible > 0) {
            document.getElementById('totalInput').value = data.volumeCible;
            updateUI(data.volumeCible);
        }
        if (!isEditingRate && data.debitCible && data.debitCible > 0) {
            document.getElementById('rateInput').value = data.debitCible;
        }

        // 2. AFFICHER LA VITESSE DE LA POMPE
        if (isRunning) {
            document.getElementById('currentRateDisplay').innerHTML = `${debitReel}<span style="font-size:1rem; color:var(--text-muted)"> mL/h</span>`;
            if (volumeDone < total && debitReel > 0) {
                volumeDone += (debitReel / 3600) * 2; 
            } else if (volumeDone >= total) {
                stopPump();
            }
        } else {
            document.getElementById('currentRateDisplay').innerHTML = `0<span style="font-size:1rem; color:var(--text-muted)"> mL/h</span>`;
        }

        // 3. SYNCHRONISER LE BOUTON PHYSIQUE
        if (!ignoreHardware) {
            if (data.statut === "stop" && isRunning) {
                isRunning = false;
                document.getElementById('statusBadge').textContent = "STOPPÉ";
                document.getElementById('statusBadge').classList.remove('active');
            } 
            else if (data.statut === "start" && !isRunning) {
                isRunning = true;
                document.getElementById('statusBadge').textContent = "EN COURS";
                document.getElementById('statusBadge').classList.add('active');
            }
        }
    } catch (e) {}
}

function startPump() {
    if (isRunning) return;
    ignoreHardware = true;
    setTimeout(() => { ignoreHardware = false; }, 3000);
    
    const rate = parseFloat(document.getElementById('rateInput').value);
    const total = parseFloat(document.getElementById('totalInput').value);

    if (rate > 0) {
        isRunning = true;
        isEditingRate = false;
        document.getElementById('statusBadge').textContent = "EN COURS";
        document.getElementById('statusBadge').classList.add('active');
        document.getElementById('currentRateDisplay').innerHTML = `${rate}<span style="font-size:1rem; color:var(--text-muted)"> mL/h</span>`;
        publierDebit({ debit: rate, volume_total: total, statut: "start" });
    }
}

function stopPump() {
    ignoreHardware = true;
    setTimeout(() => { ignoreHardware = false; }, 3000);
    isRunning = false;
    publierDebit({ debit: 0, statut: "stop" });
    document.getElementById('statusBadge').textContent = "STOPPÉ";
    document.getElementById('statusBadge').classList.remove('active');
}

function updateUI(total) {
    const percent = Math.min((volumeDone / total) * 100, 100);
    document.getElementById('progressBar').style.width = percent + "%";
    document.getElementById('percentText').textContent = Math.round(percent) + "%";
    document.getElementById('progressText').textContent = `${Math.round(volumeDone)} / ${total} mL`;
}

function reset() {
    volumeDone = 0;
    updateUI(document.getElementById('totalInput').value);
}

function init() {
    chargerPresetsDuServeur(); 
    setInterval(lireDebit, 2000); 
}

init();