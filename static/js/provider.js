guardAuth('student');

let stands = [];

function initUserHeader() {
  const s = store.get('student') || {};
  $('nav-user-email').textContent = s.full_name
    ? `${s.full_name} (${s.mnit_email})`
    : (s.mnit_email || 'student@mnit.ac.in');
}

function toggleAddModal(open) {
  $('add-cycle-modal').classList.toggle('hidden', !open);
}

function buildStandOptions(selectedId = null) {
  return stands.map(s => {
    const free = Math.max(0, s.max_capacity - s.current_inventory);
    const isSelected = selectedId && Number(selectedId) === Number(s.stand_id) ? 'selected' : '';
    return `<option value="${s.stand_id}" ${free === 0 ? 'disabled' : ''} ${isSelected}>
      ${esc(s.location_name)} (${free} free slots)
    </option>`;
  }).join('');
}

async function loadStands() {
  const res = await api('/api/stands', 'GET', null, true);
  if (!res.ok) return;

  stands = res.data || [];
  const optionsHtml = buildStandOptions();
  $('ob-stand').innerHTML = optionsHtml;
  $('hub-stand').innerHTML = optionsHtml;
}

function getStandName(standId) {
  const found = stands.find(s => s.stand_id === standId);
  return found ? found.location_name : `Stand #${standId}`;
}

async function loadProviderData() {
  const [cyclesRes, ridesRes] = await Promise.all([
    api('/api/provider/cycles', 'GET', null, true),
    api('/api/provider/rides', 'GET', null, true)
  ]);
  if (!cyclesRes.ok) return;

  const cycles = cyclesRes.data.cycles || [];
  const earnings = Number(cyclesRes.data.total_earnings || 0);
  const isProvider = Boolean(store.get('isProvider')) || cycles.length > 0;

  if (isProvider) store.set('isProvider', true);

  $('onboarding-section').classList.toggle('hidden', isProvider);
  $('hub-section').classList.toggle('hidden', !isProvider);

  if (!isProvider) return;

  const rentedCount = cycles.filter(c => c.status === 'In_Transit').length;
  const availCount = cycles.filter(c => c.status === 'Available').length;
  const ownerUseCount = cycles.filter(c => c.status === 'Owner_Use').length;

  $('kpi-earnings').textContent = `₹${earnings.toFixed(2)}`;
  $('kpi-total').textContent = cycles.length;
  $('kpi-status').textContent = `${rentedCount} On Ride`;
  $('kpi-avail-foot').textContent = `${availCount} Available • ${ownerUseCount} Personal Use`;

  if (cycles.length === 0) {
    $('cycles-list').innerHTML = `
      <div class="empty-box">
        You currently have 0 active cycles listed. Click <strong>+ List Another Cycle</strong> above to park a cycle at any MNIT stand.
      </div>`;
  } else {
    $('cycles-list').innerHTML = cycles.map(c => {
      const title = c.model_name ? esc(c.model_name) : `Peer Cycle #${c.cycle_id}`;
      const tagBadge = c.frame_tag ? `<span class="tag-code">${esc(c.frame_tag)}</span>` : '';
      const isAvail = c.status === 'Available';
      const isMaint = c.status === 'Maintenance';
      const isOwnerUse = c.status === 'Owner_Use';

      // Remember last stand so re-listing defaults to the same stand
      if (c.stand_id) store.set(`lastStand_${c.cycle_id}`, c.stand_id);
      const lastStandId = store.get(`lastStand_${c.cycle_id}`);

      let locationText = 'Currently rented out by a student';
      if (isAvail) locationText = `Parked at <strong>${esc(getStandName(c.stand_id))}</strong> (Open for rent)`;
      if (isMaint) locationText = `Docked at <strong>${esc(getStandName(c.stand_id))}</strong> (Maintenance required)`;
      if (isOwnerUse) locationText = `With you (Personal Use &mdash; hidden from renters)`;

      const statusLabels = {
        Available: 'Available',
        In_Transit: 'Rented (In Transit)',
        Maintenance: 'Maintenance',
        Owner_Use: 'Personal Use'
      };

      const dmgHtml = isMaint && c.damage_note
        ? `<div class="dmg-banner">Reported issue: ${esc(c.damage_note)}</div>`
        : '';

      const relistBar = isOwnerUse
        ? `<div class="relist-bar">
             <select id="relist-stand-${c.cycle_id}" class="relist-select">
               ${buildStandOptions(lastStandId)}
             </select>
             <button class="btn-repair" type="button" onclick="handleMakeAvailable(${c.cycle_id})">
               Park &amp; Enable Rent
             </button>
           </div>`
        : '';

      const pauseBtn = isAvail
        ? `<button class="btn-pause-rent" type="button" onclick="handlePauseForPersonalUse(${c.cycle_id})" title="Pause renting so you can ride your own cycle">
             Ride My Cycle
           </button>`
        : '';

      const repairBtn = isMaint
        ? `<button class="btn-repair" type="button" onclick="handleMarkRepaired(${c.cycle_id})">Mark Repaired</button>`
        : '';

      return `
        <div class="cycle-item">
          <div class="cycle-main">
            <h4>Cycle #${c.cycle_id} &mdash; ${title} ${tagBadge}</h4>
            <div class="cycle-sub">${locationText}</div>
            ${dmgHtml}
            ${relistBar}
          </div>

          <div class="cycle-actions">
            <span class="state-pill ${esc(c.status)}">${statusLabels[c.status] || esc(c.status)}</span>
            ${pauseBtn}
            ${repairBtn}
            <button
              class="btn-dereg"
              type="button"
              onclick="handleDeregister(${c.cycle_id})"
              ${c.status === 'In_Transit' ? 'disabled title="Cannot deregister while cycle is on an active ride"' : ''}
            >
              Deregister
            </button>
          </div>
        </div>
      `;
    }).join('');
  }

  // Render Cycle Ride & Earnings Log
  const rides = (ridesRes.ok && ridesRes.data.rides) ? ridesRes.data.rides : [];
  if (rides.length === 0) {
    $('provider-rides-list').innerHTML = '<div class="empty-box">No rides recorded on your cycles yet.</div>';
    return;
  }

  $('provider-rides-list').innerHTML = rides.map(r => {
    const when = r.start_time ? new Date(r.start_time).toLocaleString() : '';
    const payout = r.status === 'Ongoing' ? 'In Progress' : `+₹${Number(r.provider_share).toFixed(2)}`;
    const dmgHtml = r.damage_reported
      ? `<div class="dmg-banner">Damage reported: ${esc(r.damage_note || 'Yes')}</div>`
      : '';
    return `
      <div class="cycle-item">
        <div class="cycle-main">
          <h4>Cycle #${r.cycle_id}${r.model_name ? ' &mdash; ' + esc(r.model_name) : ''}</h4>
          <div class="cycle-sub">${esc(r.pickup_stand)} &rarr; ${esc(r.dropoff_stand)} &bull; ${esc(when)}</div>
          ${dmgHtml}
        </div>
        <div class="cycle-actions">
          <span class="state-pill ${r.status === 'Ongoing' ? 'In_Transit' : 'Available'}">${payout}</span>
        </div>
      </div>
    `;
  }).join('');
}

