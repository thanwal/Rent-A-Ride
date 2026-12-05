guardAuth('admin');

let adminState = { stands: [], users: [], cycles: [] };

function toggleEditStand(standId, forceShow = null) {
  const form = $(`edit-stand-form-${standId}`);
  if (!form) return;
  const shouldShow = forceShow !== null ? forceShow : form.style.display === 'none';
  form.style.display = shouldShow ? 'block' : 'none';
}

async function handleUpdateStand(e, standId) {
  e.preventDefault();
  const payload = {
    location_name: $(`ed-st-name-${standId}`).value.trim(),
    max_capacity: Number($(`ed-st-cap-${standId}`).value),
    lat: Number($(`ed-st-lat-${standId}`).value),
    lng: Number($(`ed-st-lng-${standId}`).value)
  };
  const res = await api(`/api/admin/stands/${standId}`, 'PATCH', payload);
  if (res.ok) loadAdminOverview();
}

async function handleDeleteStand(standId) {
  const res = await api(`/api/admin/stands/${standId}`, 'DELETE');
  if (res.ok) loadAdminOverview();
}

async function loadAdminOverview() {
  const res = await api('/api/admin/overview', 'GET', null, true);
  if (!res.ok) return;

  adminState = res.data;
  const { stands, users, cycles } = adminState;

  // KPIs
  const totalSlots = stands.reduce((acc, s) => acc + s.max_capacity, 0);
  const usedSlots = stands.reduce((acc, s) => acc + s.current_inventory, 0);
  const blockedCount = users.filter(u => u.is_blocked).length;
  const maintCount = cycles.filter(c => c.status === 'Maintenance').length;

  $('kpi-stands').textContent = stands.length;
  $('kpi-slots').textContent = `${usedSlots} / ${totalSlots} dock slots occupied`;
  $('kpi-users').textContent = users.length;
  $('kpi-blocked').textContent = `${blockedCount} blocked account(s)`;
  $('kpi-maint').textContent = maintCount;
  $('kpi-fleet').textContent = `${cycles.length} total cycle(s) on network`;

  // Populate Deploy Cycle Stand Dropdown
  $('cy-stand').innerHTML = stands.map(s => {
    const free = Math.max(0, s.max_capacity - s.current_inventory);
    return `<option value="${s.stand_id}" ${free === 0 ? 'disabled' : ''}>
      ${esc(s.location_name)} (${free} free slots)
    </option>`;
  }).join('');

  // Render Stands
  // Render Stands
  $('stands-list').innerHTML = stands.length === 0
    ? '<div class="empty-box">No stands configured yet.</div>'
    : stands.map(s => `
      <div class="item-card" style="flex-direction:column;align-items:stretch;">
        <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:0.8rem;">
          <div>
            <h4>Stand #${s.stand_id} &mdash; ${esc(s.location_name)}</h4>
            <div class="item-sub">Coordinates: ${s.lat}, ${s.lng}</div>
          </div>
          <div style="display:flex;align-items:center;gap:0.5rem;">
            <span class="pill ${s.current_inventory > 0 ? 'ok' : 'info'}">
              ${s.current_inventory} / ${s.max_capacity} Cycles
            </span>
            <button class="btn-sm-ok" type="button" onclick="toggleEditStand(${s.stand_id})">Edit</button>
            <button
              class="btn-sm-err"
              type="button"
              onclick="handleDeleteStand(${s.stand_id})"
              ${s.current_inventory > 0 ? 'disabled title="Move or deregister parked cycles first"' : ''}
            >
              Delete
            </button>
          </div>
        </div>

        <form id="edit-stand-form-${s.stand_id}" style="display:none;margin-top:0.75rem;padding-top:0.75rem;border-top:1px solid rgba(255,255,255,0.08);" onsubmit="handleUpdateStand(event, ${s.stand_id})">
          <div style="display:grid;grid-template-columns:1.4fr 0.7fr 1fr 1fr;gap:0.5rem;margin-bottom:0.55rem;">
            <input id="ed-st-name-${s.stand_id}" type="text" value="${esc(s.location_name)}" placeholder="Name" required>
            <input id="ed-st-cap-${s.stand_id}" type="number" min="${s.current_inventory || 1}" value="${s.max_capacity}" placeholder="Cap" required>
            <input id="ed-st-lat-${s.stand_id}" type="number" step="any" value="${s.lat}" placeholder="Lat" required>
            <input id="ed-st-lng-${s.stand_id}" type="number" step="any" value="${s.lng}" placeholder="Lng" required>
          </div>
          <div style="display:flex;justify-content:flex-end;gap:0.45rem;">
            <button class="btn-ghost" type="button" onclick="toggleEditStand(${s.stand_id}, false)">Cancel</button>
            <button class="btn-sm-ok" type="submit">Save Location</button>
          </div>
        </form>
      </div>
    `).join('');

  // Render Maintenance & Fleet
  $('cycles-admin-list').innerHTML = cycles.length === 0
    ? '<div class="empty-box">No cycles on the network yet.</div>'
    : cycles.map(c => {
      const isMaint = c.status === 'Maintenance';
      const title = c.model_name ? `${esc(c.model_name)} (#${c.cycle_id})` : `Cycle #${c.cycle_id}`;
      const tag = c.frame_tag ? ` • Tag ${esc(c.frame_tag)}` : '';
      const dmg = isMaint && c.damage_note ? `<div class="dmg-text">Reported Damage: ${esc(c.damage_note)}</div>` : '';
      const actionBtn = isMaint
        ? `<button class="btn-sm-ok" type="button" onclick="handleAdminRepair(${c.cycle_id})">Mark Repaired</button>`
        : '';

      return `
        <div class="item-card">
          <div>
            <h4>${title}${tag}</h4>
            <div class="item-sub">Owner: ${esc(c.owner_email)} &bull; Location: ${esc(c.stand_name)}</div>
            ${dmg}
          </div>
          <div style="display:flex;align-items:center;gap:0.6rem;">
            <span class="pill ${isMaint ? 'warn' : (c.status === 'Available' ? 'ok' : 'info')}">${esc(c.status)}</span>
            ${actionBtn}
          </div>
        </div>
      `;
    }).join('');

  renderUsersTable();
}

