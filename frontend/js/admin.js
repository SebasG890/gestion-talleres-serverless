// Panel de administración. Ocultarlo es solo comodidad: la API verifica el grupo admin.
import { api } from "./api.js";
import { isAdmin, login, user } from "./auth.js";
import { el, formatDate, message, renderSession, STATUS } from "./ui.js";

const view = document.getElementById("view");
const FIELDS = ["name", "description", "category", "location", "startAt", "endAt", "capacity"];

// <input type="datetime-local"> trabaja en hora local; la API usa UTC con "Z".
// Convierte una fecha UTC al formato local que necesita el formulario.
const toInput = (iso) => {
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
};
// Convierte la fecha local del formulario a UTC para enviarla a la API.
const fromInput = (v) => new Date(v).toISOString().replace(/\.\d{3}Z$/, "Z");

// Crea el formulario compartido para crear y editar talleres.
function buildForm(onSaved) {
  const status = el("div");
  const f = el("form", { class: "form" },
    el("h2", { id: "form-title" }, "Nuevo taller"),
    el("label", {}, "Nombre", el("input", { name: "name", required: "", maxlength: "120" })),
    el("label", {}, "Descripción", el("textarea", { name: "description", required: "", rows: "3", maxlength: "2000" })),
    el("div", { class: "row" },
      el("label", {}, "Categoría", el("input", { name: "category", required: "", maxlength: "60" })),
      el("label", {}, "Lugar", el("input", { name: "location", required: "", maxlength: "120" }))),
    el("div", { class: "row" },
      el("label", {}, "Inicio", el("input", { name: "startAt", type: "datetime-local", required: "" })),
      el("label", {}, "Fin", el("input", { name: "endAt", type: "datetime-local", required: "" })),
      el("label", {}, "Cupos", el("input", { name: "capacity", type: "number", min: "1", max: "1000", required: "" }))),
    status,
    el("div", { class: "actions" },
      el("button", { class: "btn", type: "submit" }, "Guardar"),
      el("button", { class: "btn btn-ghost", type: "reset" }, "Limpiar")));
  let editingId = null;

  // Restablece el formulario al modo de creación al pulsar Limpiar.
  f.addEventListener("reset", () => {
    editingId = null;
    f.querySelector("#form-title").textContent = "Nuevo taller";
    message(status, "");
  });
  // Prepara los datos, crea o actualiza el taller y recarga la tabla al guardar.
  f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const data = Object.fromEntries(new FormData(f));
    const body = {
      ...data, startAt: fromInput(data.startAt), endAt: fromInput(data.endAt),
      capacity: Number(data.capacity),
    };
    message(status, "Guardando…");
    try {
      if (editingId) await api.update(editingId, body);
      else await api.create(body);
      f.reset();
      message(status, "Taller guardado.", "ok");
      onSaved();
    } catch (e) {
      message(status, e.message, "error");
    }
  });
  // Carga el taller seleccionado en el formulario para editarlo.
  f.edit = (w) => {
    editingId = w.id;
    f.querySelector("#form-title").textContent = `Editar: ${w.name}`;
    for (const k of FIELDS) {
      f.elements[k].value = k.endsWith("At") ? toInput(w[k]) : w[k];
    }
    message(status, "");
    f.scrollIntoView({ behavior: "smooth" });
  };
  return f;
}

// Recorre todas las páginas de la API y llena la tabla administrativa.
async function loadTable(tbody, status) {
  tbody.replaceChildren();
  let cursor = null;
  try {
    do {
      const page = await api.list(cursor, 50);
      page.items.forEach((w) => tbody.append(row(w, tbody, status)));
      cursor = page.nextCursor;
    } while (cursor);
  } catch (e) {
    message(status, e.message, "error");
  }
}

let form;
// Construye una fila del taller con las acciones de editar y cancelar.
function row(w, tbody, status) {
  const active = w.status !== "cancelled";
  return el("tr", { class: w.status },
    el("td", { "data-label": "Taller" }, w.name),
    el("td", { "data-label": "Inicio" }, formatDate(w.startAt)),
    el("td", { "data-label": "Inscritos" }, `${w.registeredCount}/${w.capacity}`),
    el("td", { "data-label": "Estado" }, STATUS[w.status] || w.status),
    el("td", { class: "actions" },
      active ? el("button", { class: "btn btn-ghost", onclick: () => form.edit(w) }, "Editar") : null,
      active ? el("button", {
        class: "btn btn-danger",
        // Pide confirmar la cancelación y actualiza la tabla cuando la API termina.
        onclick: async () => {
          if (!confirm(`¿Cancelar «${w.name}»? Los inscritos no recibirán recordatorio.`)) return;
          try {
            await api.cancel(w.id);
            message(status, "Taller cancelado.", "ok");
            loadTable(tbody, status);
          } catch (e) { message(status, e.message, "error"); }
        },
      }, "Cancelar") : null));
}

renderSession();
if (!user()) {
  view.replaceChildren(el("p", {}, "Inicia sesión con una cuenta administradora."),
    el("button", { class: "btn", onclick: () => login("/admin.html") }, "Iniciar sesión"));
} else if (!isAdmin()) {
  view.replaceChildren(el("p", { class: "msg msg-warn" }, "Tu cuenta no pertenece al grupo admin."),
    el("a", { href: "index.html" }, "← Volver al catálogo"));
} else {
  const status = el("div");
  const tbody = el("tbody");
  form = buildForm(() => loadTable(tbody, status));
  view.replaceChildren(form, el("h2", {}, "Talleres"), status,
    el("table", { class: "table" },
      el("thead", {}, el("tr", {}, ...["Taller", "Inicio", "Inscritos", "Estado", ""].map((h) => el("th", {}, h)))),
      tbody));
  loadTable(tbody, status);
}
