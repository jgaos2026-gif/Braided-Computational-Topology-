(function () {
  "use strict";

  const canvas = document.getElementById("vrCanvas");
  const fallbackScene = document.getElementById("fallbackScene");
  const catalogElement = document.getElementById("brickCatalog");
  const filtersElement = document.getElementById("businessFilters");
  const businessType = document.getElementById("businessType");
  const rentalForm = document.getElementById("rentalForm");
  const selectedBrick = document.getElementById("selectedBrick");
  const rentalBrickId = document.getElementById("rentalBrickId");
  const rentalFeedback = document.getElementById("rentalFeedback");
  const connectionState = document.getElementById("connectionState");
  const sceneState = document.getElementById("sceneState");
  const nodeCount = document.getElementById("nodeCount");
  const enterVr = document.getElementById("enterVr");
  const phoneVr = document.getElementById("phoneVr");
  const worldScene = document.getElementById("worldScene");
  let catalog = [];
  let activeBusiness = "All";
  let placedBricks = [];
  let phoneVrActive = false;

  async function loadJson(path) {
    const response = await fetch(path);
    if (!response.ok) throw new Error(`${path} failed`);
    return response.json();
  }

  function drawDesktopFrame() {
    const context = canvas.getContext("2d");
    const width = canvas.clientWidth * window.devicePixelRatio;
    const height = canvas.clientHeight * window.devicePixelRatio;
    canvas.width = width;
    canvas.height = height;
    context.clearRect(0, 0, width, height);
    context.strokeStyle = "rgba(168, 240, 206, .16)";
    context.lineWidth = 1;
    const viewports = phoneVrActive ? [0.25, 0.75] : [0.5];
    viewports.forEach((viewport) => {
      for (let line = 0; line < 12; line += 1) {
        context.beginPath();
        context.arc(width * viewport, height / 2, Math.min(width / (phoneVrActive ? 2 : 1), height) * (.12 + line * .055), 0, Math.PI * 2);
        context.stroke();
      }
    });
    if (phoneVrActive) {
      context.strokeStyle = "rgba(241, 200, 120, .42)";
      context.beginPath();
      context.moveTo(width / 2, 0);
      context.lineTo(width / 2, height);
      context.stroke();
    }
  }

  function placeBrick(brick) {
    if (!placedBricks.some((item) => item.id === brick.id)) placedBricks.push(brick);
    const eyeBricks = phoneVrActive ? placedBricks.flatMap((item) => [item, item]) : placedBricks;
    fallbackScene.replaceChildren(...eyeBricks.map((item, index) => {
      const element = document.createElement("span");
      element.className = "fallback-node";
      element.dataset.name = item.name;
      element.style.setProperty("--brick-color", item.color);
      const eye = phoneVrActive ? index % 2 : 0;
      const positionIndex = phoneVrActive ? Math.floor(index / 2) : index;
      element.style.left = `${phoneVrActive ? eye * 50 + 25 : 50 + Math.cos(positionIndex * 1.8) * (18 + positionIndex % 3 * 8)}%`;
      element.style.top = `${50 + Math.sin(positionIndex * 1.8) * (18 + positionIndex % 3 * 7)}%`;
      return element;
    }));
    nodeCount.textContent = `${placedBricks.length} Bricks placed`;
    sceneState.textContent = `${brick.name} placed in world`;
  }

  function selectBrick(brick) {
    rentalBrickId.value = brick.id;
    selectedBrick.textContent = `${brick.name} selected / $${brick.rate} per day / ${brick.capacity}`;
    businessType.value = brick.business;
    document.querySelectorAll(".brick-card").forEach((card) => card.classList.toggle("selected", card.dataset.id === brick.id));
    placeBrick(brick);
  }

  function renderCatalog() {
    const visibleBricks = catalog.filter((brick) => activeBusiness === "All" || brick.business === activeBusiness);
    catalogElement.replaceChildren(...visibleBricks.map((brick) => {
      const card = document.createElement("article");
      card.className = "brick-card";
      card.dataset.id = brick.id;
      card.style.setProperty("--brick-color", brick.color);
      card.innerHTML = `<div><p class="eyebrow">${brick.business}</p><h3>${brick.name}</h3><p>${brick.description}</p></div><div><div class="brick-meta"><span>${brick.size}</span><span>${brick.capacity}</span></div><button class="button secondary" type="button">Place in world</button></div>`;
      card.querySelector("button").addEventListener("click", () => selectBrick(brick));
      return card;
    }));
  }

  function renderFilters() {
    const businesses = ["All", ...new Set(catalog.map((brick) => brick.business))];
    filtersElement.replaceChildren(...businesses.map((business) => {
      const button = document.createElement("button");
      button.className = `filter-button${business === activeBusiness ? " active" : ""}`;
      button.type = "button";
      button.textContent = business;
      button.addEventListener("click", () => { activeBusiness = business; renderFilters(); renderCatalog(); });
      return button;
    }));
    businessType.replaceChildren(...businesses.filter((business) => business !== "All").map((business) => new Option(business, business)));
  }

  function togglePhoneVr() {
    phoneVrActive = !phoneVrActive;
    worldScene.classList.toggle("phone-vr", phoneVrActive);
    phoneVr.textContent = phoneVrActive ? "Exit Phone VR" : "Phone VR";
    sceneState.textContent = phoneVrActive ? "Phone VR split view active" : "Desktop world ready";
    drawDesktopFrame();
    if (phoneVrActive && window.DeviceOrientationEvent) {
      window.addEventListener("deviceorientation", () => { sceneState.textContent = "Phone VR orientation linked"; }, { once: true });
    }
  }

  async function submitRental(event) {
    event.preventDefault();
    rentalFeedback.textContent = "Sending request...";
    const response = await fetch("/api/rentals", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ brickId: rentalBrickId.value, businessType: businessType.value, requestedDays: Number(document.getElementById("requestedDays").value), contactEmail: document.getElementById("contactEmail").value }) });
    const payload = await response.json();
    rentalFeedback.textContent = response.ok ? `Request ${payload.rental.id} received. Owner approval is required.` : payload.error;
  }

  async function enterImmersiveMode() {
    if (!navigator.xr) { sceneState.textContent = "WebXR unavailable; desktop world active"; return; }
    if (!await navigator.xr.isSessionSupported("immersive-vr")) { sceneState.textContent = "Headset not detected; desktop world active"; return; }
    const session = await navigator.xr.requestSession("immersive-vr", { optionalFeatures: ["local-floor"] });
    sceneState.textContent = "Immersive world active";
    session.addEventListener("end", () => { sceneState.textContent = "Desktop world ready"; });
  }

  enterVr.addEventListener("click", () => enterImmersiveMode().catch(() => { sceneState.textContent = "VR session unavailable"; }));
  phoneVr.addEventListener("click", togglePhoneVr);
  rentalForm.addEventListener("submit", (event) => submitRental(event).catch(() => { rentalFeedback.textContent = "Rental service unavailable. Try again."; }));
  window.addEventListener("resize", drawDesktopFrame);
  drawDesktopFrame();
  Promise.all([loadJson("/api/brick-catalog"), loadJson("/api/topology"), loadJson("/api/vr-manifest")]).then(([brickData, topology, manifest]) => {
    catalog = brickData.catalog || [];
    renderFilters();
    renderCatalog();
    connectionState.textContent = `Universal braid connected / ${manifest.capabilities.join(" + ")} / ${catalog.length} modular Bricks ready / ${topology.nodes.length} OASIS nodes online`;
  }).catch(() => {
    connectionState.textContent = "Backend unavailable / desktop world active";
    sceneState.textContent = "Waiting for backend";
  });
})();