async function handlePauseForPersonalUse(cycleId) {
  const res = await api(`/api/provider/cycles/${cycleId}/status`, 'PATCH', { status: 'Owner_Use' });
  if (res.ok) {
    await loadStands();
    await loadProviderData();
  }
}

async function handleMakeAvailable(cycleId) {
  const selectEl = $(`relist-stand-${cycleId}`);
  const standId = selectEl ? Number(selectEl.value) : null;
  if (!standId) return toast('Select a stand with open slots first.', true);

  const res = await api(`/api/provider/cycles/${cycleId}/status`, 'PATCH', {
    status: 'Available',
    stand_id: standId
  });
  if (res.ok) {
    await loadStands();
    await loadProviderData();
  }
}

async function handleRegisterCycle(e, source) {
  e.preventDefault();
  const isOnboard = source === 'onboard';
  const standId = Number($(isOnboard ? 'ob-stand' : 'hub-stand').value);
  const model = $(isOnboard ? 'ob-model' : 'hub-model').value.trim();
  const frame = $(isOnboard ? 'ob-frame' : 'hub-frame').value.trim();
  const btn = $(isOnboard ? 'btn-onboard-submit' : 'btn-hub-submit');

  if (!standId) return toast('Please select a valid campus stand.', true);

  const originalText = btn.textContent;
  btn.disabled = true;
  btn.textContent = 'Registering Cycle...';

  const res = await api('/api/provider/cycles', 'POST', {
    stand_id: standId,
    model_name: model,
    frame_tag: frame
  });
  btn.disabled = false;
  btn.textContent = originalText;

  if (res.ok) {
    store.set('isProvider', true);
    $(isOnboard ? 'ob-model' : 'hub-model').value = '';
    $(isOnboard ? 'ob-frame' : 'hub-frame').value = '';
    if (!isOnboard) toggleAddModal(false);
    await loadStands();
    await loadProviderData();
  }
}

async function handleMarkRepaired(cycleId) {
  const res = await api(`/api/provider/cycles/${cycleId}/repair`, 'PATCH');
  if (res.ok) {
    await loadProviderData();
  }
}

async function handleDeregister(cycleId) {
  const res = await api(`/api/provider/cycles/${cycleId}`, 'DELETE');
  if (res.ok) {
    await loadStands();
    await loadProviderData();
  }
}

async function handleLogout() {
  await api('/api/auth/logout', 'POST', null, true);
  localStorage.clear();
  window.location.replace('/');
}

(async function bootProviderPage() {
  initUserHeader();
  await loadStands();
  await loadProviderData();
})();