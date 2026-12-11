
let token = localStorage.getItem("cb_token");
let user = null;

try {
  user = JSON.parse(localStorage.getItem("cb_user") || "null");
} catch {
  localStorage.removeItem("cb_user");
}

const API_BASE = "https://cargobridge-h7ow.onrender.com/api";

let authMode = "register";

const $ = (id) => document.getElementById(id);

function node(tag, text = "", className = "") {
  const element = document.createElement(tag);
  element.textContent = text;

  if (className) {
    element.className = className;
  }

  return element;
}

function toast(message) {
  $("toast").textContent = message;
  $("toast").style.display = "block";

  window.setTimeout(() => {
    $("toast").style.display = "none";
  }, 2800);
}

// API CONNECTION
async function api(path, options = {}) {
  const headers = new Headers(options.headers || {});

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const request = { ...options, headers };

  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
    request.body = JSON.stringify(options.body);
  }

  const response = await fetch(`${API_BASE}${path}`, request);

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(data.detail || "Request failed");
  }

  return data;
}

// AUTHENTICATION MODAL
function showModal(mode) {
  authMode = mode;

  $("modal").classList.add("show");

  $("formTitle").textContent =
    mode === "register" ? "Create your account" : "Welcome back";

  $("submit").textContent =
    mode === "register" ? "Create account" : "Log in";

  $("nameWrap").hidden = mode !== "register";
  $("name").required = mode === "register";
  $("companyWrap").hidden = mode !== "register";
  $("role").hidden = mode !== "register";

  $("switchText").replaceChildren(
    document.createTextNode(
      mode === "register" ? "Already registered? " : "New to CargoBridge? "
    )
  );

  const switchButton = node(
    "button",
    mode === "register" ? "Log in" : "Create account",
    "text-button"
  );

  switchButton.type = "button";

  switchButton.addEventListener("click", () => {
    showModal(mode === "register" ? "login" : "register");
  });

  $("switchText").append(switchButton);
  $("error").textContent = "";
}

// SIGNED OUT VIEW
function setSignedOutView() {
  $("account").textContent = "Sign in to access your workspace";

  $("loginBtn").hidden = false;
  $("signupBtn").hidden = false;
  $("logoutBtn").hidden = true;

  $("shipmentForm").hidden = true;
  $("profilePanel").hidden = true;
  $("openShipmentsPanel").hidden = true;
  $("documentsPanel").hidden = true;
  $("messagePanel").hidden = true;

  $("workspaceLogin").hidden = false;
}

// SIGNED IN VIEW
function setSignedInView() {
  $("account").textContent = `${user.name} · ${user.role}`;

  $("loginBtn").hidden = true;
  $("signupBtn").hidden = true;
  $("logoutBtn").hidden = false;

  $("shipmentForm").hidden = user.role !== "shipper";
  $("profilePanel").hidden = user.role !== "forwarder";
  $("openShipmentsPanel").hidden = user.role !== "forwarder";

  $("documentsPanel").hidden = false;
  $("messagePanel").hidden = false;

  $("workspaceLogin").hidden = true;
}

// SHIPMENTS
function renderShipments(shipments) {
  const list = $("shipments");
  list.replaceChildren();

  if (!shipments.length) {
    list.append(node("p", "No shipments yet."));
    return;
  }

  for (const shipment of shipments) {
    const card = node("article", "", "data-card");

    const title = node(
      "strong",
      `${shipment.reference} · ${shipment.title}`
    );

    const details = node(
      "p",
      `${shipment.origin} → ${shipment.destination} · ${shipment.mode} · ${shipment.status}`
    );

    const tracking = node("small", `ETA: ${shipment.eta}`);

    card.append(title, details, tracking);

    if (user.role === "forwarder") {
      const messageButton = node(
        "button",
        "Message shipper",
        "secondary"
      );

      messageButton.type = "button";

      messageButton.addEventListener("click", () => {
        $("recipient").value = shipment.owner_id;
        $("message").focus();
      });

      const statusForm = document.createElement("form");
      statusForm.className = "inline-form";

      const statusSelect = document.createElement("select");

      for (const status of [
        "Booked",
        "In transit",
        "At customs",
        "Out for delivery",
        "Delivered",
        "Delayed"
      ]) {
        const option = node("option", status);

        option.value = status;
        option.selected = status === shipment.status;

        statusSelect.append(option);
      }

      const etaInput = document.createElement("input");

      etaInput.value = shipment.eta || "";
      etaInput.placeholder = "ETA";

      const update = node(
        "button",
        "Update tracking",
        "secondary"
      );

      update.type = "submit";

      statusForm.append(statusSelect, etaInput, update);

      statusForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        try {
          await api(`/shipments/${shipment.id}/status`, {
            method: "PATCH",
            body: {
              status: statusSelect.value,
              eta: etaInput.value || "To be confirmed"
            }
          });

          toast("Tracking updated");
          await refresh();
        } catch (error) {
          toast(error.message);
        }
      });

      card.append(messageButton, statusForm);
    }

    list.append(card);
  }
}

