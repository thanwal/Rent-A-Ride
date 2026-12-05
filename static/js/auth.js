// Redirect immediately if already authenticated
(function checkExistingSession() {
  const token = store.get('token');
  const role = store.get('role');
  if (token && role === 'admin') window.location.replace('/admin');
  if (token && role === 'student') window.location.replace('/dashboard');
})();

let pendingEmail = '';
const isMnitEmail = email => /^[^\s@]+@mnit\.ac\.in$/i.test(email);

async function postAuth(url, payload, btnId, loadingText) {
  const btn = $(btnId);
  const originalText = btn.textContent;
  btn.disabled = true;
  btn.textContent = loadingText;
  try {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      toast(data.error || data.message || `Request failed (${res.status})`, true);
      return { ok: false, data };
    }
    return { ok: true, data };
  } catch {
    toast('Cannot connect to the Rent-A-Ride server.', true);
    return { ok: false, data: {} };
  } finally {
    btn.disabled = false;
    btn.textContent = originalText;
  }
}

function switchTab(tabName) {
  document.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t.dataset.tab === tabName));
  ['login', 'register', 'admin'].forEach(p => $('panel-' + p).classList.toggle('hidden', p !== tabName));
}

document.querySelectorAll('.tab').forEach(btn => {
  btn.addEventListener('click', () => switchTab(btn.dataset.tab));
});

async function handleStudentLogin(e) {
  e.preventDefault();
  const email = $('l-email').value.trim();
  const password = $('l-pass').value;
  if (!isMnitEmail(email)) return toast('Please enter a valid @mnit.ac.in email.', true);

  const res = await postAuth('/api/auth/login', { mnit_email: email, password }, 'btn-login', 'Signing in...');
  if (res.ok) {
    store.set('token', res.data.token);
    store.set('role', 'student');
    store.set('student', res.data.student);
    window.location.href = '/dashboard';
  }
}

async function handleRequestOtp(e) {
  e.preventDefault();
  const email = $('r-email').value.trim();
  if (!isMnitEmail(email)) return toast('Registration requires an @mnit.ac.in email.', true);

  const res = await postAuth('/api/auth/request-otp', { mnit_email: email }, 'btn-otp', 'Sending OTP...');
  if (res.ok) {
    pendingEmail = email;
    $('reg-step1').classList.add('hidden');
    $('reg-step2').classList.remove('hidden');
    toast(res.data.message || 'OTP sent! Check your inbox or Flask terminal.');
  }
}

async function handleRegister(e) {
  e.preventDefault();
  const otp = $('r-otp').value.trim();
  const password = $('r-pass').value;
  if (otp.length !== 6) return toast('Enter the 6-digit OTP.', true);
  if (password.length < 6) return toast('Password must be at least 6 characters.', true);

  const res = await postAuth(
    '/api/auth/register',
    { mnit_email: pendingEmail, password, otp },
    'btn-register',
    'Creating account...'
  );
  if (res.ok) {
    toast('Account created! Please log in.');
    $('l-email').value = pendingEmail;
    resetRegisterStep();
    switchTab('login');
  }
}

function resetRegisterStep() {
  $('r-otp').value = '';
  $('r-pass').value = '';
  $('reg-step2').classList.add('hidden');
  $('reg-step1').classList.remove('hidden');
}

async function handleAdminLogin(e) {
  e.preventDefault();
  const admin_email = $('a-email').value.trim();
  const password = $('a-pass').value;

  const res = await postAuth('/api/admin/login', { admin_email, password }, 'btn-admin', 'Verifying Admin...');
  if (res.ok) {
    store.set('token', res.data.token);
    store.set('role', 'admin');
    window.location.href = '/admin';
  }
}

let resetEmail = '';

function toggleForgotView(showForgot) {
  $('login-form').classList.toggle('hidden', showForgot);
  $('forgot-step1').classList.toggle('hidden', !showForgot);
  $('forgot-step2').classList.add('hidden');
  if (showForgot && $('l-email').value.trim()) {
    $('f-email').value = $('l-email').value.trim();
  }
}

async function handleForgotOtp(e) {
  e.preventDefault();
  const email = $('f-email').value.trim();
  if (!isMnitEmail(email)) return toast('Enter a valid @mnit.ac.in email.', true);

  const res = await postAuth('/api/auth/forgot-password', { mnit_email: email }, 'btn-forgot-otp', 'Sending OTP...');
  if (res.ok) {
    resetEmail = email;
    $('forgot-step1').classList.add('hidden');
    $('forgot-step2').classList.remove('hidden');
    toast(res.data.message || 'Reset OTP sent!');
  }
}

async function handleResetPassword(e) {
  e.preventDefault();
  const otp = $('f-otp').value.trim();
  const new_password = $('f-pass').value;
  if (otp.length !== 6) return toast('Enter the 6-digit OTP.', true);

  const res = await postAuth(
    '/api/auth/reset-password',
    { mnit_email: resetEmail, otp, new_password },
    'btn-reset-pass',
    'Updating Password...'
  );
  if (res.ok) {
    toast('Password updated! You can now log in.');
    $('l-email').value = resetEmail;
    $('f-otp').value = '';
    $('f-pass').value = '';
    toggleForgotView(false);
  }
}