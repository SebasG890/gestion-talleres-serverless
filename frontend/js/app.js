// Catálogo público, detalle e inscripción.
import { api } from "./api.js";
import { login, user } from "./auth.js";
import { el, formatDate, message, renderSession, STATUS } from "./ui.js";

const view = document.getElementById("view");
let nextCursor = null;

const CONFLICTS = {
  ALREADY_REGISTERED: "Ya estabas inscrito en este taller.",
  FULL: "El taller está lleno: no quedan cupos.",
  CANCELLED: "Este taller fue cancelado.",
};

// Construye una tarjeta con los datos del taller y los cupos disponibles.
function card(w) {
  const left = Math.max(0, w.capacity - w.registeredCount);
  return el("li", { class: `card ${w.status}` },
    el("a", { href: `#/taller/${encodeURIComponent(w.id)}` },
      el("span", { class: "tag" }, w.category),
      el("h3", {}, w.name),
      el("p", { class: "meta" }, formatDate(w.startAt)),
      el("p", { class: "meta" }, w.location),
      el("p", { class: "seats" },
        w.status === "cancelled" ? STATUS.cancelled : left ? `${left} cupos libres` : "Lleno")));
}

// Dibuja el catálogo y prepara la carga de las siguientes páginas de talleres.
async function showList() {
  const list = el("ul", { class: "grid" });
  const status = el("div");
  const more = el("button", { class: "btn btn-ghost", hidden: "" }, "Cargar más");
  view.replaceChildren(el("h2", {}, "Talleres"), status, list, el("div", { class: "center" }, more));
  nextCursor = null;

  // Solicita la siguiente página y añade sus talleres al catálogo visible.
  async function load() {
    more.disabled = true;
    message(status, "Cargando…");
    try {
      const page = await api.list(nextCursor);
      page.items.forEach((w) => list.append(card(w)));
      nextCursor = page.nextCursor;
      message(status, list.children.length ? "" : "Aún no hay talleres publicados.");
      more.hidden = !nextCursor;
    } catch (e) {
      message(status, e.message, "error");
    } finally {
      more.disabled = false;
    }
  }
  more.addEventListener("click", load);
  await load();
}

// Carga el detalle del taller y muestra las opciones de sesión o inscripción.
async function showDetail(id) {
  view.replaceChildren(el("p", {}, "Cargando…"));
  let w;
  try {
    w = await api.get(id);
  } catch (e) {
    view.replaceChildren(el("a", { href: "#/" }, "← Volver"),
      el("p", { class: "msg msg-error" }, e.status === 404 ? "El taller no existe." : e.message));
    return;
  }
  const status = el("div");
  const actions = el("div", { class: "actions" });
  const left = Math.max(0, w.capacity - w.registeredCount);

  if (w.status === "cancelled") {
    message(status, CONFLICTS.CANCELLED, "warn");
  } else if (!user()) {
    actions.append(el("button", { class: "btn", onclick: () => login() }, "Inicia sesión para inscribirte"));
  } else {
    const btn = el("button", { class: "btn" }, "Inscribirme");
    // Envía la inscripción y muestra su confirmación o el motivo del rechazo.
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      message(status, "Enviando inscripción…");
      try {
        await api.register(w.id);
        actions.replaceChildren();
        status.replaceChildren(el("div", { class: "msg msg-ok", role: "status" },
          el("strong", {}, "Inscripción confirmada"),
          el("p", {}, "Recibirás un recordatorio en el correo de tu cuenta 24 horas antes del inicio.")));
      } catch (e) {
        message(status, e.status === 409 ? (CONFLICTS[e.code] || e.message) : e.message,
          e.status === 409 ? "warn" : "error");
        btn.disabled = e.status === 409;
      }
    });
    actions.append(btn);
  }

  view.replaceChildren(
    el("a", { href: "#/" }, "← Volver al catálogo"),
    el("article", { class: "detail" },
      el("span", { class: "tag" }, w.category),
      el("h2", {}, w.name),
      el("p", {}, w.description),
      el("dl", {},
        el("dt", {}, "Inicio"), el("dd", {}, formatDate(w.startAt)),
        el("dt", {}, "Fin"), el("dd", {}, formatDate(w.endAt)),
        el("dt", {}, "Lugar"), el("dd", {}, w.location),
        el("dt", {}, "Cupos"), el("dd", {}, `${w.registeredCount} / ${w.capacity} (${left} libres)`),
        el("dt", {}, "Estado"), el("dd", {}, STATUS[w.status] || w.status)),
      status, actions));
}

// Elige entre catálogo y detalle según la ruta # de la URL.
function route() {
  const m = window.location.hash.match(/^#\/taller\/(.+)$/);
  if (m) showDetail(decodeURIComponent(m[1]));
  else showList();
}

renderSession();
window.addEventListener("hashchange", route);
route();
