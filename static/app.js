const form = document.querySelector("#kundali-form");
const chatForm = document.querySelector("#chat-form");
const chatQuestion = document.querySelector("#chat-question");
const chatMessages = document.querySelector("#chat-messages");
const errorBox = document.querySelector("#form-error");
const placeSearch = document.querySelector("#place-search");
const placeResults = document.querySelector("#place-results");

const fields = {
  name: document.querySelector("#name"),
  date: document.querySelector("#date"),
  time: document.querySelector("#time"),
  place: document.querySelector("#place"),
  lat: document.querySelector("#lat"),
  lon: document.querySelector("#lon"),
  timezoneOffset: document.querySelector("#timezone_offset"),
  forecastYear: document.querySelector("#forecast_year"),
};

const housePositions = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];

async function fetchPlaces(query) {
  const response = await fetch(`/api/places?q=${encodeURIComponent(query)}`);
  if (!response.ok) return [];
  const data = await response.json();
  return data.places || [];
}

function renderPlaceResults(places) {
  placeResults.innerHTML = "";
  places.forEach((place) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "place-option";
    const label = place.display_name || `${place.hindi} / ${place.name}`;
    const source = place.source === "openstreetmap" ? "OpenStreetMap" : "Local";
    button.innerHTML = `<strong>${place.hindi} / ${place.name}</strong><span>${label} · ${source} · ${place.lat}, ${place.lon}</span>`;
    button.addEventListener("click", () => {
      fields.place.value = place.display_name || `${place.name}, ${place.state}`;
      fields.lat.value = place.lat;
      fields.lon.value = place.lon;
      fields.timezoneOffset.value = place.timezone_offset;
      placeSearch.value = `${place.hindi} / ${place.name}`;
      placeResults.innerHTML = "";
    });
    placeResults.appendChild(button);
  });
}

let placeTimer = null;
let currentPayload = null;
placeSearch.addEventListener("input", () => {
  clearTimeout(placeTimer);
  placeTimer = setTimeout(async () => {
    const places = await fetchPlaces(placeSearch.value);
    renderPlaceResults(places);
  }, 180);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorBox.textContent = "";

  const payload = buildPayload();
  currentPayload = payload;

  try {
    const response = await fetch("/api/kundali", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "कुंडली नहीं बन सकी");
    renderKundali(data);
  } catch (error) {
    errorBox.textContent = error.message;
  }
});

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = chatQuestion.value.trim();
  if (!question) return;
  const payload = buildPayload();
  currentPayload = payload;
  addChatMessage("user", question);
  const loader = addChatLoader();
  chatQuestion.value = "";

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ kundali: payload, question }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "उत्तर नहीं मिल सका");
    loader.remove();
    addChatMessage("bot", data.answer, data.evidence);
  } catch (error) {
    loader.remove();
    addChatMessage("bot", error.message);
  }
});

document.querySelectorAll(".quick-questions button").forEach((button) => {
  button.addEventListener("click", () => {
    chatQuestion.value = button.textContent;
    chatForm.dispatchEvent(new Event("submit"));
  });
});

function buildPayload() {
  return {
    name: fields.name.value.trim(),
    date: fields.date.value,
    time: fields.time.value,
    place: fields.place.value || placeSearch.value.trim(),
    lat: Number(fields.lat.value),
    lon: Number(fields.lon.value),
    timezone_offset: Number(fields.timezoneOffset.value),
    forecast_year: Number(fields.forecastYear.value),
  };
}

function renderKundali(data) {
  document.querySelector("#result-name").textContent = data.person.name;
  document.querySelector("#result-meta").innerHTML = [
    data.person.place,
    `${data.person.date} · ${data.person.time}`,
    `${data.person.latitude}, ${data.person.longitude}`,
  ].join("<br />");
  document.querySelector("#lagna").textContent = `${data.summary.lagna} ${data.summary.lagnaDegree}°`;
  document.querySelector("#rashi").textContent = data.summary.rashi;
  document.querySelector("#nakshatra").textContent = `${data.summary.nakshatra}, चरण ${data.summary.pada}`;
  document.querySelector("#ayanamsa").textContent = `${data.summary.ayanamsa} · ${data.summary.zodiac}`;
  document.querySelector("#phaladesh-overview").textContent = data.phaladesh.overview;
  document.querySelector("#phaladesh-health").textContent = data.phaladesh.health;
  document.querySelector("#phaladesh-wealth").textContent = data.phaladesh.wealth;
  document.querySelector("#phaladesh-marriage").textContent = data.phaladesh.marriage;
  document.querySelector("#phaladesh-dasha").textContent = data.phaladesh.dasha;
  document.querySelector("#phaladesh-gochar").textContent = data.phaladesh.gochar;
  document.querySelector("#phaladesh-navamsa").textContent = data.phaladesh.navamsa;
  document.querySelector("#phaladesh-disclaimer").textContent = data.phaladesh.disclaimer;

  renderChart(data.houses);
  renderPlanetTable(data.planets);
  renderHouseList(data.houses);
  renderYogas(data.yogas);
  renderDasha(data.dasha);
  renderMonthlyForecast(data.monthlyForecast);
}

