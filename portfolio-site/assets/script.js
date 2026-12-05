// Mobile navigation toggle
const navToggle = document.getElementById("navToggle");
const navLinks = document.getElementById("navLinks");

if (navToggle && navLinks) {
  navToggle.addEventListener("click", () => {
    const isOpen = navLinks.classList.toggle("open");
    navToggle.setAttribute("aria-expanded", String(isOpen));
  });
}

// Live GST Calculator Demo
const calcAmount = document.getElementById("calcAmount");
const calcRate = document.getElementById("calcRate");
const calcType = document.getElementById("calcType");

const outCgst = document.getElementById("outCgst");
const outSgst = document.getElementById("outSgst");
const outIgst = document.getElementById("outIgst");
const outTotal = document.getElementById("outTotal");

function formatINR(num) {
  return "\u20B9" + num.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

function updateGstDemo() {
  if (!calcAmount || !calcRate || !calcType) return;
  const amount = Math.max(0, parseFloat(calcAmount.value) || 0);
  const rate = parseFloat(calcRate.value) || 0;
  const isInter = calcType.value === "inter";

  const totalTax = (amount * rate) / 100;
  const cgst = isInter ? 0 : totalTax / 2;
  const sgst = isInter ? 0 : totalTax / 2;
  const igst = isInter ? totalTax : 0;
  const grandTotal = amount + totalTax;

  outCgst.textContent = formatINR(cgst);
  outSgst.textContent = formatINR(sgst);
  outIgst.textContent = formatINR(igst);
  outTotal.textContent = formatINR(grandTotal);
}

if (calcAmount && calcRate && calcType) {
  calcAmount.addEventListener("input", updateGstDemo);
  calcRate.addEventListener("change", updateGstDemo);
  calcType.addEventListener("change", updateGstDemo);
  updateGstDemo();
}

// UI Preview Tabs
const tabButtons = document.querySelectorAll(".tab-btn");
const tabPanels = document.querySelectorAll(".tab-panel");

tabButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    const target = btn.getAttribute("data-tab");
    tabButtons.forEach((b) => b.classList.remove("active"));
    tabPanels.forEach((p) => p.classList.remove("active"));

    btn.classList.add("active");
    const panel = document.getElementById(`tab-${target}`);
    if (panel) panel.classList.add("active");
  });
});