function renderUsersTable() {
  const q = $('user-search').value.trim().toLowerCase();
  const filtered = adminState.users.filter(u =>
    u.mnit_email.toLowerCase().includes(q) ||
    (u.full_name && u.full_name.toLowerCase().includes(q))
  );

  if (filtered.length === 0) {
    $('users-tbody').innerHTML = '<tr><td colspan="8" class="empty-cell">No matching students found.</td></tr>';
    return;
  }

  $('users-tbody').innerHTML = filtered.map(u => `
    <tr>
      <td>#${u.student_id}</td>
      <td>
        <strong>${esc(u.full_name || u.mnit_email.split('@')[0])}</strong><br>
        <span style="font-size:0.76rem;color:#94a3b8;">${esc(u.mnit_email)}</span>
      </td>
      <td>${esc(u.mobile_number || '-')}</td>
      <td>&#8377;${u.wallet_balance.toFixed(2)}</td>
      <td>&#8377;${u.total_earnings.toFixed(2)}</td>
      <td>${u.cycle_count}</td>
      <td>
        <span class="pill ${u.is_blocked ? 'warn' : 'ok'}">
          ${u.is_blocked ? 'Blocked' : 'Active'}
        </span>
      </td>
      <td>
        <button
          class="${u.is_blocked ? 'btn-sm-ok' : 'btn-sm-err'}"
          type="button"
          onclick="handleToggleBlock(${u.student_id}, ${!u.is_blocked})"
        >
          ${u.is_blocked ? 'Unblock' : 'Block'}
        </button>
      </td>
    </tr>
  `).join('');
}

async function handleCreateStand(e) {
  e.preventDefault();
  const payload = {
    location_name: $('st-name').value.trim(),
    max_capacity: Number($('st-cap').value),
    lat: Number($('st-lat').value),
    lng: Number($('st-lng').value)
  };
  const res = await api('/api/admin/stands', 'POST', payload);
  if (res.ok) {
    $('st-name').value = '';
    $('st-lat').value = '';
    $('st-lng').value = '';
    loadAdminOverview();
  }
}

async function handleDeployCycle(e) {
  e.preventDefault();
  const payload = {
    stand_id: Number($('cy-stand').value),
    model_name: $('cy-model').value.trim(),
    frame_tag: $('cy-tag').value.trim()
  };
  const res = await api('/api/admin/cycles', 'POST', payload);
  if (res.ok) {
    $('cy-tag').value = '';
    loadAdminOverview();
  }
}

async function handleAdminRepair(cycleId) {
  const res = await api(`/api/admin/cycles/${cycleId}/repair`, 'PATCH');
  if (res.ok) loadAdminOverview();
}

async function handleToggleBlock(studentId, shouldBlock) {
  const res = await api(`/api/admin/users/${studentId}/block`, 'PATCH', { is_blocked: shouldBlock });
  if (res.ok) loadAdminOverview();
}

async function handleAdminLogout() {
  await api('/api/admin/logout', 'POST', null, true);
  localStorage.clear();
  window.location.replace('/');
}

loadAdminOverview();