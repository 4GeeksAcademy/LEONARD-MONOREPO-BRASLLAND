const period = document.getElementById('reporting-period');
const status = document.getElementById('reporting-status');
const errorBox = document.getElementById('reporting-error');
const content = document.getElementById('reporting-content');

function formatWeek(isoDate) {
  const date = new Date(`${isoDate}T00:00:00Z`);
  if (Number.isNaN(date.getTime())) return 'This week';
  return `Week of Monday ${new Intl.DateTimeFormat('en-GB', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(date)}`;
}

function formatMoney(value, currency) {
  const number = Number(value);
  return `${currency === 'COP' ? 'COP' : 'USD'} ${Number.isFinite(number) ? number.toLocaleString('en-US', { maximumFractionDigits: 2 }) : '0'}`;
}

function renderCurrency(currency, locations) {
  const table = document.getElementById(currency === 'COP' ? 'cop-location-table' : 'usd-location-table');
  const summary = document.getElementById(currency === 'COP' ? 'cop-kpi-summary' : 'usd-kpi-summary');

  const rows = locations.map(location => `
    <tr>
      <td>${location.location_id}</td>
      <td>${formatMoney(location.total_purchase_cost, currency)}</td>
      <td>${formatMoney(location.total_waste_cost, currency)}</td>
      <td>${(Number(location.waste_ratio) * 100).toFixed(2)}%</td>
      <td>${location.stockout_events_count}</td>
      <td>${location.price_alert_events_count}</td>
    </tr>
  `).join('');

  if (locations.length === 0) {
    table.innerHTML = `<p>No ${currency} locations are available for this reporting week.</p>`;
  } else {
  table.innerHTML = `
    <table>
      <thead><tr>
        <th>Location</th><th>Purchase Cost per Location</th><th>Waste Cost per Location</th>
        <th>Waste Ratio</th><th>Stockout Frequency</th><th>Price Alert Frequency</th>
      </tr></thead>
      <tbody>${rows}</tbody>
    </table>
  `;
  }

  const purchase = locations.reduce((sum, row) => sum + Number(row.total_purchase_cost), 0);
  const waste = locations.reduce((sum, row) => sum + Number(row.total_waste_cost), 0);
  summary.innerHTML = `
    <p><strong>Purchase Cost per Location:</strong> ${formatMoney(purchase, currency)} across ${locations.length} locations</p>
    <p><strong>Waste Cost per Location:</strong> ${formatMoney(waste, currency)} across ${locations.length} locations</p>
  `;
}

async function loadReporting() {
  status.textContent = 'Loading weekly reporting data...';
  errorBox.hidden = true;
  content.hidden = true;
  try {
    const response = await fetch('/api/backend/reporting/weekly-location-performance', { cache: 'no-store' });
    if (!response.ok) throw new Error('The weekly report is temporarily unavailable. Please try again shortly.');
    const report = await response.json();
    period.textContent = formatWeek(report.week_start);
    status.textContent = 'Weekly report loaded.';

    const cop = report.locations.filter(location => location.currency === 'COP');
    const usd = report.locations.filter(location => location.currency === 'USD');
    renderCurrency('COP', cop);
    renderCurrency('USD', usd);
    content.hidden = false;
  } catch (error) {
    period.textContent = 'Weekly report unavailable';
    status.textContent = '';
    errorBox.textContent = error instanceof Error ? error.message : 'The weekly report is temporarily unavailable. Please try again shortly.';
    errorBox.hidden = false;
  }
}

loadReporting();