function renderChart(houses) {
  const chart = document.querySelector("#chart");
  chart.innerHTML = `<div class="diamond"></div>`;
  housePositions.forEach((houseNumber) => {
    const house = houses.find((item) => item.house === houseNumber);
    const cell = document.createElement("div");
    cell.className = `house-cell h${houseNumber}`;
    cell.innerHTML = `
      <div class="house-num">भाव ${house.house}</div>
      <div class="house-sign">${house.sign}</div>
      <div class="house-planets">${house.planets.join("<br>") || "&nbsp;"}</div>
    `;
    chart.appendChild(cell);
  });
}

function renderPlanetTable(planets) {
  const table = document.querySelector("#planet-table");
  table.innerHTML = "";
  planets.forEach((planet) => {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>${planet.name}${planet.retrograde ? " वक्री" : ""}</td>
      <td>${planet.sign}</td>
      <td>${planet.house}</td>
      <td>${planet.degree}°</td>
    `;
    table.appendChild(row);
  });
}

function renderHouseList(houses) {
  const list = document.querySelector("#house-list");
  list.innerHTML = "";
  houses.forEach((house) => {
    const item = document.createElement("article");
    item.className = "house-card";
    item.innerHTML = `
      <strong>भाव ${house.house}: ${house.sign}</strong>
      <span>${house.planets.join(", ") || "कोई ग्रह नहीं"}</span>
    `;
    list.appendChild(item);
  });
}

function renderYogas(yogas) {
  const list = document.querySelector("#yoga-list");
  list.innerHTML = "";
  yogas.forEach((yoga) => {
    const tag = document.createElement("span");
    tag.className = "tag";
    tag.title = yoga.description;
    tag.innerHTML = `${yoga.name} <small>${yoga.strength}</small>`;
    list.appendChild(tag);
  });
}

function renderDasha(dasha) {
  const box = document.querySelector("#dasha-box");
  box.innerHTML = `
    <strong>${dasha.currentMahadasha}</strong><br>
    जन्म दशा: ${dasha.birthMahadasha}<br>
    उम्र: ${dasha.currentAgeYears} वर्ष<br>
    अवधि: ${dasha.currentPeriod.startAge} से ${dasha.currentPeriod.endAge} वर्ष
  `;
}

function renderMonthlyForecast(forecast) {
  document.querySelector("#monthly-range").textContent = `${forecast.from} से ${forecast.to}`;
  const list = document.querySelector("#monthly-list");
  list.innerHTML = "";
  forecast.months.forEach((month) => {
    const item = document.createElement("article");
    const toneClass = month.tone === "सावधानी" ? "caution" : month.tone === "मिश्रित" ? "mixed" : "";
    item.className = "month-card";
    item.innerHTML = `
      <div class="month-title">
        <strong>${month.title}</strong>
        <span class="tone ${toneClass}">${month.tone}</span>
      </div>
      <p>${month.summary}</p>
      <ul>
        ${month.transitHighlights.map((line) => `<li>${line}</li>`).join("")}
      </ul>
    `;
    list.appendChild(item);
  });
}

function addChatMessage(type, text, evidence = []) {
  const message = document.createElement("div");
  message.className = `chat-message ${type}`;
  const evidenceHtml = evidence.length
    ? `<ul>${evidence.map((line) => `<li>${line}</li>`).join("")}</ul>`
    : "";
  message.innerHTML = `<div>${text}</div>${evidenceHtml}`;
  chatMessages.appendChild(message);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function addChatLoader() {
  const message = document.createElement("div");
  message.className = "chat-message bot";
  message.setAttribute("aria-live", "polite");
  message.innerHTML = `
    <div class="typing" aria-label="उत्तर तैयार हो रहा है">
      <span></span><span></span><span></span>
    </div>
  `;
  chatMessages.appendChild(message);
  chatMessages.scrollTop = chatMessages.scrollHeight;
  return message;
}

form.dispatchEvent(new Event("submit"));
