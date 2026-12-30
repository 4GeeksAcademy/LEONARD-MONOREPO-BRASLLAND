import '@fontsource/dm-sans/latin-400.css';
import '@fontsource/dm-sans/latin-500.css';
import '@fontsource/dm-sans/latin-600.css';
import '@fontsource/space-grotesk/latin-600.css';
import { createIcons, Flame, MapPin } from 'lucide';
import { requireSession, sessionFetch } from './auth.js';

const DAY = 24 * 60 * 60 * 1000;
const element = identifier => document.getElementById(identifier);
const isoDate = time => new Date(time).toISOString().slice(0, 10);

const COLUMNS = {
  error_rate_by_type: row => [row.date, row.event_type, row.errors, row.total, `${(row.error_rate * 100).toFixed(1)}%`],
  api_latency_by_endpoint: row => [row.date, row.endpoint, row.requests, `${row.average_ms} ms`],
  events_per_day: row => [row.date, row.event_type, row.count],
};

function fillTable(identifier, records) {
  const body = element(identifier);
  body.replaceChildren(...records.map(record => {
    const row = document.createElement('tr');
    for (const value of COLUMNS[identifier](record)) row.insertCell().textContent = value;
    return row;
  }));
  if (!records.length) {
    const cell = body.insertRow().insertCell();
    cell.colSpan = 5;
    cell.textContent = 'No events in this period.';
  }
}

function showError(text = '') {
  element('page-error').textContent = text;
  element('page-error').hidden = !text;
}

async function loadReport() {
  // The API excludes the end date, so the day after the chosen one is requested.
  const parameters = new URLSearchParams({
    start_date: `${element('from').value}T00:00:00Z`,
    end_date: new Date(Date.parse(element('to').value) + DAY).toISOString(),
  });
  showError();
  element('show').disabled = true;
  element('page-status').textContent = 'Loading report...';
  try {
    const response = await sessionFetch(`/telemetry/report?${parameters}`);
    const report = await response.json().catch(() => null);
    if (!response.ok || !report) {
      throw new Error(typeof report?.detail === 'string' ? report.detail : `The report is unavailable (${response.status}).`);
    }
    for (const identifier of Object.keys(COLUMNS)) fillTable(identifier, report.metrics[identifier] ?? []);
    const last = Date.parse(report.period.to) - 1;
    element('page-status').textContent = `Showing ${report.period.from.slice(0, 10)} to ${isoDate(last)} (UTC)`;
    element('report').hidden = false;
  } catch (error) {
    element('report').hidden = true;
    element('page-status').textContent = '';
    showError(error.message);
  } finally {
    element('show').disabled = false;
  }
}

if (await requireSession()) {
  createIcons({ icons: { Flame, MapPin } });
  element('to').value = isoDate(Date.now());
  element('from').value = isoDate(Date.now() - 6 * DAY);
  element('period-form').addEventListener('submit', event => {
    event.preventDefault();
    loadReport();
  });
  await loadReport();
}