// OPEN SHIPMENTS FOR FORWARDERS
function renderOpenShipments(shipments) {
  const list = $("openShipments");
  list.replaceChildren();

  if (!shipments.length) {
    list.append(
      node("p", "No shipments are currently requesting quotes.")
    );
    return;
  }

  for (const shipment of shipments) {
    const card = node("article", "", "data-card");

    card.append(
      node(
        "strong",
        `${shipment.title} · ${shipment.origin} → ${shipment.destination}`
      ),
      node("p", `${shipment.reference} · ${shipment.mode}`)
    );

    const form = document.createElement("form");
    form.className = "quote-form";

    const price = document.createElement("input");

    price.type = "number";
    price.min = "0.01";
    price.step = "0.01";
    price.placeholder = "Price";
    price.required = true;

    const currency = document.createElement("select");

    for (const code of ["USD", "EUR", "GBP", "INR"]) {
      const option = node("option", code);
      option.value = code;
      currency.append(option);
    }

    const days = document.createElement("input");

    days.type = "number";
    days.min = "0";
    days.placeholder = "Transit days";
    days.required = true;

    const notes = document.createElement("input");

    notes.maxLength = 2000;
    notes.placeholder = "Notes (optional)";

    const submit = node("button", "Send quote");

    submit.type = "submit";

    form.append(price, currency, days, notes, submit);

    form.addEventListener("submit", async (event) => {
      event.preventDefault();

      try {
        await api("/quotes", {
          method: "POST",
          body: {
            shipment_id: shipment.id,
            price: Number(price.value),
            currency: currency.value,
            transit_days: Number(days.value),
            notes: notes.value
          }
        });

        toast("Quote sent");
        await refresh();
      } catch (error) {
        toast(error.message);
      }
    });

    card.append(form);
    list.append(card);
  }
}

// QUOTES
function renderQuotes(quotes, shipments) {
  const list = $("quotes");
  list.replaceChildren();

  if (!quotes.length) {
    list.append(node("p", "No quotes yet."));
    return;
  }

  const shipmentById = new Map(
    shipments.map((shipment) => [shipment.id, shipment])
  );

  for (const quote of quotes) {
    const card = node("article", "", "data-card");

    const shipment = shipmentById.get(quote.shipment_id);

    card.append(
      node(
        "strong",
        `${shipment ? shipment.reference : `Shipment #${quote.shipment_id}`} · ${quote.currency} ${quote.price}`
      ),
      node(
        "p",
        `${quote.transit_days} transit days · Forwarder #${quote.forwarder_id} · ${quote.status}`
      )
    );

    if (quote.notes) {
      card.append(node("p", quote.notes));
    }

    if (user.role === "shipper" && quote.status === "Pending") {
      const accept = node(
        "button",
        "Accept quote",
        "secondary"
      );

      accept.type = "button";

      accept.addEventListener("click", async () => {
        try {
          await api(`/quotes/${quote.id}/accept`, {
            method: "POST"
          });

          toast("Quote accepted");
          await refresh();
        } catch (error) {
          toast(error.message);
        }
      });

      card.append(accept);
    }

    list.append(card);
  }
}

