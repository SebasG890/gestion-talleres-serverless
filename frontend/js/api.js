// Cliente de la API: rutas relativas /api servidas por la misma distribución CloudFront.
import { CONFIG } from "./config.js";
import { getIdToken } from "./auth.js";

export class ApiError extends Error {
  // Conserva el mensaje, estado HTTP y código de error recibido de la API.
  constructor(status, problem) {
    super(problem.detail || problem.title || "Error inesperado");
    this.status = status;
    this.code = problem.code;
    this.title = problem.title;
  }
}

// Envía una solicitud HTTP, añade el token si se requiere y procesa errores.
async function request(path, { method = "GET", body, auth = false } = {}) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth) {
    const token = await getIdToken();
    if (!token) throw new ApiError(401, { detail: "Tu sesión expiró. Inicia sesión de nuevo." });
    headers.Authorization = `Bearer ${token}`;
  }
  let resp;
  try {
    resp = await fetch(`${CONFIG.apiBase}${path}`, {
      method, headers, body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(0, { detail: "No hay conexión con el servidor." });
  }
  if (resp.status === 204) return null;
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    if (resp.status === 401 && !data.detail) data.detail = "Inicia sesión para continuar.";
    if (resp.status === 403 && !data.detail) data.detail = "No tienes permisos para esta acción.";
    throw new ApiError(resp.status, data);
  }
  return data;
}

export const api = {
  // Obtiene una página del catálogo; cursor permite continuar la página anterior.
  list: (cursor, limit = 10) =>
    request(`/workshops?${new URLSearchParams({ limit, ...(cursor ? { cursor } : {}) })}`),
  // Consulta los datos públicos de un taller por su identificador.
  get: (id) => request(`/workshops/${encodeURIComponent(id)}`),
  // Envía un taller nuevo a la API usando la sesión del administrador.
  create: (w) => request("/workshops", { method: "POST", body: w, auth: true }),
  // Guarda los cambios de un taller usando la sesión del administrador.
  update: (id, w) => request(`/workshops/${encodeURIComponent(id)}`, { method: "PUT", body: w, auth: true }),
  // Solicita cancelar el taller conservando sus datos e inscripciones.
  cancel: (id) => request(`/workshops/${encodeURIComponent(id)}`, { method: "DELETE", auth: true }),
  // Sin cuerpo: la identidad y el correo salen del token, nunca del formulario.
  // Inscribe en el taller al usuario identificado por el token de sesión.
  register: (id) => request(`/workshops/${encodeURIComponent(id)}/register`, { method: "POST", auth: true }),
};
