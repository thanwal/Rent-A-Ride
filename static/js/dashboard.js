guardAuth('student');

let map, markers = [], stands = [], selectedStandId = null, rideTimerId = null;

function initMap() {
  if (typeof L === 'undefined') {
    toast('Map library failed to load. Check static/leaflet/leaflet.js.', true);
    return;
  }
  map = L.map('map', { zoomControl: false }).setView([26.8628, 75.8106], 16);

  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap contributors'
  }).addTo(map);

  L.control.zoom({ position: 'bottomleft' }).addTo(map);
}

async function loadStands() {
  const res = await api('/api/stands', 'GET', null, true);
  if (!res.ok) return;

  stands = res.data || [];
  markers.forEach(m => m.remove());
  markers = [];

  stands.forEach(stand => {
    const hasCycles = stand.current_inventory > 0;
    const icon = L.divIcon({
      className: '',
      iconSize: [38, 38],
      iconAnchor: [19, 38],
      html: `<div class="stand-pin ${hasCycles ? 'available' : 'empty'}"><span>${stand.current_inventory}</span></div>`
    });

    const marker = L.marker([stand.lat, stand.lng], { icon }).addTo(map);
    marker.bindTooltip(`${esc(stand.location_name)} (${stand.current_inventory}/${stand.max_capacity})`, {
      direction: 'top',
      offset: [0, -34]
    });
    marker.on('click', () => openStandDrawer(stand.stand_id));
    markers.push(marker);
  });

  const currentDropoff = $('dropoff-select').value;
  $('dropoff-select').innerHTML = stands
    .map(s => `<option value="${s.stand_id}">${esc(s.location_name)}</option>`)
    .join('');
  if (currentDropoff) $('dropoff-select').value = currentDropoff;

  if (selectedStandId !== null && $('stand-drawer').classList.contains('open')) {
    openStandDrawer(selectedStandId);
  }
}

async function openStandDrawer(standId) {
  selectedStandId = standId;
  const stand = stands.find(s => s.stand_id === standId);
  if (!stand) return;

  $('drawer-stand-id').textContent = `Stand #${stand.stand_id}`;
  $('drawer-stand-name').textContent = stand.location_name;
  $('drawer-stand-cap').textContent = `${stand.current_inventory} of ${stand.max_capacity} total slots occupied`;
  $('drawer-cycles').innerHTML = '<div class="empty-state">Loading available cycles...</div>';
  $('stand-drawer').classList.add('open');

  const res = await api(`/api/stands/${standId}/cycles`, 'GET', null, true);
  if (!res.ok) return;

  const cycles = res.data || [];
  const activeRental = store.get('activeRental');

  if (cycles.length === 0) {
    $('drawer-cycles').innerHTML = `
      <div class="empty-state">
        No available cycles at <strong>${esc(stand.location_name)}</strong> right now.<br>
        Try another green pin on the map.
      </div>`;
    return;
  }

  $('drawer-cycles').innerHTML = cycles.map(c => {
    const isCampus = c.owner_id === null || c.owner_id === undefined;
    const title = c.model_name ? `${esc(c.model_name)} (#${c.cycle_id})` : `Cycle #${c.cycle_id}`;
    const sub = isCampus
      ? 'MNIT Institute Fleet'
      : `Lent by Student #${c.owner_id}${c.frame_tag ? ' • Tag ' + esc(c.frame_tag) : ''}`;
    return `
      <div class="cycle-card">
        <div class="cycle-info">
          <h4>${title}</h4>
          <p>${sub}</p>
          <span class="badge-type ${isCampus ? 'badge-campus' : 'badge-peer'}">
            ${isCampus ? 'Campus Cycle' : 'Peer Cycle'}
          </span>
        </div>
        <button
          class="rent-btn"
          type="button"
          onclick="handleRentCycle(${stand.stand_id}, ${c.cycle_id})"
          ${activeRental ? 'disabled title="Finish your current ride first"' : ''}
        >
          Rent Cycle
        </button>
      </div>
    `;
  }).join('');
}

function closeStandDrawer() {
  $('stand-drawer').classList.remove('open');
  selectedStandId = null;
}

/* ---------- Active Ride Sync, Live Fare (₹20 1st hr, ₹10/hr after) & Damage Report ---------- */
async function syncActiveRideFromServer() {
  const res = await api('/api/rentals/active', 'GET', null, true);
  if (!res.ok) return;

  if (res.data.active_rental) {
    store.set('activeRental', res.data.active_rental);
  } else {
    store.del('activeRental');
  }
  renderActiveRide();
}

function computeLiveFare(elapsedSeconds) {
  const hours = Math.max(0, elapsedSeconds / 3600);
  if (hours <= 1.0) return 20.0;
  return 20.0 + ((hours - 1.0) * 10.0);
}

async function handleRentCycle(standId, cycleId) {
  const res = await api('/api/rentals/rent', 'POST', { stand_id: standId, cycle_id: cycleId });
  if (res.ok) {
    store.set('activeRental', {
      transaction_id: res.data.transaction_id,
      cycle_id: res.data.cycle_id ?? cycleId,
      pickup_stand: res.data.pickup_stand ?? standId,
      start_time: res.data.start_time || new Date().toISOString()
    });
    closeStandDrawer();
    renderActiveRide();
    loadStands();
  }
}