// DOCUMENTS
function renderDocuments(documents) {
  const list = $("docs");
  list.replaceChildren();

  if (!documents.length) {
    list.append(node("p", "No documents uploaded."));
    return;
  }

  for (const fileRecord of documents) {
    const download = node(
      "button",
      `Download ${fileRecord.filename}`,
      "text-button"
    );

    download.type = "button";

    download.addEventListener("click", async () => {
      try {
        const response = await fetch(
          `${API_BASE}/documents/${fileRecord.id}`,
          {
            headers: {
              Authorization: `Bearer ${token}`
            }
          }
        );

        if (!response.ok) {
          throw new Error("Unable to download document");
        }

        const blob = await response.blob();

        const url = URL.createObjectURL(blob);

        const link = window.document.createElement("a");

        link.href = url;
        link.download = fileRecord.filename;

        window.document.body.append(link);

        link.click();
        link.remove();

        window.setTimeout(() => {
          URL.revokeObjectURL(url);
        }, 1000);

      } catch (error) {
        toast(error.message);
      }
    });

    list.append(download);
  }
}

// MESSAGES
function renderMessages(messages) {
  const list = $("messages");
  list.replaceChildren();

  if (!messages.length) {
    list.append(node("p", "No messages yet."));
    return;
  }

  for (const message of messages) {
    list.append(
      node(
        "p",
        `#${message.sender_id} → #${message.receiver_id}: ${message.body}`,
        "message-item"
      )
    );
  }
}

// REFRESH USER DASHBOARD
async function refresh() {
  if (!token || !user) {
    setSignedOutView();
    return;
  }

  setSignedInView();

  try {
    user = await api("/me");

    localStorage.setItem("cb_user", JSON.stringify(user));

    setSignedInView();

    const requests = [
      api("/shipments"),
      api("/quotes"),
      api("/documents"),
      api("/messages"),
      api("/dashboard")
    ];

    if (user.role === "forwarder") {
      requests.push(api("/shipments/open"));
    }

    const [
      shipments,
      quotes,
      documents,
      messages,
      dashboard,
      openShipments = []
    ] = await Promise.all(requests);

    renderShipments(shipments);
    renderQuotes(quotes, shipments);
    renderDocuments(documents);
    renderMessages(messages);

    $("dashboard").textContent =
      `Your active shipment count: ${dashboard.shipments ?? 0}`;

    if (user.role === "forwarder") {
      renderOpenShipments(openShipments);
    }

  } catch (error) {
    if (
      error.message === "Sign in required" ||
      error.message === "Invalid token" ||
      error.message === "User not found"
    ) {
      logout();
    }

    toast(error.message);
  }
}

// SEARCH FORWARDERS
async function loadForwarders() {
  try {
    const query = new URLSearchParams({
      q: $("search").value.trim(),
      mode: $("mode").value
    });

    const forwarders = await api(`/forwarders?${query}`);

    const list = $("results");
    list.replaceChildren();

    if (!forwarders.length) {
      list.append(node("p", "No forwarder profiles found."));
      return;
    }

    for (const forwarder of forwarders) {
      const card = node("article", "", "forwarder");

      card.append(
        node("strong", forwarder.company_name),
        node(
          "p",
          `${forwarder.description || "Freight forwarding services"} · ${forwarder.modes} · ${forwarder.lanes}`
        ),
        node("small", forwarder.services)
      );

      const contact = node(
        "button",
        "Message forwarder",
        "secondary"
      );

      contact.type = "button";

      contact.addEventListener("click", () => {
        if (!token) {
          showModal("login");
          return;
        }

        $("recipient").value = forwarder.user_id;
        $("message").focus();

        $("workspace").scrollIntoView({
          behavior: "smooth"
        });
      });

      card.append(contact);
      list.append(card);
    }

  } catch (error) {
    toast(error.message);
  }
}

// FORWARDER PROFILE
async function loadProfile() {
  if (!token || !user || user.role !== "forwarder") {
    return;
  }

  try {
    const profile = await api("/forwarders/profile");

    for (const field of [
      "company_name",
      "description",
      "modes",
      "lanes",
      "services"
    ]) {
      $(field).value = profile[field] || "";
    }

  } catch (error) {
    toast(error.message);
  }
}

// LOGOUT
function logout() {
  token = null;
  user = null;

  localStorage.removeItem("cb_token");
  localStorage.removeItem("cb_user");

  setSignedOutView();

  toast("Signed out");
}

// LOGIN AND SIGNUP BUTTONS
for (const id of ["loginBtn", "workspaceLogin"]) {
  $(id).addEventListener("click", () => {
    showModal("login");
  });
}

