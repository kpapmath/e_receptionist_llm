"use strict";

const keyboard = document.getElementById("keyboard");
const keyboardToggle = document.getElementById("keyboard-toggle");
const keyboardInput = document.getElementById("message");

const keyboardLayouts = {
  en: ["qwertyuiop", "asdfghjkl", "zxcvbnm"],
  el: ["ςερτυθιοπ", "ασδφγηξκλ", "ζχψωβνμ", "άέήίόύώϊϋΐΰ"],
  de: ["qwertzuiopü", "asdfghjklöä", "yxcvbnmß"],
  fr: ["azertyuiop", "qsdfghjklm", "wxcvbn", "àâæçéèêëîïôœ", "ùûüÿ"],
  it: ["qwertyuiop", "asdfghjkl", "zxcvbnm", "àèéìòóù"],
  nl: ["qwertyuiop", "asdfghjkl", "zxcvbnm", "áéíóúàèëïöü"],
  pl: ["qwertyuiop", "asdfghjkl", "zxcvbnm", "ąćęłńóśźż"],
  ro: ["qwertyuiop", "asdfghjkl", "zxcvbnm", "ăâîșț"],
  bg: ["явертъуиопшщ", "асдфгхйкл", "зьцжбнмчю"],
  sr: ["qwertzuiop", "asdfghjkl", "yxcvbnm", "čćđšž"],
};
const keyboardLabels = {
  en: ["On-screen keyboard", "Shift", "Space", "Backspace"],
  el: ["Πληκτρολόγιο οθόνης", "Κεφαλαία", "Διάστημα", "Διαγραφή"],
  de: ["Bildschirmtastatur", "Umschalt", "Leertaste", "Rücktaste"],
  fr: ["Clavier visuel", "Majuscule", "Espace", "Effacer"],
  it: ["Tastiera su schermo", "Maiuscole", "Spazio", "Cancella"],
  nl: ["Schermtoetsenbord", "Hoofdletters", "Spatie", "Wissen"],
  pl: ["Klawiatura ekranowa", "Wielka litera", "Spacja", "Usuń"],
  ro: ["Tastatură pe ecran", "Majuscule", "Spațiu", "Șterge"],
  bg: ["Екранна клавиатура", "Главни букви", "Интервал", "Изтриване"],
  sr: ["Tastatura na ekranu", "Veliko slovo", "Razmak", "Brisanje"],
};

let keyboardLanguage = "en";
let keyboardShift = false;

function updateKeyboardLanguage(language) {
  keyboardLanguage = Object.hasOwn(keyboardLayouts, language) ? language : "en";
  const [label, shift, space, backspace] = keyboardLabels[keyboardLanguage];
  keyboardToggle.title = label;
  keyboardToggle.setAttribute("aria-label", label);
  if (keyboard.hidden) return;

  keyboardShift = false;
  const rows = ["1234567890", ...keyboardLayouts[keyboardLanguage], ".,?!-'/:@"];
  const controls = [
    { key: "shift", text: "⇧", label: shift },
    { key: "space", text: space, label: space },
    { key: "backspace", text: "⌫", label: backspace },
  ];
  const keys = rows.map((row) => Array.from(row, (char) => ({ key: char, text: char })));
  keyboard.style.setProperty("--kb-rows", String(rows.length + 1)); // key text sized to fit the row height
  keyboard.replaceChildren(...[...keys, controls].map((row) => {
    const element = document.createElement("div");
    element.className = "keyboard-row";
    for (const { key, text, label } of row) {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "keyboard-key";
      button.dataset.key = key;
      button.textContent = text;
      if (label) button.setAttribute("aria-label", label);
      if (key === "shift") button.setAttribute("aria-pressed", "false");
      element.append(button);
    }
    return element;
  }));
}

function setKeyboardShift(shift) {
  keyboardShift = shift;
  keyboard.querySelector('[data-key="shift"]').setAttribute("aria-pressed", String(shift));
  for (const key of keyboard.querySelectorAll(".keyboard-key")) {
    const char = key.dataset.key;
    if (char.length === 1) key.textContent = shift ? char.toLocaleUpperCase(keyboardLanguage) : char;
  }
}

function showKeyboard(open) {
  keyboard.hidden = !open;
  keyboardToggle.setAttribute("aria-expanded", String(open));
  if (open) {
    keyboardInput.setAttribute("inputmode", "none");
    updateKeyboardLanguage(keyboardLanguage);
  } else {
    keyboardInput.removeAttribute("inputmode");
  }
}

keyboardToggle.addEventListener("click", () => showKeyboard(keyboard.hidden));
keyboardInput.addEventListener("click", () => {
  if (keyboard.hidden) showKeyboard(true);
});
keyboard.addEventListener("pointerdown", (event) => {
  if (event.target.closest(".keyboard-key")) event.preventDefault();
});
keyboard.addEventListener("click", (event) => {
  const button = event.target.closest(".keyboard-key");
  if (!button) return;
  const key = button.dataset.key;
  if (key === "shift") {
    setKeyboardShift(!keyboardShift);
    return;
  }

  let start = keyboardInput.selectionStart;
  const end = keyboardInput.selectionEnd;
  const value = keyboardInput.value;
  let inserted = "";
  if (key === "backspace") {
    if (start === end && start > 0) {
      start -= Array.from(value.slice(0, start)).pop().length;
    }
  } else {
    inserted = key === "space" ? " " : button.textContent;
  }
  if (value.length - (end - start) + inserted.length > keyboardInput.maxLength) return;
  keyboardInput.setRangeText(inserted, start, end, "end");
  keyboardInput.dispatchEvent(new Event("input", { bubbles: true }));
  if (event.detail > 0) keyboardInput.focus();
  if (keyboardShift && key !== "backspace" && key !== "space") setKeyboardShift(false);
});

document.getElementById("ask").addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !keyboard.hidden) {
    showKeyboard(false);
    keyboardToggle.focus();
  }
});
