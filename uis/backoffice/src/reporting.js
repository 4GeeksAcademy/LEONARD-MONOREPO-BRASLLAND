import '@fontsource/dm-sans/latin-400.css';
import '@fontsource/dm-sans/latin-500.css';
import '@fontsource/dm-sans/latin-600.css';
import '@fontsource/space-grotesk/latin-600.css';
import { createIcons, Flame, MapPin } from 'lucide';
import { requireSession, sessionFetch } from './auth.js';

const DAY = 24 * 60 * 60 * 1000;
const element = identifier => document.getElementById(identifier);
const longDate = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

// Each country is a separate table because pesos and dollars are never added together.
const COUNTRIES = [
  { code: 'CO', name: 'Colombia', currency: 'COP' },
  { code: 'US', name: 'Florida', currency: 'USD' },
];
const HEADINGS = [
  'Location', 'Purchase Cost per Location', 'Waste Cost per Location', 'Waste Ratio', 'Stockout Frequency', 'Price Alert Frequency',
];

const times = count => `${count} ${count === 1 ? 'time' : 'times'}`;

function wasteRatio(location) {
  // The pipeline stores 0 when nothing was purchased, which would read as "no waste".
  if (location.total_purchase_cost === 0 && location.total_waste_cost > 0) return 'No purchases';
  return `${(location.waste_ratio * 100).toFixed(1)}%`;
}

function countrySection({ code, name, currency }, locations) {
  const money = new Intl.NumberFormat('en-US', { maximumFractionDigits: currency === 'COP' ? 0 : 2 });
  const section = document.createElement('section');
  section.className = 'report-section';
  const title = document.createElement('h2');
  title.textContent = `${name} (amounts in ${currency})`;
  section.append(title);

  const own = locations.filter(location => location.country === code);
  if (!own.length) {
    const empty = document.createElement('p');
    empty.textContent = 'No activity was recorded this week.';
    section.append(empty);
    return section;
  }
  const table = document.createElement('table');
  table.className = 'supplier-table';
  const head = table.createTHead().insertRow();
  for (const text of HEADINGS) {
    const heading = document.createElement('th');
    heading.scope = 'col';
    heading.textContent = text;
    head.append(heading);
  }
  const body = table.createTBody();
  for (const location of own) {
    const row = body.insertRow();
    for (const value of [
      location.location_id,
      `${currency} ${money.format(location.total_purchase_cost)}`,
      `${currency} ${money.format(location.total_waste_cost)}`,
      wasteRatio(location),
      times(location.stockout_events_count),
      times(location.price_alert_events_count),
    ]) row.insertCell().textContent = value;
  }
  const scroll = document.createElement('div');
  scroll.className = 'directory-scroll';
  scroll.append(table);
  section.append(scroll);
  return section;
}

async function loadReport() {
  try {
    const response = await sessionFetch('/api/backend/reporting/weekly-location-performance');
    if (!response.ok) throw new Error('The weekly report is temporarily unavailable. Please try again shortly.');
    const report = await response.json();
    element('reporting-status').textContent = '';
    if (!report.locations.length) {
      element('reporting-period').textContent = 'No weekly report has been produced yet.';
      return;
    }
    const monday = Date.parse(report.week_start);
    element('reporting-period').textContent = `Monday ${longDate.format(monday)} to Sunday ${longDate.format(monday + 6 * DAY)}`;
    element('reporting-content').replaceChildren(...COUNTRIES.map(country => countrySection(country, report.locations)));
    element('reporting-content').hidden = false;
  } catch (error) {
    element('reporting-status').textContent = '';
    element('reporting-error').textContent = error.message;
    element('reporting-error').hidden = false;
  }
}

if (await requireSession()) {
  createIcons({ icons: { Flame, MapPin } });
  await loadReport();
}
