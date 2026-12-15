// Inicio de sesión con el Hosted UI de Cognito: flujo authorization code + PKCE (cliente público).
import { CONFIG } from "./config.js";

const TOKENS = "talleres.tokens";
const PKCE = "talleres.pkce";

// Codifica bytes en Base64 compatible con los parámetros de una URL.
function b64url(bytes) {
  return btoa(String.fromCharCode(...new Uint8Array(bytes)))
    .replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

// Genera un valor aleatorio para proteger el intercambio de inicio de sesión.
function randomString(n = 32) {
  return b64url(crypto.getRandomValues(new Uint8Array(n)));
}

// Lee los datos del token para la interfaz; API Gateway valida su autenticidad.
function decodeJwt(token) {
  const part = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
  const json = decodeURIComponent(atob(part).split("").map(
    (c) => "%" + c.charCodeAt(0).toString(16).padStart(2, "0")).join(""));
  return JSON.parse(json);
}

// Guarda los datos PKCE y redirige a Cognito para iniciar sesión.
export async function login(returnTo = window.location.pathname + window.location.hash) {
  const verifier = randomString(48);
  const challenge = b64url(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier)));
  const state = randomString(16);
  sessionStorage.setItem(PKCE, JSON.stringify({ verifier, state, returnTo }));
  const params = new URLSearchParams({
    response_type: "code", client_id: CONFIG.clientId, redirect_uri: CONFIG.redirectUri,
    scope: CONFIG.scopes, state, code_challenge_method: "S256", code_challenge: challenge,
  });
  window.location.assign(`${CONFIG.cognitoDomain}/oauth2/authorize?${params}`);
}

// Comprueba el retorno de Cognito e intercambia el código por tokens de sesión.
export async function handleCallback() {
  const params = new URLSearchParams(window.location.search);
  const saved = JSON.parse(sessionStorage.getItem(PKCE) || "null");
  sessionStorage.removeItem(PKCE);
  if (params.get("error")) throw new Error(params.get("error_description") || params.get("error"));
  if (!saved || params.get("state") !== saved.state || !params.get("code")) {
    throw new Error("La respuesta de inicio de sesión no es válida. Vuelve a intentarlo.");
  }
  const resp = await fetch(`${CONFIG.cognitoDomain}/oauth2/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({
      grant_type: "authorization_code", client_id: CONFIG.clientId,
      code: params.get("code"), redirect_uri: CONFIG.redirectUri, code_verifier: saved.verifier,
    }),
  });
  if (!resp.ok) throw new Error("No se pudo completar el inicio de sesión.");
  store(await resp.json());
  return saved.returnTo || "/";
}

// Guarda los tokens y su vencimiento en la sesión de esta pestaña.
function store(t, previous = {}) {
  sessionStorage.setItem(TOKENS, JSON.stringify({
    idToken: t.id_token,
    refreshToken: t.refresh_token || previous.refreshToken,
    expiresAt: Date.now() + (t.expires_in - 60) * 1000,
  }));
}

// Recupera los tokens guardados o devuelve null si no hay sesión.
function current() {
  return JSON.parse(sessionStorage.getItem(TOKENS) || "null");
}

// El autorizador Cognito de API Gateway (sin scopes OAuth) valida el ID token.
// Entrega un ID token vigente y lo renueva si ya está por vencer.
export async function getIdToken() {
  const t = current();
  if (!t) return null;
  if (Date.now() < t.expiresAt) return t.idToken;
  if (!t.refreshToken) { sessionStorage.removeItem(TOKENS); return null; }
  const resp = await fetch(`${CONFIG.cognitoDomain}/oauth2/token`, {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ grant_type: "refresh_token", client_id: CONFIG.clientId,
      refresh_token: t.refreshToken }),
  });
  if (!resp.ok) { sessionStorage.removeItem(TOKENS); return null; }
  store(await resp.json(), t);
  return current().idToken;
}

// Extrae el correo y los grupos del usuario para mostrarlos en la página.
export function user() {
  const t = current();
  if (!t) return null;
  const c = decodeJwt(t.idToken);
  return { email: c.email, groups: c["cognito:groups"] || [] };
}

// Solo decide qué mostrar; la API vuelve a verificar el grupo admin.
// Indica si la interfaz debe mostrar las opciones del grupo admin.
export function isAdmin() {
  const u = user();
  return !!u && u.groups.includes("admin");
}

// Borra la sesión local, intenta revocar el refresh token y sale de Cognito.
export async function logout() {
  const t = current();
  sessionStorage.removeItem(TOKENS);
  if (t?.refreshToken) {
    try {
      await fetch(`${CONFIG.cognitoDomain}/oauth2/revoke`, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({ token: t.refreshToken, client_id: CONFIG.clientId }),
      });
    } catch { /* el cierre local ya se hizo */ }
  }
  const params = new URLSearchParams({ client_id: CONFIG.clientId, logout_uri: CONFIG.logoutUri });
  window.location.assign(`${CONFIG.cognitoDomain}/logout?${params}`);
}
