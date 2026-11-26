const TYPE = {
  SAFETY: "Безопасность",
  TECHNICAL: "Технический",
  ORGANIZATIONAL: "Организационный",
  OTHER: "Прочий",
};
const STATUS = {
  NEW: "Новый",
  IN_PROGRESS: "В работе",
  RESOLVED: "Устранён",
  CLOSED: "Закрыт",
};
const ROLE = {
  ADMIN: "Администратор",
  OPERATOR: "Оператор",
  RESPONSIBLE: "Ответственный",
  MANAGER: "Руководитель",
};

let token = localStorage.getItem("token");
let me = JSON.parse(localStorage.getItem("me") || "null");
let currentView = "login";
let currentId = null;

function when(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short" });
}

function tag(node, code, labels) {
  node.className = "tag tag-" + code;
  node.textContent = labels[code] || code;
}

async function api(path, options = {}) {
  const headers = options.headers || {};
  if (token) headers.Authorization = "Bearer " + token;
  if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(options.json);
  }
  const response = await fetch(path, { method: options.method || "GET", headers, body: options.body });
  if (response.status === 401) {
    logout();
    throw new Error("Нужно войти заново");
  }
  const contentType = response.headers.get("content-type") || "";
  if (!response.ok) {
    let message = "Ошибка запроса";
    try {
      const data = await response.json();
      if (typeof data.detail === "string") message = data.detail;
    } catch (_) {}
    throw new Error(message);
  }
  if (contentType.includes("text/csv")) return response.blob();
  if (response.status === 204) return null;
  return response.json();
}

function showError(error) {
  const box = document.querySelector("#" + currentView + "-error");
  if (!box) {
    alert(error.message);
    return;
  }
  box.hidden = false;
  box.textContent = error.message;
}

function clearErrors() {
  document.querySelectorAll(".error").forEach((box) => {
    box.hidden = true;
    box.textContent = "";
  });
}

function show(name) {
  currentView = name;
  clearErrors();
  document.querySelectorAll("[data-view]").forEach((section) => {
    section.hidden = section.dataset.view !== name;
  });
  document.querySelector("#shell").hidden = name === "login";
  if (me) {
    document.querySelector("#who").textContent = me.full_name + ", " + (ROLE[me.role] || me.role);
    document.querySelector("#nav-new").hidden = !(me.role === "ADMIN" || me.role === "OPERATOR");
  }
}

function logout() {
  token = null;
  me = null;
  localStorage.removeItem("token");
  localStorage.removeItem("me");
  show("login");
}

async function loadRows() {
  const params = new URLSearchParams();
  const status = document.querySelector("#f-status").value;
  const type = document.querySelector("#f-type").value;
  const from = document.querySelector("#f-from").value;
  const to = document.querySelector("#f-to").value;
  if (status) params.set("status", status);
  if (type) params.set("type", type);
  if (from) params.set("date_from", from + "T00:00:00");
  if (to) params.set("date_to", to + "T23:59:59");
  const rows = await api("/api/incidents?" + params.toString());
  const body = document.querySelector("#rows");
  body.replaceChildren();
  if (!rows.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 5;
    td.textContent = "Записей нет";
    tr.append(td);
    body.append(tr);
    return;
  }
  for (const row of rows) {
    const tr = document.createElement("tr");
    tr.className = "click";
    const date = document.createElement("td");
    date.textContent = when(row.incident_date);
    const place = document.createElement("td");
    place.textContent = row.place;
    const typeCell = document.createElement("td");
    const typeTag = document.createElement("span");
    tag(typeTag, row.type, TYPE);
    typeCell.append(typeTag);
    const statusCell = document.createElement("td");
    const statusTag = document.createElement("span");
    tag(statusTag, row.status, STATUS);
    statusCell.append(statusTag);
    const person = document.createElement("td");
    person.textContent = row.responsible_name;
    tr.append(date, place, typeCell, statusCell, person);
    tr.onclick = () => card(row.id);
    body.append(tr);
  }
}

async function fillPeople(select, selectedId) {
  const people = await api("/api/employees");
  select.replaceChildren();
  for (const person of people) {
    const option = document.createElement("option");
    option.value = person.id;
    option.textContent = person.full_name + ", " + person.position;
    select.append(option);
  }
  if (selectedId) select.value = String(selectedId);
}

