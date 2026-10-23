import * as pdfjsLib from 'pdfjs-dist/legacy/build/pdf';
import worker from 'pdfjs-dist/build/pdf.worker?url';

pdfjsLib.GlobalWorkerOptions.workerSrc = worker;

document.addEventListener("DOMContentLoaded", () => {

  const loadBtn = document.getElementById("load-btn");
  const anonymizeBtn = document.getElementById("anonymize-btn");
  const saveBtn = document.getElementById("save-btn");
  const printBtn = document.getElementById("print-btn");
  const resetBtn = document.getElementById("reset-btn");
  const themeBtn = document.getElementById("theme-btn");
  const dictionaryBtn = document.getElementById("dictionary-btn");
  const historyBtn = document.getElementById("history-btn");

  const fileInput = document.getElementById("file-input");
  const canvas = document.getElementById("pdf-render");
  const ctx = canvas.getContext("2d");

  const textContainer = document.getElementById("text-container");
  const searchInput = document.getElementById("search-input");

  const prevBtn = document.getElementById("prev-btn");
  const nextBtn = document.getElementById("next-btn");
  const pageInfo = document.getElementById("page-info");

  let pdfDoc = null;
  let currentPage = 1;

  let searchHistory = [];
  let customDictionary = JSON.parse(localStorage.getItem("dictionary")) || [];

  // 🌙 MODO OSCURO
  const savedTheme = localStorage.getItem('theme');
  if (savedTheme === 'dark') document.body.classList.add('dark');

  themeBtn.onclick = () => {
    document.body.classList.toggle('dark');
    const isDark = document.body.classList.contains('dark');
    localStorage.setItem('theme', isDark ? 'dark' : 'light');
  };

  loadBtn.onclick = () => fileInput.click();

  fileInput.onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const reader = new FileReader();

    reader.onload = async function () {
      const typedarray = new Uint8Array(this.result);
      pdfDoc = await pdfjsLib.getDocument(typedarray).promise;

      currentPage = 1;
      renderPage(currentPage);
    };

    reader.readAsArrayBuffer(file);
  };

  async function renderPage(num) {
    const page = await pdfDoc.getPage(num);

    const containerWidth = canvas.parentElement.clientWidth;
    const viewport = page.getViewport({ scale: 1 });
    const scale = containerWidth / viewport.width;
    const scaledViewport = page.getViewport({ scale });

    canvas.height = scaledViewport.height;
    canvas.width = scaledViewport.width;

    await page.render({
      canvasContext: ctx,
      viewport: scaledViewport
    }).promise;

    pageInfo.textContent = `${num} / ${pdfDoc.numPages}`;

    const textContent = await page.getTextContent();
    const words = textContent.items.map(i => i.str).filter(Boolean);

    textContainer.innerHTML = words
      .map(w => `<span class="word">${w}</span>`)
      .join(" ");
  }

  prevBtn.onclick = () => {
    if (pdfDoc && currentPage > 1) renderPage(--currentPage);
  };

  nextBtn.onclick = () => {
    if (pdfDoc && currentPage < pdfDoc.numPages) renderPage(++currentPage);
  };

  // 🔍 BUSCAR (ENTER)
  searchInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      const term = searchInput.value.toLowerCase().trim();

      if (term && !searchHistory.includes(term)) {
        searchHistory.push(term);
      }

      document.querySelectorAll(".word").forEach(w => {
        w.classList.toggle(
          "highlighted",
          term && w.textContent.toLowerCase().includes(term)
        );
      });
    }
  });

  // 📜 HISTORIAL
  historyBtn.onclick = () => {
    if (searchHistory.length === 0) {
      alert("No hay búsquedas todavía");
      return;
    }
    alert("Historial:\n\n" + searchHistory.join("\n"));
  };

  // 🔒 ANONIMIZAR
  anonymizeBtn.onclick = async () => {
    const text = textContainer.textContent;

    try {
      const res = await fetch("http://127.0.0.1:5000/anonymize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text })
      });

      const data = await res.json();

      textContainer.innerHTML = data.anonymizedText
        .split(" ")
        .map(w => {
          const cleanWord = w.toLowerCase();

          const isRedacted =
            (w.includes("*") || w.includes("X")) &&
            !customDictionary.includes(cleanWord);

          return `<span class="word ${isRedacted ? "redacted" : ""}">${w}</span>`;
        })
        .join(" ");

    } catch {
      alert("Backend no conectado");
    }
  };

  // 📖 DICCIONARIO
  dictionaryBtn.onclick = () => {
    const redacted = document.querySelectorAll(".redacted");

    if (redacted.length === 0) {
      alert("No hay palabras para añadir");
      return;
    }

    const nuevas = [];

    redacted.forEach(el => {
      const word = el.textContent.toLowerCase().trim();

      if (!customDictionary.includes(word)) {
        customDictionary.push(word);
        nuevas.push(word);
      }

      el.classList.remove("redacted");
    });

    localStorage.setItem("dictionary", JSON.stringify(customDictionary));

    alert(
      nuevas.length
        ? "Añadidas:\n\n" + nuevas.join("\n")
        : "Ya estaban en el diccionario"
    );
  };

  saveBtn.onclick = () => {
    const blob = new Blob([textContainer.textContent], { type: "text/plain" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "anonimizado.txt";
    a.click();
  };

  printBtn.onclick = () => {
    const w = window.open("", "_blank");
    w.document.write(`<pre>${textContainer.textContent}</pre>`);
    w.print();
  };

  resetBtn.onclick = () => {
    document.querySelectorAll(".word").forEach(w => {
      w.classList.remove("highlighted");
    });
    searchInput.value = "";
  };

  document.addEventListener("contextmenu", function (e) {
  const selectedText = window.getSelection().toString().trim();

  if (selectedText.length > 0) {
    e.preventDefault();

    const confirmAdd = confirm(`¿Añadir "${selectedText}" al diccionario?`);

    if (confirmAdd) {
      fetch("http://localhost:5000/add-to-dictionary", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({ word: selectedText })
      })
      .then(() => alert("Añadido al diccionario ✅"));
    }
  }
});

});