function renderActiveRide() {
  clearInterval(rideTimerId);
  const rental = store.get('activeRental');
  if (!rental) {
    $('active-ride-dock').classList.add('hidden');
    $('damage-check').checked = false;
    $('damage-note').value = '';
    $('damage-note').classList.add('hidden');
    return;
  }

  $('active-ride-dock').classList.remove('hidden');
  $('ride-cycle-id').textContent = rental.cycle_id;

  const raw = String(rental.start_time);
  const startMs = Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(raw) ? raw : raw + 'Z') || Date.now();

  const updateClock = () => {
    const diff = Math.max(0, Math.floor((Date.now() - startMs) / 1000));
    const hrs = String(Math.floor(diff / 3600)).padStart(2, '0');
    const mins = String(Math.floor((diff % 3600) / 60)).padStart(2, '0');
    const secs = String(diff % 60).padStart(2, '0');
    $('ride-timer').textContent = `${hrs}:${mins}:${secs}`;
    $('ride-fare-live').textContent = `₹${computeLiveFare(diff).toFixed(2)}`;
  };

  updateClock();
  rideTimerId = setInterval(updateClock, 1000);
}

function toggleDamageNote() {
  const checked = $('damage-check').checked;
  $('damage-note').classList.toggle('hidden', !checked);
  if (checked) $('damage-note').focus();
}

async function handleReturnCycle() {
  const dropoffStandId = Number($('dropoff-select').value);
  if (!dropoffStandId) return toast('Select a drop-off stand.', true);

  const damageReported = $('damage-check').checked;
  const damageNote = $('damage-note').value.trim();
  if (damageReported && !damageNote) {
    return toast('Please enter a short description of the cycle damage.', true);
  }

  const res = await api('/api/rentals/return', 'POST', {
    dropoff_stand_id: dropoffStandId,
    damage_reported: damageReported,
    damage_note: damageNote
  }, true);

  if (res.ok) {
    const d = res.data;
    const msg = d.damage_reported
      ? `Returned & flagged for maintenance. Fare: ₹${d.fare_charged} | Balance: ₹${d.remaining_balance}`
      : `Ride completed! Fare: ₹${d.fare_charged} | Balance: ₹${d.remaining_balance}`;
    toast(msg);

    const student = store.get('student') || {};
    if (d.remaining_balance !== undefined) {
      student.wallet_balance = d.remaining_balance;
      store.set('student', student);
      syncUserUI();
    }

    store.del('activeRental');
    renderActiveRide();
    loadStands();
    loadRideHistory();
  }
}

/* ---------- Profile, Wallet, Provider Summary & Ride History ---------- */
function toggleProfileRail(forceState = null) {
  const rail = $('profile-rail');
  const expand = forceState !== null ? forceState : !rail.classList.contains('expanded');
  rail.classList.toggle('expanded', expand);
  if (expand) {
    loadProviderSummary();
    loadRideHistory();
  }
}

document.addEventListener('click', e => {
  const rail = $('profile-rail');
  if (rail.classList.contains('expanded') && !rail.contains(e.target)) {
    toggleProfileRail(false);
  }
});

function getUsernameFromEmail(email) {
  return String(email || 'student@mnit.ac.in').split('@')[0];
}

function getInitials(fullName, username) {
  const cleanName = String(fullName || '').trim();
  if (cleanName) {
    const parts = cleanName.split(/\s+/);
    if (parts.length >= 2) return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
    return cleanName.slice(0, 2).toUpperCase();
  }
  const letters = String(username || '').replace(/[^a-zA-Z]/g, '');
  return (letters.slice(0, 2) || 'ST').toUpperCase();
}

async function syncProfileFromServer() {
  const res = await api('/api/users/me', 'GET', null, true);
  if (res.ok && res.data.student) {
    store.set('student', res.data.student);
    syncUserUI();
  }
}

function openProfileSection() {
  toggleProfileRail(true);
  const body = $('gemini-drawer-body');
  if (body) body.scrollTop = 0;
}

function openHistorySection() {
  toggleProfileRail(true);
  const anchor = $('history-anchor');
  if (anchor) anchor.scrollIntoView({ behavior: 'smooth' });
}

function toggleEditProfile(forceEdit = null) {
  const form = $('profile-edit-form');
  const view = $('profile-meta-list');
  const btn = $('btn-edit-profile');
  const isEditing = forceEdit !== null ? forceEdit : form.classList.contains('hidden');

  form.classList.toggle('hidden', !isEditing);
  view.classList.toggle('hidden', isEditing);
  btn.textContent = isEditing ? 'Close' : 'Edit Details';

  if (isEditing) {
    const s = store.get('student') || {};
    $('edit-fullname').value = s.full_name || '';
    $('edit-username').value = getUsernameFromEmail(s.mnit_email);
    $('edit-mobile').value = s.mobile_number || '';
  }
}