async function card(id) {
  currentId = id;
  const row = await api("/api/incidents/" + id);
  show("card");
  document.querySelector("#card-title").textContent = "Карточка инцидента №" + row.id;
  document.querySelector("#card-delete").hidden = !me || me.role !== "ADMIN";
  document.querySelector("#card-date").textContent = when(row.incident_date);
  document.querySelector("#card-place").textContent = row.place;
  tag(document.querySelector("#card-type"), row.type, TYPE);
  tag(document.querySelector("#card-status"), row.status, STATUS);
  document.querySelector("#card-person").textContent =
    row.responsible_name + ", " + row.responsible_position + ", " + row.department_name;
  document.querySelector("#card-text").textContent = row.description;

  const editForm = document.querySelector("#edit-form");
  const canEdit = me && (me.role === "ADMIN" || me.role === "OPERATOR");
  editForm.hidden = !canEdit;
  if (canEdit) {
    editForm.elements.place.value = row.place;
    editForm.elements.description.value = row.description;
    await fillPeople(document.querySelector("#edit-responsible"), row.responsible_id);
  }

  const files = document.querySelector("#card-files");
  files.replaceChildren();
  if (!row.attachments.length) {
    const item = document.createElement("li");
    item.textContent = "Нет";
    files.append(item);
  } else {
    for (const file of row.attachments) {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "ghost";
      button.textContent = file.file_name;
      button.onclick = () => downloadAttachment(file.id, file.file_name);
      item.append(button);
      files.append(item);
    }
  }

  const history = document.querySelector("#history-rows");
  history.replaceChildren();
  for (const event of row.status_events) {
    const tr = document.createElement("tr");
    const date = document.createElement("td");
    date.textContent = when(event.changed_at);
    const statusCell = document.createElement("td");
    const statusTag = document.createElement("span");
    tag(statusTag, event.status, STATUS);
    statusCell.append(statusTag);
    const actor = document.createElement("td");
    actor.textContent = event.changed_by_name;
    const comment = document.createElement("td");
    comment.textContent = event.comment || "";
    tr.append(date, statusCell, actor, comment);
    history.append(tr);
  }
  document.querySelector("#status-form select").value = row.status;
}

async function downloadAttachment(id, name) {
  const response = await fetch("/api/attachments/" + id + "/download", {
    headers: { Authorization: "Bearer " + token },
  });
  if (!response.ok) {
    showError(new Error("Не удалось скачать файл"));
    return;
  }
  const blob = await response.blob();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
}

async function form() {
  show("form");
  await fillPeople(document.querySelector("#responsible-id"));
}

document.querySelector("#login-form").onsubmit = async (event) => {
  event.preventDefault();
  const formData = new FormData(event.target);
  try {
    const data = await api("/api/auth/login", {
      method: "POST",
      json: { login: formData.get("login"), password: formData.get("password") },
    });
    token = data.access_token;
    me = data.user;
    localStorage.setItem("token", token);
    localStorage.setItem("me", JSON.stringify(me));
    show("journal");
    await loadRows();
  } catch (error) {
    showError(error);
  }
};

document.querySelector("#nav-journal").onclick = async () => {
  show("journal");
  try {
    await loadRows();
  } catch (error) {
    showError(error);
  }
};
document.querySelector("#nav-new").onclick = () => form().catch(showError);
document.querySelector("#nav-report").onclick = () => show("report");
document.querySelector("#nav-exit").onclick = () => logout();
document.querySelector("#f-go").onclick = () => loadRows().catch(showError);

document.querySelector("#card-delete").onclick = async () => {
  if (!confirm("Удалить инцидент? Это нельзя отменить.")) return;
  try {
    await api("/api/incidents/" + currentId, { method: "DELETE" });
    show("journal");
    await loadRows();
  } catch (error) {
    showError(error);
  }
};

document.querySelector("#edit-form").onsubmit = async (event) => {
  event.preventDefault();
  const formData = new FormData(event.target);
  try {
    await api("/api/incidents/" + currentId, {
      method: "PATCH",
      json: {
        place: formData.get("place"),
        description: formData.get("description"),
        responsible_id: Number(formData.get("responsible_id")),
      },
    });
    await card(currentId);
  } catch (error) {
    showError(error);
  }
};

document.querySelector("#file-form").onsubmit = async (event) => {
  event.preventDefault();
  const body = new FormData(event.target);
  try {
    const response = await fetch("/api/incidents/" + currentId + "/attachments", {
      method: "POST",
      headers: { Authorization: "Bearer " + token },
      body,
    });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(typeof data.detail === "string" ? data.detail : "Не удалось прикрепить файл");
    }
    event.target.reset();
    await card(currentId);
  } catch (error) {
    showError(error);
  }
};

document.querySelector("#status-form").onsubmit = async (event) => {
  event.preventDefault();
  const formData = new FormData(event.target);
  try {
    await api("/api/incidents/" + currentId + "/status", {
      method: "POST",
      json: { status: formData.get("status"), comment: formData.get("comment") },
    });
    event.target.elements.comment.value = "";
    await card(currentId);
  } catch (error) {
    showError(error);
  }
};

document.querySelector("#create-form").onsubmit = async (event) => {
  event.preventDefault();
  const formData = new FormData(event.target);
  try {
    const created = await api("/api/incidents", {
      method: "POST",
      json: {
        incident_date: formData.get("incident_date") + ":00",
        place: formData.get("place"),
        type: formData.get("type"),
        description: formData.get("description"),
        responsible_id: Number(formData.get("responsible_id")),
      },
    });
    event.target.reset();
    await card(created.id);
  } catch (error) {
    showError(error);
  }
};

document.querySelector("#report-form").onsubmit = async (event) => {
  event.preventDefault();
  const formData = new FormData(event.target);
  const params = new URLSearchParams();
  if (formData.get("from")) params.set("date_from", formData.get("from") + "T00:00:00");
  if (formData.get("to")) params.set("date_to", formData.get("to") + "T23:59:59");
  try {
    const blob = await api("/api/reports/incidents.csv?" + params.toString());
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "incidents.csv";
    link.click();
  } catch (error) {
    showError(error);
  }
};

if (token && me) {
  show("journal");
  loadRows().catch(showError);
} else {
  show("login");
}