const API_BASE = "http://127.0.0.1:8000";

const fileInput = document.getElementById("fileInput");
const extractBtn = document.getElementById("extractBtn");
const statusEl = document.getElementById("status");
const resultBox = document.getElementById("result");
const resultTable = document.getElementById("resultTable");
const historyTableBody = document.querySelector("#historyTable tbody");

const FIELD_LABELS = {
  vendor_name: "Vendor",
  gstin: "GSTIN",
  invoice_number: "Invoice #",
  invoice_date: "Date",
  taxable_amount: "Taxable Amount",
  tax_amount: "Tax Amount",
  total_amount: "Total Amount",
};

// Anything below this confidence gets visually flagged for human review
const LOW_CONFIDENCE_THRESHOLD = 0.6;

extractBtn.addEventListener("click", async () => {
  const file = fileInput.files[0];
  if (!file) {
    statusEl.textContent = "Please choose an image first.";
    return;
  }

  extractBtn.disabled = true;
  statusEl.textContent = "Reading image and extracting fields...";

  const formData = new FormData();
  formData.append("file", file);

  try {
    const res = await fetch(`${API_BASE}/extract`, { method: "POST", body: formData });
    const data = await res.json();

    if (!res.ok) {
      statusEl.textContent = `Error: ${data.detail || "extraction failed"}`;
      return;
    }

    renderResult(data);
    statusEl.textContent = "Done.";
    loadHistory();
  } catch (err) {
    statusEl.textContent = `Could not reach the backend. Is it running on ${API_BASE}?`;
    console.error(err);
  } finally {
    extractBtn.disabled = false;
  }
});

function renderResult(data) {
  resultBox.style.display = "block";
  resultTable.innerHTML = "";

  for (const [key, label] of Object.entries(FIELD_LABELS)) {
    const value = data[key] ?? "—";
    const confidence = data.confidence?.[key] ?? null;
    const row = document.createElement("tr");
    if (confidence !== null && confidence < LOW_CONFIDENCE_THRESHOLD) {
      row.classList.add("low-confidence");
    }
    row.innerHTML = `
      <td><strong>${label}</strong></td>
      <td>${value}</td>
      <td>${confidence !== null ? (confidence * 100).toFixed(0) + "%" : "—"}</td>
    `;
    resultTable.appendChild(row);
  }
}

async function loadHistory() {
  try {
    const res = await fetch(`${API_BASE}/invoices`);
    const invoices = await res.json();
    historyTableBody.innerHTML = "";
    for (const inv of invoices) {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${inv.id}</td>
        <td>${inv.vendor_name ?? "—"}</td>
        <td>${inv.gstin ?? "—"}</td>
        <td>${inv.invoice_number ?? "—"}</td>
        <td>${inv.invoice_date ?? "—"}</td>
        <td>${inv.taxable_amount ?? "—"}</td>
        <td>${inv.tax_amount ?? "—"}</td>
        <td>${inv.total_amount ?? "—"}</td>
      `;
      historyTableBody.appendChild(tr);
    }
  } catch (err) {
    console.error("Could not load history", err);
  }
}

loadHistory();