async function saveProfileDetails(e) {
  e.preventDefault();
  const fullName = $('edit-fullname').value.trim();
  const mobile = $('edit-mobile').value.trim();

  if (!fullName) return toast('Please enter your full name.', true);
  if (!/^[0-9]{10}$/.test(mobile)) return toast('Enter a valid 10-digit mobile number.', true);

  const res = await api('/api/users/profile', 'PATCH', {
    full_name: fullName,
    mobile_number: mobile
  });

  if (res.ok && res.data.student) {
    store.set('student', res.data.student);
    toggleEditProfile(false);
    syncUserUI();
  }
}

function syncUserUI() {
  const s = store.get('student') || {};
  const email = s.mnit_email || 'student@mnit.ac.in';
  const username = getUsernameFromEmail(email);
  const bal = Number(s.wallet_balance || 0);
  const id = s.student_id ?? '-';

  const displayName = s.full_name || username;
  const initials = getInitials(s.full_name, username);

  $('rail-avatar-initials').textContent = initials;
  $('rail-user-fullname').textContent = displayName;
  $('rail-user-username').textContent = `@${username}`;
  $('strip-wallet-tag').textContent = `₹${Math.floor(bal)}`;
  $('menu-wallet').textContent = bal.toFixed(2);

  $('det-fullname').textContent = s.full_name || 'Not set';
  $('det-username').textContent = username;
  $('det-mobile').textContent = s.mobile_number || 'Not set';
  $('det-email').textContent = email;
  $('det-id').textContent = `#${id}`;

  const badge = $('wallet-status-badge');
  if (bal >= 20) {
    badge.textContent = 'Ready to Ride';
    badge.style.background = 'rgba(16, 185, 129, 0.15)';
    badge.style.color = '#10b981';
  } else {
    badge.textContent = 'Low (< ₹20)';
    badge.style.background = 'rgba(239, 68, 68, 0.15)';
    badge.style.color = '#ef4444';
  }
}

function quickFill(amount) {
  $('recharge-amt').value = amount;
}

async function handleRecharge() {
  const amount = Number($('recharge-amt').value);
  if (!(amount > 0)) return toast('Enter an amount greater than ₹0.', true);

  const res = await api('/api/wallet/recharge', 'POST', { amount });
  if (res.ok) {
    const s = store.get('student') || {};
    s.wallet_balance = res.data.wallet_balance;
    store.set('student', s);
    $('recharge-amt').value = '';
    syncUserUI();
  }
}

async function loadProviderSummary() {
  const res = await api('/api/provider/cycles', 'GET', null, true);
  if (!res.ok) return;

  const cycles = res.data.cycles || [];
  const earnings = Number(res.data.total_earnings || 0);
  const rentedCount = cycles.filter(c => c.status === 'In_Transit').length;
  const isProvider = Boolean(store.get('isProvider')) || cycles.length > 0;

  if (isProvider) store.set('isProvider', true);

  $('det-earnings').textContent = `₹${earnings.toFixed(2)}`;
  $('det-cycles').textContent = `${cycles.length} registered (${rentedCount} on ride)`;

  if (isProvider) {
    $('provider-row-title').textContent = `Provider Hub • ₹${earnings.toFixed(2)}`;
    $('provider-row-sub').textContent = `${cycles.length} cycle(s) • ${rentedCount} currently rented →`;
  } else {
    $('provider-row-title').textContent = 'Become Provider';
    $('provider-row-sub').textContent = 'List cycle, check state & earn 80% →';
  }
}

async function loadRideHistory() {
  const res = await api('/api/rentals/history', 'GET', null, true);
  if (!res.ok) return;

  const rides = res.data.rides || [];
  if (rides.length === 0) {
    $('ride-history-list').innerHTML = '<div class="history-empty">No rides taken yet.</div>';
    return;
  }

  $('ride-history-list').innerHTML = rides.map(r => {
    const when = r.start_time ? new Date(r.start_time).toLocaleString() : '';
    const fareLabel = r.status === 'Ongoing' ? 'Ongoing' : `₹${Number(r.cost).toFixed(2)}`;
    const dmgHtml = r.damage_reported
      ? `<div class="history-dmg">Damage reported: ${esc(r.damage_note || 'Yes')}</div>`
      : '';
    return `
      <div class="history-card">
        <div class="history-top">
          <span>Cycle #${r.cycle_id}${r.model_name ? ' • ' + esc(r.model_name) : ''}</span>
          <span class="history-fare">${fareLabel}</span>
        </div>
        <div class="history-route">${esc(r.pickup_stand)} &rarr; ${esc(r.dropoff_stand)}</div>
        <div class="history-time">${esc(when)}</div>
        ${dmgHtml}
      </div>
    `;
  }).join('');
}

async function handleLogout() {
  await api('/api/auth/logout', 'POST', null, true);
  localStorage.clear();
  window.location.replace('/');
}

/* ---------- Boot Dashboard & Start 15s Stand Auto-Refresh ---------- */
initMap();
syncUserUI();
syncProfileFromServer();
loadStands();
syncActiveRideFromServer();
loadProviderSummary();
loadRideHistory();
setInterval(loadStands, 15000);