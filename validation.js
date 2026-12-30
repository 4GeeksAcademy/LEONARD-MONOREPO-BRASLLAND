// Rules, options and messages come from the website briefing (content/contexts/01-web-fundamentals).
const LOCATIONS = {
  Colombia: {
    "Medellín": ["Brasaland El Poblado", "Brasaland Laureles", "Brasaland Envigado", "Brasaland Sabaneta"],
    "Bogotá": ["Brasaland Usaquén", "Brasaland Chapinero", "Brasaland Zona Rosa"],
    Cali: ["Brasaland Granada", "Brasaland Ciudad Jardín", "Brasaland Unicentro"],
  },
  "United States": {
    Miami: ["Brasaland Brickell", "Brasaland Coral Gables"],
    Orlando: ["Brasaland Downtown", "Brasaland International Drive"],
  },
};

const MINIMUM_AGE = 18;

const form = document.getElementById("registration-form");
const summary = document.getElementById("form-summary");
const success = document.getElementById("success");
const country = document.getElementById("country");
const city = document.getElementById("city");
const favoriteLocation = document.getElementById("favorite-location");

function isAdult(value) {
  const [year, month, day] = value.split("-").map(Number);
  const today = new Date();
  const eighteenthBirthday = new Date(year + MINIMUM_AGE, month - 1, day);
  return year >= 1900 && eighteenthBirthday <= today;
}

function isPhone(value) {
  if (!/^\+[\d\s()-]+$/.test(value)) return false;
  const digits = value.replace(/\D/g, "");
  // Colombia: 10-digit mobiles, and landlines written as in the briefing (+57 4 123 4567).
  return /^57(\d{8}|\d{10})$/.test(digits) || /^1\d{10}$/.test(digits);
}

const RULES = {
  "full-name": [(input) => /^\p{L}[\p{L}'’.-]*(\s+\p{L}[\p{L}'’.-]*)+$/u.test(input.value.trim()), "Enter your full name (first and last name)"],
  email: [(input) => /^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/.test(input.value.trim()), "Enter a valid email (example: name@email.com)"],
  phone: [(input) => isPhone(input.value.trim()), "Phone must include country code (example: +57 300 123 4567 or +1 305 123 4567)"],
  "date-of-birth": [(input) => Boolean(input.value) && isAdult(input.value), "You must be 18 or older to register for Brasa Points"],
  country: [(input) => Boolean(input.value), "Select your country"],
  city: [(input) => Boolean(input.value), "Select your city"],
  "found-us": [(input) => Boolean(input.value), "Tell us how you found Brasaland"],
  terms: [(input) => input.checked, "You must accept the Brasa Points program terms to continue"],
};

function showError(id, message) {
  document.getElementById(`${id}-error`).textContent = message;
  const input = document.getElementById(id);
  if (message) input.setAttribute("aria-invalid", "true");
  else input.removeAttribute("aria-invalid");
}

function validateField(id) {
  const [isValid, message] = RULES[id];
  const valid = isValid(document.getElementById(id));
  showError(id, valid ? "" : message);
  return valid;
}

function fillSelect(select, options, placeholder) {
  select.replaceChildren(new Option(placeholder, ""), ...options.map((option) => new Option(option, option)));
  select.disabled = options.length === 0;
}

function updateFavoriteLocations() {
  const options = LOCATIONS[country.value]?.[city.value] ?? [];
  fillSelect(favoriteLocation, options, options.length ? "Select a location" : "Select your city first");
}

function updateCities() {
  const options = Object.keys(LOCATIONS[country.value] ?? {});
  fillSelect(city, options, options.length ? "Select your city" : "Select your country first");
  showError("city", "");
  updateFavoriteLocations();
}

function updateSummary() {
  if (summary.textContent && !form.querySelector("[aria-invalid]")) summary.textContent = "";
}

country.addEventListener("change", updateCities);
city.addEventListener("change", updateFavoriteLocations);

for (const id of Object.keys(RULES)) {
  const input = document.getElementById(id);
  input.addEventListener("blur", (event) => {
    // Leaving an untouched field is not a mistake yet, and neither is reaching for "Clear form".
    if (event.relatedTarget?.type === "reset") return;
    if (input.type === "checkbox" || !input.value) return;
    validateField(id);
    updateSummary();
  });
  input.addEventListener(input.matches("select, [type=checkbox]") ? "change" : "input", () => {
    if (input.hasAttribute("aria-invalid")) validateField(id);
    updateSummary();
  });
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  success.hidden = true;
  const invalid = Object.keys(RULES).filter((id) => !validateField(id));
  if (invalid.length) {
    summary.textContent = invalid.length === 1 ? "Correct 1 field to continue." : `Correct ${invalid.length} fields to continue.`;
    const first = invalid.map((id) => document.getElementById(id)).find((input) => !input.disabled);
    first.focus();
    return;
  }
  // The submission is simulated: nothing is sent or stored.
  form.reset();
  success.hidden = false;
  success.focus();
});

form.addEventListener("reset", () => {
  summary.textContent = "";
  success.hidden = true;
  for (const id of Object.keys(RULES)) showError(id, "");
  // The browser restores the selects after this event, so the dependent lists are emptied then.
  setTimeout(updateCities);
});
