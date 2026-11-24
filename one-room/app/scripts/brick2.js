(function () {
  "use strict";

  const resultKey = "jgaos2026gif.brick2DataIntegrity.lastScan.v1";
  const systemState = document.getElementById("systemState");
  const tierList = document.getElementById("tierList");
  const scanForm = document.getElementById("scanForm");
  const downloadPacket = document.getElementById("downloadPacket");
  const copyUsbChecklist = document.getElementById("copyUsbChecklist");
  const copyHumanScript = document.getElementById("copyHumanScript");
  const copyAiScript = document.getElementById("copyAiScript");
  const scanStatus = document.getElementById("scanStatus");
  const researchQueries = document.getElementById("researchQueries");
  const needList = document.getElementById("needList");
  const humanScript = document.getElementById("humanScript");
  const aiScript = document.getElementById("aiScript");
  let brick2System = null;
  let lastScan = null;

  async function requestJson(pathname, options = {}) {
    const response = await fetch(pathname, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const text = await response.text();
    const payload = text ? JSON.parse(text) : null;
    if (!response.ok) throw new Error(payload?.error || response.statusText);
    return payload;
  }

  function formPayload() {
    return Object.fromEntries(new FormData(scanForm).entries());
  }

  function renderTiers(system) {
    tierList.replaceChildren(...(system.leaseTiers || []).map((tier) => {
      const card = document.createElement("article");
      card.className = "tier-card";

      const title = document.createElement("strong");
      title.textContent = `Tier ${tier.tier}: ${tier.name}`;
      const fit = document.createElement("p");
      fit.textContent = tier.customerFit;
      const delivery = document.createElement("p");
      delivery.textContent = `${tier.delivery} / lease terms: ${(tier.leaseTermOptions || []).join(", ")}`;
      const includes = document.createElement("ul");
      (tier.includes || []).forEach((item) => {
        const li = document.createElement("li");
        li.textContent = item;
        includes.appendChild(li);
      });

      card.append(title, fit, delivery, includes);
      return card;
    }));
  }

  function renderScan(scan) {
    lastScan = scan;
    localStorage.setItem(resultKey, JSON.stringify(scan));
      scanStatus.textContent = `${scan.normalized.businessName} / ${scan.researchPlan.location} / ${scan.recommendedTier.name} / owner review required`;

    researchQueries.replaceChildren(...scan.researchPlan.researchQueries.map((query) => {
      const item = document.createElement("li");
      item.textContent = query;
      return item;
    }));

    needList.replaceChildren(...[
      `Recommended lease tier: ${scan.recommendedTier.name}`,
      `Lease boundary: ${scan.boundary}`,
      ...scan.needs.map((need) => `${need.label}: ${need.reason}`),
    ].map((text) => {
      const item = document.createElement("li");
      item.textContent = text;
      return item;
    }));

    humanScript.textContent = [
      ...scan.scripts.aToBPath,
      "",
      scan.scripts.leasePitch,
      "",
      scan.scripts.humanCallScript,
    ].join("\n");
    aiScript.textContent = scan.scripts.aiCallScript;
  }

  function packetPayload() {
    return {
      system: brick2System,
      lastScan,
      usbChecklist: [
        "Create a folder named BRICK2_DATA_INTEGRITY_USB_KIT.",
        "Copy brick2.html, scripts/brick2.js, styles/brick2.css, docs/BRICK2_DATA_INTEGRITY_LEASE_KIT.md, and this packet JSON.",
        "Record owner approval before charging, delivering, dialing, or collecting private records.",
        "Run the business through Verify, Validate, Certify before any claim becomes trusted.",
        "Keep call scripts as prep only until consent and do-not-call review are complete.",
      ],
      exportedAt: new Date().toISOString(),
    };
  }

  function downloadJson() {
    const payload = packetPayload();
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    const scanName = lastScan?.downloadPacket?.filename || "BRICK2_DATA_INTEGRITY_PACKET.json";
    link.href = url;
    link.download = scanName;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    scanStatus.textContent = "Lease packet downloaded locally. USB copy still requires owner review.";
  }

  async function copyText(text, fallbackMessage) {
    await navigator.clipboard.writeText(text);
    scanStatus.textContent = fallbackMessage;
  }

  scanForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    scanStatus.textContent = "Generating local Brick 2 scan...";
    try {
      const scan = await requestJson("/api/brick2-scan", {
        method: "POST",
        body: JSON.stringify(formPayload()),
      });
      renderScan(scan);
    } catch (error) {
      scanStatus.textContent = error.message || "Brick 2 scan failed.";
    }
  });

  downloadPacket.addEventListener("click", downloadJson);
  copyUsbChecklist.addEventListener("click", () => copyText(packetPayload().usbChecklist.join("\n"), "USB checklist copied."));
  copyHumanScript.addEventListener("click", () => copyText(humanScript.textContent, "Human call script copied."));
  copyAiScript.addEventListener("click", () => copyText(aiScript.textContent, "AI-assisted call script copied."));

  requestJson("/api/brick2-data-integrity")
    .then((system) => {
      brick2System = system;
      renderTiers(system);
      systemState.textContent = `${system.leaseModel} / ${system.deliveryModel} / ${system.leaseBoundary}`;
      const saved = localStorage.getItem(resultKey);
      if (saved) {
        try {
          renderScan(JSON.parse(saved));
        } catch (_error) {
          localStorage.removeItem(resultKey);
        }
      }
    })
    .catch((error) => {
      systemState.textContent = error.message || "Brick 2 backend unavailable.";
    });
})();
