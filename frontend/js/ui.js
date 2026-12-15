// Utilidades de interfaz compartidas (sin innerHTML con datos del servidor).
import { isAdmin, login, logout, user } from "./auth.js";

// Crea un elemento HTML con atributos, eventos e hijos sin interpretar texto como HTML.
export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children.flat()) if (c != null) node.append(c);
  return node;
}

const fmt = new Intl.DateTimeFormat("es", { dateStyle: "full", timeStyle: "short" });
// Muestra una fecha ISO en español usando la zona horaria del navegador.
export const formatDate = (iso) => fmt.format(new Date(iso));

export const STATUS = { scheduled: "Programado", cancelled: "Cancelado" };

// Reemplaza el aviso de un contenedor con un mensaje de estado o error.
export function message(target, text, kind = "info") {
  target.replaceChildren(text ? el("p", { class: `msg msg-${kind}`, role: kind === "error" ? "alert" : "status" }, text) : "");
}

// Dibuja los controles de inicio, cierre de sesión y acceso al panel admin.
export function renderSession() {
  const box = document.getElementById("session");
  const u = user();
  if (!u) {
    box.replaceChildren(el("button", { class: "btn", onclick: () => login() }, "Iniciar sesión"));
    return;
  }
  box.replaceChildren(
    el("span", { class: "who" }, u.email || "Sesión iniciada"),
    isAdmin() ? el("a", { class: "btn btn-ghost", href: "admin.html" }, "Panel admin") : null,
    el("button", { class: "btn btn-ghost", onclick: () => logout() }, "Cerrar sesión"),
  );
}