for (const id of ["signupBtn", "heroSignup"]) {
  $(id).addEventListener("click", () => {
    showModal("register");
  });
}

$("close").addEventListener("click", () => {
  $("modal").classList.remove("show");
});

$("logoutBtn").addEventListener("click", logout);

// AUTHENTICATION FORM
$("authForm").addEventListener("submit", async (event) => {
  event.preventDefault();

  const payload = {
    email: $("email").value.trim(),
    password: $("password").value
  };

  try {
    if (authMode === "register") {
      payload.name = $("name").value.trim();
      payload.company = $("company").value.trim();
      payload.role = $("role").value;

      await api("/auth/register", {
        method: "POST",
        body: payload
      });

      toast("Account created. Please log in.");

      showModal("login");

      $("email").value = payload.email;

    } else {
      const result = await api("/auth/login", {
        method: "POST",
        body: payload
      });

      token = result.access_token;
      user = result.user;

      localStorage.setItem("cb_token", token);
      localStorage.setItem("cb_user", JSON.stringify(user));

      $("modal").classList.remove("show");

      toast(`Welcome, ${user.name}`);

      await refresh();
      await loadProfile();
      await loadForwarders();
    }

  } catch (error) {
    $("error").textContent = error.message;
  }
});

// CREATE SHIPMENT
$("shipmentForm").addEventListener("submit", async (event) => {
  event.preventDefault();

  try {
    const shipment = await api("/shipments", {
      method: "POST",
      body: {
        title: $("shipmentTitle").value.trim(),
        origin: $("shipmentOrigin").value.trim(),
        destination: $("shipmentDestination").value.trim(),
        mode: $("shipmentMode").value
      }
    });

    $("shipmentForm").reset();

    $("createdReference").textContent =
      `Tracking reference: ${shipment.reference}`;

    toast("Shipment created");

    await refresh();

  } catch (error) {
    toast(error.message);
  }
});

// SAVE FORWARDER PROFILE
$("profileForm").addEventListener("submit", async (event) => {
  event.preventDefault();

  const body = {};

  for (const field of [
    "company_name",
    "description",
    "modes",
    "lanes",
    "services"
  ]) {
    body[field] = $(field).value.trim();
  }

  try {
    await api("/forwarders/profile", {
      method: "POST",
      body
    });

    toast("Forwarder profile saved");

    await loadForwarders();

  } catch (error) {
    toast(error.message);
  }
});

// SEARCH EVENTS
$("searchBtn").addEventListener("click", loadForwarders);

$("search").addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    loadForwarders();
  }
});

// TRACK SHIPMENT
$("trackBtn").addEventListener("click", async () => {
  const reference = $("ref").value.trim();

  if (!reference) {
    $("trackResult").textContent =
      "Enter a tracking reference.";
    return;
  }

  try {
    const shipment = await api(
      `/track/${encodeURIComponent(reference)}`
    );

    $("trackResult").textContent =
      `${shipment.reference} · ${shipment.title} · ` +
      `${shipment.origin} → ${shipment.destination} · ` +
      `${shipment.status} · ETA: ${shipment.eta}`;

  } catch (error) {
    $("trackResult").textContent = error.message;
  }
});

// UPLOAD DOCUMENT
$("upload").addEventListener("click", async () => {
  const file = $("file").files[0];

  if (!file) {
    toast("Choose a document first.");
    return;
  }

  const form = new FormData();

  form.append("file", file);

  try {
    await api("/documents", {
      method: "POST",
      body: form
    });

    $("file").value = "";

    toast("Document uploaded");

    await refresh();

  } catch (error) {
    toast(error.message);
  }
});

// SEND MESSAGE
$("messageForm").addEventListener("submit", async (event) => {
  event.preventDefault();

  const receiverId = Number($("recipient").value);

  if (!Number.isInteger(receiverId) || receiverId < 1) {
    toast("Enter a valid recipient user ID.");
    return;
  }

  try {
    await api("/messages", {
      method: "POST",
      body: {
        receiver_id: receiverId,
        body: $("message").value.trim()
      }
    });

    $("message").value = "";

    toast("Message sent");

    await refresh();

  } catch (error) {
    toast(error.message);
  }
});

// INITIAL PAGE LOAD
if (token && user) {
  setSignedInView();

  refresh().then(loadProfile);

} else {
  setSignedOutView();
}

loadForwarders();
